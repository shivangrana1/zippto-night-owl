"""Bonus + robustness analyses: shortened window, scenarios, retention/habit, power & MDE, permutation test,
CUPED, heterogeneity, promo economics, on-time comparability, definition sensitivity."""
import pandas as pd, numpy as np, json, os
from scipy import stats
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
rng = np.random.default_rng(11)
o = pd.read_csv('outputs/orders_final.csv.gz', parse_dates=['ts_ist'])
cust = pd.read_csv('data/customers.csv', parse_dates=['signup_date'])
exp = pd.read_csv('data/experiment_assignment.csv').merge(cust, on='customer_id')
p = o[o.since_launch]; n = p[p.is_night].copy(); d = p[~p.is_night]
n['varm'] = n.net_revenue - n.rider_cost - n.packaging_cost
n['varm_fee25'] = n.varm + (25 - n.delivery_fee)
R = {}
STORE_NIGHT = 2300; STORES_PER_CITY = 4; NIGHTS = 56

# ---- 1. On-time comparability (night promises 15 min, day 10 min) ----
R['ontime'] = dict(
    promise_night=15, promise_day=10,
    avg_delivery_min_night=n.delivered_minutes.mean(), avg_delivery_min_day=d.delivered_minutes.mean(),
    ontime_night=100*n.on_time.mean(), ontime_day=100*d.on_time.mean(),
    night_within_10min=100*(n.delivered_minutes<=10).mean(), day_within_10min=100*(d.delivered_minutes<=10).mean(),
    night_within_15min=100*(n.delivered_minutes<=15).mean(), day_within_15min=100*(d.delivered_minutes<=15).mean())

# ---- 2. Scenario engine: fee policy x cities x window ----
users_city = exp.groupby(['city','experiment_group']).size().unstack()
scn = []
for c in n.city.unique():
    nc = n[n.city==c]; ctrl = nc[nc.experiment_group=='control']
    vol_paid = len(ctrl)/users_city.loc[c,'control']*users_city.loc[c].sum()   # volume if everyone pays the 25 fee
    for h in (1,2,3,4):
        share = (nc.hr<h).mean()                      # share of orders in the first h night hours (demand outside window lost)
        vm = nc[nc.hr<h].varm_fee25.mean()
        for cost_rule, cost in (('store cost fixed per night', STORE_NIGHT), ('store cost proportional to hours', STORE_NIGHT*h/4)):
            cm = vol_paid*share*vm - cost*STORES_PER_CITY*NIGHTS
            scn.append(dict(city=c, window_hours=h, cost_rule=cost_rule, orders=vol_paid*share, var_margin=vm, cm_8wk=cm))
scn = pd.DataFrame(scn); scn.round(1).to_csv('outputs/bonus_window_scenarios.csv', index=False)
best = {}
for rule, g in scn.groupby('cost_rule'):
    pick = g.loc[g.groupby('city').cm_8wk.idxmax()]; pick = pick.assign(run=pick.cm_8wk>0)
    best[rule] = dict(by_city=pick[['city','window_hours','cm_8wk']].round(0).to_dict('records'), total_if_run_only_profitable=float(pick[pick.cm_8wk>0].cm_8wk.sum()))
R['window_best'] = best
status_quo = n.contribution.sum()
full4 = scn[scn.window_hours==4].groupby('cost_rule').get_group('store cost fixed per night').set_index('city').cm_8wk
R['decision_scenarios_8wk_inr'] = {
  'A. Status quo (free fee, 4 night hours, 4 cities)': float(status_quo),
  'B. Restore 25 fee, all cities': float(full4.sum()),
  'C. B + pause Gurugram & Hyderabad': float(full4[['Bengaluru','Mumbai']].sum()),
  'D. B + Bengaluru only': float(full4['Bengaluru']),
  'E. D with a 2-hour window (00-02), store cost fixed': float(scn[(scn.city=='Bengaluru')&(scn.window_hours==2)&(scn.cost_rule=='store cost fixed per night')].cm_8wk.iloc[0]),
  'F. D with a 2-hour window, store cost proportional to hours': float(scn[(scn.city=='Bengaluru')&(scn.window_hours==2)&(scn.cost_rule=='store cost proportional to hours')].cm_8wk.iloc[0]),
  'G. C with a 2-hour window, store cost proportional to hours': float(scn[(scn.city.isin(['Bengaluru','Mumbai']))&(scn.window_hours==2)&(scn.cost_rule=='store cost proportional to hours')].cm_8wk.sum())}
print(json.dumps(R['decision_scenarios_8wk_inr'], indent=1)); print(scn[scn.cost_rule.str.contains('proportional')].pivot(index='city',columns='window_hours',values='cm_8wk').round(0))

