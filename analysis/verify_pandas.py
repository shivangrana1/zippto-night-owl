"""Independent re-computation of headline answers in pandas (no DuckDB, no shared code) to catch SQL bugs."""
import pandas as pd, numpy as np, json, os
os.chdir(os.path.join(os.path.dirname(__file__), '..'))
o = pd.read_csv('data/orders.csv')
utc = o.created_at.str.endswith('Z')
o['ts'] = pd.to_datetime(o.created_at.str.replace('T',' ').str.replace('Z',''))
o.loc[utc,'ts'] += pd.Timedelta(minutes=330)
n_raw=len(o); n_utc=utc.sum()
o = o.drop_duplicates('order_id'); n_dup = n_raw-len(o)
o = o[~o.is_test]
ref = o[o.order_id.str.endswith('-R')].assign(oid=lambda d:d.order_id.str[:-2]).set_index('oid').gmv.mul(-1)
d = o[o.status=='DELIVERED'].copy()
d['refund'] = d.order_id.map(ref).fillna(0)
st = pd.read_csv('data/stores.csv'); d = d.drop(columns='city').merge(st[['store_id','city']],on='store_id')
d['night']=d.ts.dt.hour<4; d['post']=d.ts>='2026-09-28'
rc = pd.read_csv('data/cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
d['rider']=d.ts.dt.hour.map(rc); d['netrev']=.22*(d.gmv-d.discount)+d.delivery_fee
p = d[d.post]; nn=p[p.night]; dd=p[~p.night]
store_cost = 16*56*2300
res = {
 'Q1':len(d),'Q10':n_dup,'Q11':int(n_utc),
 'Q3':round(100*p.night.mean(),2),
 'Q4':(round(nn.gmv.mean(),2),round(dd.gmv.mean(),2)),
 'Q5':(round(100*(nn.delivered_minutes<=nn.promised_minutes).mean(),2),round(100*(dd.delivered_minutes<=dd.promised_minutes).mean(),2)),
 'Q6':(round((nn.netrev-nn.rider-7).sum()/len(nn)-store_cost/len(nn),2), round((dd.netrev-dd.rider-7).mean(),2)),
 'Q7':{c:round((g.netrev-g.rider-7).mean()-4*56*2300/len(g),2) for c,g in nn.groupby('city')},
 'Q8':round(100*(nn.groupby('customer_id').size()>=2).mean(),2),
 'Q9':(round(100*nn.refund.sum()/nn.gmv.sum(),2),round(100*dd.refund.sum()/dd.gmv.sum(),2)),
 'Q2':p.assign(n=p.gmv-p.refund).groupby('city').n.sum().round(2).sort_values(ascending=False).to_dict(),
}
for k,v in res.items(): print(k,v)
# Assertions against the SQL answers
a = json.load(open('outputs/answers.json'))
assert a['Q1']['result'][0]['delivered_orders']==res['Q1']
assert a['Q10']['result'][0]['duplicate_rows_removed']==res['Q10']
assert a['Q11']['result'][0]['utc_rows']==res['Q11']
assert abs(a['Q6']['result'][0]['cm_per_order']-res['Q6'][0])<0.02 and abs(a['Q6']['result'][1]['cm_per_order']-res['Q6'][1])<0.02
assert abs(a['Q8']['result'][0]['night_repeat_pct']-res['Q8'])<0.01
print('ALL CHECKS PASSED: SQL == pandas')
