"""M2 (unit economics tables) and M4 (experiment readout). Reads outputs/orders_final.csv.gz."""
import pandas as pd, numpy as np, json, os
from scipy import stats
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
rng = np.random.default_rng(7)
o = pd.read_csv('outputs/orders_final.csv.gz', parse_dates=['ts_ist'])
cust = pd.read_csv('data/customers.csv', parse_dates=['signup_date'])
exp = pd.read_csv('data/experiment_assignment.csv').merge(cust, on='customer_id')
post = o[o.since_launch]
R = {}

# ---------------- M2: unit economics ----------------
cols = ['net_revenue','rider_cost','packaging_cost','night_store_cost','contribution']
band = post.groupby('hour_band').agg(orders=('order_id','size'), gmv_per_order=('gmv','mean'), discount=('discount','mean'), **{c:(c,'mean') for c in cols})
band['var_margin_before_store'] = band.net_revenue-band.rider_cost-band.packaging_cost
band.round(2).to_csv('outputs/m2_by_hour_band.csv')
bc = post.groupby(['city','hour_band']).agg(orders=('order_id','size'), cm_per_order=('contribution','mean'), var_margin=('contribution', lambda s: np.nan)).drop(columns='var_margin')
bc['total_cm']=post.groupby(['city','hour_band']).contribution.sum()
bc.round(2).to_csv('outputs/m2_by_city_band.csv')
byhr = post.groupby('hr').agg(orders=('order_id','size'), cm_per_order=('contribution','mean')).round(2); byhr.to_csv('outputs/m2_by_hour.csv')
# Night break-even: variable margin/order vs fixed store cost per store-night
nt = post[post.is_night]
be = nt.groupby('city').agg(night_orders=('order_id','size'), var_margin=('net_revenue','mean'), rider=('rider_cost','mean'))
be['var_margin']=be.var_margin-be.rider-7
be['orders_per_store_night']=be.night_orders/(4*56)
be['breakeven_orders_per_store_night']=2300/be.var_margin
be['cm_per_night_order']=nt.groupby('city').contribution.mean()
be['total_night_cm']=nt.groupby('city').contribution.sum()
be.drop(columns='rider').round(2).to_csv('outputs/m2_night_breakeven.csv'); print(be.round(2))
# Sensitivity: refunds absorbed in full as a cost
sens = {}
for k,g in post.groupby('is_night'):
    sens['night' if k else 'day'] = dict(cm=g.contribution.mean(), cm_refund_absorbed=(g.contribution-g.refund_gmv).mean(), cm_refund_goods_margin_lost=(g.contribution-0.22*g.refund_gmv).mean())
R['m2_sensitivity']=sens; print(sens)
# Night, excluding the free-delivery subsidy? (control-group-only view = what the business looks like at full 25 INR fee)
ctrl = nt[nt.experiment_group=='control']; fd = nt[nt.experiment_group=='free_delivery']
R['night_cm_by_group_fully_loaded_pro_rata']={'control':ctrl.contribution.mean(),'free_delivery':fd.contribution.mean()}
R['night_var_margin_by_group']={'control':(ctrl.net_revenue-ctrl.rider_cost-7).mean(),'free_delivery':(fd.net_revenue-fd.rider_cost-7).mean()}
# Hypothetical: all night orders at 25 INR fee (fee revenue restored), store cost as is
R['night_cm_if_all_paid_fee']=float((nt.contribution + (25-nt.delivery_fee)).mean())

# ---------------- M4: experiment ----------------
# Randomisation checks
g = exp.experiment_group; chk = {}
chk['group_sizes']=g.value_counts().to_dict()
chi=stats.chisquare(g.value_counts().values); chk['srm_chi2_p']=float(chi.pvalue)
ct=pd.crosstab(exp.city,g); chk['city_balance_p']=float(stats.chi2_contingency(ct)[1]); chk['city_share_by_group']=(ct/ct.sum()).round(4).to_dict()
pre = o[~o.since_launch].groupby('customer_id').agg(pre_orders=('order_id','size'), pre_aov=('gmv','mean'))
e = exp.merge(pre, on='customer_id', how='left'); e['pre_orders']=e.pre_orders.fillna(0)
e['signup_days']=(pd.Timestamp('2026-09-28')-e.signup_date).dt.days
for m in ['signup_days','pre_orders','pre_aov']:
    a=e[e.experiment_group=='free_delivery'][m].dropna(); b=e[e.experiment_group=='control'][m].dropna()
    chk[m]={'free':float(a.mean()),'control':float(b.mean()),'p':float(stats.ttest_ind(a,b,equal_var=False).pvalue)}
R['randomisation']=chk; print(json.dumps(chk,indent=1))

