import sys, pandas as pd, numpy as np
t=pd.read_parquet(sys.argv[1]); dv=pd.read_csv(sys.argv[2]).set_index('device_id'); rows=[]
for d,x in t.groupby('device_id'):
    v=dv.loc[d]; x=x.sort_values('timestamp'); swap=None
    if v.battery_chemistry=='lfp':
        c=x.dropna(subset=['cycle_count']).set_index('timestamp').cycle_count.resample('D').last().dropna(); k=c.diff()<-50
        if k.any(): x=x[x.timestamp>=k[k].index[0]]; swap=str(k[k].index[0].date())
    soh=x.battery_soh_pct.dropna(); imb=x.cell_imbalance_mv.dropna(); h=x.timestamp.dt.hour
    pv=x.pv_power_w.astype('float64').fillna(0).sum()*5/60/1000/max(1,x.timestamp.dt.normalize().nunique())
    rows.append(dict(device_id=d,soh_now=soh.iloc[-1] if len(soh) else np.nan,soh_drop=(soh.iloc[0]-soh.iloc[-1]) if len(soh) else np.nan,
      imb_mv=imb.iloc[-2016:].median() if len(imb) else np.nan,soc5=x[h.isin([5,6])].battery_soc_pct.median(),soc_min=x.battery_soc_pct.min(),
      peak_w=x.load_power_w.max(),p95_w=x.load_power_w.quantile(.95),med_temp=x.battery_temp_c.median(),
      pv_yield=pv/(v.pv_capacity_wp/1000) if v.pv_capacity_wp>0 else np.nan,swap=swap))
pd.DataFrame(rows).to_csv(sys.argv[3],index=False)
