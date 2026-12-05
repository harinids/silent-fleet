import sys, pandas as pd
c, dv, ct, out = sys.argv[1:5]
df = pd.read_parquet(c, columns=['device_id','timestamp','pv_power_w','grid_power_w','battery_soc_pct'])
ts = pd.to_datetime(df.timestamp)
df['h'] = ts.dt.hour; df['day'] = ts.dt.date
dev = pd.read_csv(dv); cat = pd.read_csv(ct)[['sku','max_pv_wp']]
dev = dev[dev.system_type == 'solar_hybrid'].merge(cat, on='sku', how='left')
g = dict(tuple(df.groupby('device_id')))
rows = []
for r in dev.itertuples():
    x = g.get(r.device_id)
    if x is None or not r.pv_capacity_wp: continue
    n = x.day.nunique()
    yld = x.pv_power_w.sum()*5/60/1000/n/(r.pv_capacity_wp/1000)
    m = x[(x.h >= 9) & (x.h < 16)]
    imp = m.grid_power_w.clip(lower=0).sum()*5/60/1000/n
    full = (m.battery_soc_pct >= 98).mean()
    spare = max(r.max_pv_wp - r.pv_capacity_wp, 0)/1000
    extra = min(spare*4.1*(1-full), imp)
    save = extra*30*5.80
    cost = spare*42000
    pb = cost/save if save > 0 else None
    lead = spare >= 0.5 and imp >= 1 and full < 0.3 and yld >= 2
    rows.append(dict(device_id=r.device_id, area=r.area, pv_kwp=r.pv_capacity_wp/1000,
        spare_kwp=round(spare,2), yield_kwh_kwp_day=round(yld,2), day_grid_kwh=round(imp,2),
        battery_full_pct=round(full*100), save_rs_month=round(save), cost_rs=round(cost),
        payback_months=None if pb is None else round(pb), lead=lead))
o = pd.DataFrame(rows).sort_values(['lead','save_rs_month'], ascending=False)
o.to_csv(out, index=False); print(o.to_string(index=False))