# Per-assigned-user outcomes since launch
nt = post[post.is_night]; dy = post[~post.is_night]
u = e[['customer_id','experiment_group']].set_index('customer_id')
u['night_orders']=nt.groupby('customer_id').size(); u['night_gmv']=nt.groupby('customer_id').gmv.sum()
u['night_varm']=(nt.net_revenue-nt.rider_cost-nt.packaging_cost).groupby(nt.customer_id).sum()
u['day_orders']=dy.groupby('customer_id').size()
u=u.fillna(0); u['converted']=(u.night_orders>0).astype(int)
F=u[u.experiment_group=='free_delivery']; C=u[u.experiment_group=='control']

def boot_ratio(fn, B=2000):
    out=[]; fi=F.index.values; ci=C.index.values
    Fa={k:F[k].values for k in F.columns if k!='experiment_group'}; Ca={k:C[k].values for k in C.columns if k!='experiment_group'}
    for _ in range(B):
        i=rng.integers(0,len(F),len(F)); j=rng.integers(0,len(C),len(C))
        out.append(fn({k:v[i] for k,v in Fa.items()},{k:v[j] for k,v in Ca.items()}))
    return np.percentile(out,[2.5,97.5])
def mean_diff(m): return lambda f,c: f[m].mean()-c[m].mean()
def lift(m): return lambda f,c: f[m].mean()/c[m].mean()-1
E={}
def welch(m):
    t=stats.ttest_ind(F[m],C[m],equal_var=False); d=F[m].mean()-C[m].mean(); se=np.sqrt(F[m].var()/len(F)+C[m].var()/len(C))
    return dict(free=F[m].mean(), control=C[m].mean(), diff=d, diff_ci=[d-1.96*se,d+1.96*se], lift_pct=100*(F[m].mean()/C[m].mean()-1), lift_ci_pct=[100*x for x in boot_ratio(lift(m))], p=float(t.pvalue))
E['night_orders_per_user']=welch('night_orders')
# conversion (>=1 night order): two-proportion z
p1,p0=F.converted.mean(),C.converted.mean(); se=np.sqrt(p1*(1-p1)/len(F)+p0*(1-p0)/len(C)); pp=(F.converted.sum()+C.converted.sum())/(len(F)+len(C))
z=(p1-p0)/np.sqrt(pp*(1-pp)*(1/len(F)+1/len(C)))
E['night_conversion']=dict(free=p1,control=p0,diff_pp=100*(p1-p0),diff_ci_pp=[100*(p1-p0-1.96*se),100*(p1-p0+1.96*se)],lift_pct=100*(p1/p0-1),p=float(2*(1-stats.norm.cdf(abs(z)))))
# frequency among converters
Fc,Cc=F[F.converted==1].night_orders,C[C.converted==1].night_orders
E['orders_per_night_customer']=dict(free=Fc.mean(),control=Cc.mean(),lift_pct=100*(Fc.mean()/Cc.mean()-1),p=float(stats.ttest_ind(Fc,Cc,equal_var=False).pvalue))
# repeat rate in each group
E['night_repeat_pct']=dict(free=100*(Fc>=2).mean(),control=100*(Cc>=2).mean(),p=float(stats.chi2_contingency(pd.crosstab(pd.concat([Fc,Cc])>=2, ['f']*len(Fc)+['c']*len(Cc)))[1]))
# AOV (customer-clustered bootstrap on ratio)
nf=nt[nt.experiment_group=='free_delivery']; nc=nt[nt.experiment_group=='control']
def aov_boot(B=1000):
    gf=nf.groupby('customer_id').gmv.agg(['sum','count']).values; gc=nc.groupby('customer_id').gmv.agg(['sum','count']).values; out=[]
    for _ in range(B):
        a=gf[rng.integers(0,len(gf),len(gf))]; b=gc[rng.integers(0,len(gc),len(gc))]
        out.append(a[:,0].sum()/a[:,1].sum()-b[:,0].sum()/b[:,1].sum())
    return np.percentile(out,[2.5,97.5])
