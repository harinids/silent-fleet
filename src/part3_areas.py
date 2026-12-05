import sys, numpy as np, pandas as pd
clean,devc,catc,outp=sys.argv[1:5]
t=pd.read_parquet(clean,columns=['device_id','timestamp','grid_voltage_v','load_power_w','pv_power_w']).sort_values(['device_id','timestamp'])
dv=pd.read_csv(devc).set_index('device_id'); cat=pd.read_csv(catc)
t['area']=t.device_id.map(dv.area); t['out']=(t.grid_voltage_v<150)
EFF=0.9
# outage episodes (consecutive readings with voltage < 150 V, 5 min each)
ep=[]
for d,x in t.groupby('device_id'):
    r=(x.out!=x.out.shift()).cumsum(); g=x[x.out].groupby(r[x.out]).size()*5
    ep.append(pd.DataFrame({'device_id':d,'min':g.values}))
ep=pd.concat(ep); ep['area']=ep.device_id.map(dv.area)
n=dv.groupby('area').size()
A=ep.groupby('area')['min'].agg(median='median',p90=lambda s:s.quantile(.9),max='max')
A['units']=n; A['events_per_unit']=(ep.groupby('area').size()/n).round(0)
A['outage_h_per_unit']=(ep.groupby('area')['min'].sum()/60/n).round(1)
A['area_type']=dv.groupby('area').area_type.first() if 'area_type' in dv.columns else ''
kw=(t[t.out].groupby('area').load_power_w.quantile(.9)/1000).reindex(A.index).fillna(t[t.out].load_power_w.quantile(.9)/1000)
A['load_in_outage_kw']=kw.round(2); A['need_kwh_p90']=(kw*A['p90']/60/EFF).round(2)
# solar yield kWh/kWp/day
s=t.groupby('device_id').pv_power_w.apply(lambda x:x.fillna(0).sum()*5/60/1000/365)
pv=dv[dv.pv_capacity_wp>0].copy(); pv['y']=s.reindex(pv.index)/(pv.pv_capacity_wp/1000)
A['solar_yield']=pv.groupby('area').y.mean().round(2)
A['pct_big_units']=(dv.rated_w.ge(3000).groupby(dv.area).mean()*100).round(0)
A['pct_lead_acid']=((dv.battery_chemistry=='lead_acid').groupby(dv.area).mean()*100).round(0)
if 'app_connected' in dv.columns: A['app_connected_pct']=(dv.app_connected.astype(float).groupby(dv.area).mean()*100).round(0)
# area score = 0.5 need + 0.3 demand proxy (units) + 0.2 room to grow (lead-acid share), each min-max scaled
mm=lambda x:(x-x.min())/(x.max()-x.min()+1e-9)
A['score']=(0.5*mm(A.outage_h_per_unit)+0.3*mm(A.units)+0.2*mm(A.pct_lead_acid)).round(2)
# product from data: cheapest catalogue battery covering the p90 outage at the area's outage load
bats=cat[cat.category=='battery'].sort_values('price_inr')
def pick(nk):
    r=bats[bats.usable_kwh>=nk]; return r.iloc[0].product_name if len(r) else 'bigger than any single battery: hybrid + 48V LFP'
A['battery_to_pitch']=A.need_kwh_p90.map(pick)
A['tier']=np.where(A.outage_h_per_unit>=80,'A long+frequent',np.where(A.outage_h_per_unit>=35,'B long+rare','C short'))
A['pitch']=np.where(A.tier.str[0]=='A','LFP or 200Ah + ARIA-PRO/CONNECT; HELIOS hybrid if bill high; Battery Health Plan + AMC',np.where(A.tier.str[0]=='B','ARIA-PRO + 150Ah; Battery Health Plan; hybrid only if bill high','Smallest UPS (ARIA-800/1100) + 100Ah; no 3.75 kVA; sell on bill (grid-tie solar), not backup'))
# silence vs outage: when a unit is silent, were other same-area units in outage?
t['bin']=t.timestamp.dt.floor('5min'); idx=pd.date_range(t.bin.min(),t.bin.max(),freq='5min')
devs=list(dv.index); M=np.full((len(devs),len(idx)),-1,dtype=np.int8)
pos=idx.get_indexer(t.bin); di=pd.Index(devs).get_indexer(t.device_id)
M[di,pos]=t.out.values.astype(np.int8)
res={}
for a,g in dv.groupby('area'):
    ii=[devs.index(d) for d in g.index]; ps=[];pr=[]
    for i in ii:
        oth=(M[[j for j in ii if j!=i]]==1).any(0); sl=(M[i]==-1)
        if sl.sum()>0 and oth[sl].size: ps.append(oth[sl].mean()); pr.append(oth[~sl].mean())
    res[a]=(np.mean(ps)*100 if ps else np.nan,np.mean(pr)*100 if pr else np.nan)
A['silent_with_other_outage_pct']=pd.Series({k:round(v[0],1) for k,v in res.items()})
A['reporting_with_other_outage_pct']=pd.Series({k:round(v[1],1) for k,v in res.items()})
A=A.sort_values('score',ascending=False); A.to_csv(outp)
pd.set_option('display.width',250,'display.max_columns',30,'display.max_colwidth',60); print(A.to_string())