# ---- 3. Retention / habit ----
nu = n.groupby('customer_id').agg(first_wk=('week_no','min'))
nw = n.groupby(['customer_id','week_no']).size().reset_index()[['customer_id','week_no']]
act = set(map(tuple, nw.values)); rows = []
grp = exp.set_index('customer_id').experiment_group
for cw in range(9, 17):
    cs = nu[nu.first_wk==cw].index
    for k in range(0, 17-cw):
        for g in ('control','free_delivery','all'):
            cc = [x for x in cs if g=='all' or grp[x]==g]
            if len(cc)<30: continue
            rows.append(dict(cohort=cw, k=k, group=g, n=len(cc), retained=np.mean([(x, cw+k) in act for x in cc])))
ret = pd.DataFrame(rows)
curve = ret.groupby(['group','k']).apply(lambda t: np.average(t.retained, weights=t.n), include_groups=False).unstack(0)
curve.round(4).to_csv('outputs/bonus_retention_curve.csv'); print(curve.round(3))
R['retention'] = {g: curve[g].round(4).to_dict() for g in curve}

# ---- 4. Experiment robustness ----
u = exp[['customer_id','experiment_group','city','signup_date']].set_index('customer_id')
u['night'] = n.groupby('customer_id').size(); u['varm'] = n.groupby('customer_id').varm.sum()
u = u.fillna({'night':0,'varm':0})
u['pre'] = o[~o.since_launch].groupby('customer_id').size(); u['pre'] = u.pre.fillna(0)
u['tenure'] = (pd.Timestamp('2026-09-28')-u.signup_date).dt.days; u['fd'] = (u.experiment_group=='free_delivery').astype(int)
F, C = u[u.fd==1], u[u.fd==0]
# permutation test
obs = F.night.mean()-C.night.mean(); y = u.night.values; lab = u.fd.values.copy(); cnt = 0; B = 5000
for _ in range(B):
    rng.shuffle(lab); cnt += abs(y[lab==1].mean()-y[lab==0].mean()) >= abs(obs)
R['permutation_p_night_orders'] = (cnt+1)/(B+1)
# CUPED
theta = np.cov(u.night, u.pre)[0,1]/u.pre.var(); u['adj'] = u.night - theta*(u.pre-u.pre.mean())
F2, C2 = u[u.fd==1], u[u.fd==0]; d2 = F2.adj.mean()-C2.adj.mean(); se2 = np.sqrt(F2.adj.var()/len(F2)+C2.adj.var()/len(C2))
se1 = np.sqrt(F.night.var()/len(F)+C.night.var()/len(C))
R['cuped'] = dict(theta=theta, diff=d2, ci=[d2-1.96*se2, d2+1.96*se2], se_raw=se1, se_cuped=se2, variance_reduction_pct=100*(1-(se2/se1)**2))
# Power / MDE
sd = u.night.std(); nper = len(F)
mde_abs = (stats.norm.ppf(.975)+stats.norm.ppf(.8))*sd*np.sqrt(2/nper)
R['power'] = dict(sd_night_orders_per_user=sd, n_per_arm=nper, mde_abs_orders=mde_abs, mde_rel_pct=100*mde_abs/C.night.mean(),
                  power_to_detect_observed_lift=float(1-stats.norm.cdf(stats.norm.ppf(.975)-obs/se1)))
# weekly MDE (why a single week is noisy)
wsd = n.groupby(['customer_id','week_no']).size().reindex(pd.MultiIndex.from_product([u.index, range(9,17)]), fill_value=0)
wk_sd = wsd.groupby(level=1).std().mean(); R['power']['mde_weekly_rel_pct'] = 100*(1.96+0.84)*wk_sd*np.sqrt(2/nper)/ (C.night.mean()/8)
# Segment heterogeneity
seg = []
def addseg(name, mask):
    f, c = F[mask[F.index]], C[mask[C.index]]
    dd = f.night.mean()-c.night.mean(); se = np.sqrt(f.night.var()/len(f)+c.night.var()/len(c))
    dm = f.varm.mean()-c.varm.mean(); sm = np.sqrt(f.varm.var()/len(f)+c.varm.var()/len(c))
    seg.append(dict(segment=name, users=len(f)+len(c), lift_pct=100*dd/c.night.mean(), orders_diff=dd, orders_ci_lo=dd-1.96*se, orders_ci_hi=dd+1.96*se, margin_diff=dm, margin_ci_lo=dm-1.96*sm, margin_ci_hi=dm+1.96*sm))
for c in u.city.unique(): addseg(f'city={c}', u.city==c)
q = u.tenure.quantile([1/3,2/3]).values
addseg('tenure: newest third', u.tenure<=q[0]); addseg('tenure: middle third', (u.tenure>q[0])&(u.tenure<=q[1])); addseg('tenure: oldest third', u.tenure>q[1])
pq = u.pre.quantile([1/3,2/3]).values
addseg('pre-launch orders: low', u.pre<=pq[0]); addseg('pre-launch orders: mid', (u.pre>pq[0])&(u.pre<=pq[1])); addseg('pre-launch orders: high', u.pre>pq[1])
seg = pd.DataFrame(seg).round(3); seg.to_csv('outputs/bonus_heterogeneity.csv', index=False); print(seg[['segment','users','lift_pct','margin_diff','margin_ci_lo','margin_ci_hi']])
R['heterogeneity_margin_negative_everywhere'] = bool((seg.margin_ci_hi<0).all())