E['night_aov']=dict(free=nf.gmv.mean(),control=nc.gmv.mean(),diff=nf.gmv.mean()-nc.gmv.mean(),diff_ci=list(aov_boot()),p=float(stats.ttest_ind(nf.gmv,nc.gmv,equal_var=False).pvalue))
# Variable margin per assigned user (excl. fixed store cost, which does not change with the experiment)
E['night_variable_margin_per_assigned_user']=welch('night_varm'); E['night_variable_margin_per_assigned_user']['lift_ci_pct']=[100*x for x in boot_ratio(lift('night_varm'))]
E['night_variable_margin_per_order']=dict(free=float(nf.net_revenue.sub(nf.rider_cost+7).mean()),control=float(nc.net_revenue.sub(nc.rider_cost+7).mean()))
# Cannibalisation: day orders per user
E['day_orders_per_user']=welch('day_orders')
# Total orders (night+day)
u['all_orders']=u.night_orders+u.day_orders; F=u[u.experiment_group=='free_delivery']; C=u[u.experiment_group=='control']; E['all_orders_per_user']=welch('all_orders')
# Net program economics at experiment scale: extra variable margin from the free group, and what store cost looks like
tot_extra = (F.night_varm.mean()-C.night_varm.mean())*len(F)
E['incremental_variable_margin_total_inr']=float(tot_extra)
R['experiment']=E
# Rollout scenario: if ALL users got free delivery vs ALL control (same night store cost, 16 stores x 56 nights)
store_total=16*56*2300
allu=len(u); var_free=F.night_varm.mean()*allu; var_ctrl=C.night_varm.mean()*allu
R['rollout']={'night_cm_all_control_inr':float(var_ctrl-store_total),'night_cm_all_free_inr':float(var_free-store_total),'store_cost_inr':store_total,'night_var_margin_all_control':float(var_ctrl),'night_var_margin_all_free':float(var_free)}

# Weekly novelty
rows=[]
for wk in range(9,17):
    w=nt[nt.week_no==wk]; r={}
    for grp,gdf in w.groupby('experiment_group'): r[grp]=gdf.groupby('customer_id').size().reindex(u.index[u.experiment_group==grp]).fillna(0)
    f,c=r['free_delivery'],r['control']; d=f.mean()-c.mean(); se=np.sqrt(f.var()/len(f)+c.var()/len(c))
    rows.append(dict(week=wk, week_since_launch=wk-8, free=f.mean(), control=c.mean(), lift_pct=100*(f.mean()/c.mean()-1), lift_lo=100*((f.mean()/c.mean())-1-1.96*se/c.mean()), lift_hi=100*((f.mean()/c.mean())-1+1.96*se/c.mean()), p=float(stats.ttest_ind(f,c,equal_var=False).pvalue)))
wk=pd.DataFrame(rows); wk.round(4).to_csv('outputs/m4_weekly_lift.csv',index=False); print(wk.round(3))
sl=stats.linregress(wk.week_since_launch,wk.lift_pct); R['novelty']={'slope_pct_pts_per_week':sl.slope,'p':sl.pvalue,'first_half_lift':float(wk.lift_pct[:4].mean()),'second_half_lift':float(wk.lift_pct[4:].mean())}
json.dump(R, open('outputs/experiment_results.json','w'), indent=1, default=float)
print(json.dumps(R['experiment'],indent=1,default=float)); print(R['novelty'], R['rollout'], R['night_cm_if_all_paid_fee'], R['night_var_margin_by_group'])

# ---------------- charts ----------------
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(6.5,3.4)); ax.errorbar(wk.week_since_launch,wk.lift_pct,yerr=[wk.lift_pct-wk.lift_lo,wk.lift_hi-wk.lift_pct],fmt='o-',capsize=3,color='#2a6f97'); ax.axhline(0,color='grey',lw=.8)
ax.set_xlabel('Week since launch'); ax.set_ylabel('Lift in night orders/user (%)'); ax.set_title('Free-delivery lift by week (95% CI)'); plt.tight_layout(); plt.savefig('outputs/chart_weekly_lift.png',dpi=160)
fig,ax=plt.subplots(figsize=(6.5,3.4)); b=be.sort_values('cm_per_night_order'); ax.barh(b.index,b.cm_per_night_order,color=['#c0392b' if x<0 else '#2a9d8f' for x in b.cm_per_night_order]); ax.axvline(0,color='k',lw=.8)
ax.set_xlabel('Contribution margin per night order (INR)'); ax.set_title('Night CM per order by city'); 
for i,(c,v) in enumerate(b.cm_per_night_order.items()): ax.text(v+(1 if v>0 else -1),i,f'{v:.1f}',va='center',ha='left' if v>0 else 'right',fontsize=9)
plt.tight_layout(); plt.savefig('outputs/chart_city_night_cm.png',dpi=160)
fig,ax=plt.subplots(figsize=(6.5,3.4)); ax.bar(byhr.index,byhr.cm_per_order,color=['#c0392b' if v<0 else '#2a9d8f' for v in byhr.cm_per_order]); ax.set_xlabel('Hour of day (IST)'); ax.set_ylabel('CM per order (INR)'); ax.set_title('Contribution margin per order by hour'); ax.axhline(0,color='k',lw=.8); plt.tight_layout(); plt.savefig('outputs/chart_cm_by_hour.png',dpi=160)