# ---- 5. Promo economics ----
nn = n.assign(promo=n.promo_code.fillna('none')); pr = nn.groupby('promo').agg(orders=('order_id','size'), aov=('gmv','mean'), discount=('discount','mean'), var_margin=('varm','mean'))
R['promo_night'] = pr.round(2).to_dict('index')
R['promo_night']['cost_of_NIGHT15_inr_8wk'] = float(0.22*nn[nn.promo=='NIGHT15'].discount.sum())
dd_ = d.assign(promo=d.promo_code.fillna('none')); R['promo_day_cost_SAVE15_inr_8wk'] = float(0.22*dd_[dd_.promo=='SAVE15'].discount.sum())
R['promo_note'] = 'Promo is not randomised: AOV is the same with and without promo, so there is no sign it lifts basket size; incrementality of orders cannot be tested from this data.'

# ---- 6. Definition sensitivity ----
refs = pd.read_csv('data/orders.csv'); utc = refs.created_at.str.endswith('Z')
refs['ts'] = pd.to_datetime(refs.created_at.str.replace('T',' ').str.replace('Z','')) + pd.to_timedelta(utc*330, unit='m')
refs = refs.drop_duplicates('order_id'); refs = refs[~refs.is_test & refs.order_id.str.endswith('-R')]
st = pd.read_csv('data/stores.csv').set_index('store_id').city; refs['city'] = refs.store_id.map(st)
alt = (p.groupby('city').gmv.sum() + refs[refs.ts>='2026-09-28'].groupby('city').gmv.sum()).sort_values(ascending=False)
R['sensitivity'] = dict(
  Q2_refund_by_refund_row_timestamp=alt.round(2).to_dict(),
  Q2_rank_unchanged=list(alt.index)==list(p.groupby('city').apply(lambda t:(t.gmv-t.refund_gmv).sum(), include_groups=False).sort_values(ascending=False).index),
  Q8_repeat_any_orders_of_night_customers=float(100*(p[p.customer_id.isin(n.customer_id)].groupby('customer_id').size()>=2).mean()),
  Q8_repeat_night=float(100*(n.groupby('customer_id').size()>=2).mean()),
  Q9_refund_order_count_rate=dict(night=float(100*(n.refund_gmv>0).mean()), day=float(100*(d.refund_gmv>0).mean())),
  Q6_cm_with_refund_absorbed=dict(night=float((n.contribution-n.refund_gmv).mean()), day=float((d.contribution-d.refund_gmv).mean())),
  Q7_bootstrap_hyd_minus_gur=None)
# Q7: is Hyderabad vs Gurugram a real difference? bootstrap CM per night order
def cm_city(c):
    x = n[n.city==c]; idx = rng.integers(0, len(x), len(x)); s = x.iloc[idx]
    return s.varm.mean() - STORE_NIGHT*STORES_PER_CITY*NIGHTS/len(s)
diff = np.array([cm_city('Hyderabad')-cm_city('Gurugram') for _ in range(2000)])
R['sensitivity']['Q7_bootstrap_hyd_minus_gur'] = dict(mean=float(diff.mean()), ci=[float(np.percentile(diff,2.5)), float(np.percentile(diff,97.5))], prob_hyd_more_negative=float((diff<0).mean()))
json.dump(R, open('outputs/bonus_results.json','w'), indent=1, default=float)
print(json.dumps({k:R[k] for k in ['ontime','cuped','power','permutation_p_night_orders','promo_night','sensitivity']}, indent=1, default=float))

# ---- charts ----
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(6.5,3.4)); labs=list(R['decision_scenarios_8wk_inr']); vals=[v/1000 for v in R['decision_scenarios_8wk_inr'].values()]
ax.barh([l.split(' ',1)[0]+' '+l.split(' ',1)[1][:46] for l in labs][::-1], vals[::-1], color=['#2a9d8f' if v>0 else '#c0392b' for v in vals[::-1]]); ax.axvline(0,color='k',lw=.8); ax.set_xlabel('Night contribution, INR thousand per 8 weeks'); ax.set_title('Decision scenarios'); plt.tight_layout(); plt.savefig('outputs/chart_scenarios.png',dpi=160)
fig,ax=plt.subplots(figsize=(6.5,3.4))
for g,col in (('control','#555'),('free_delivery','#2a6f97')): ax.plot(curve.index,curve[g]*100,'o-',label=g,color=col)
ax.set_xlabel('Weeks after first night order'); ax.set_ylabel('% ordering at night that week'); ax.set_title('Night customer retention'); ax.legend(frameon=False); plt.tight_layout(); plt.savefig('outputs/chart_retention.png',dpi=160)
