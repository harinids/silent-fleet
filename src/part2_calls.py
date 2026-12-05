"""Part 2 call list. python part2_calls.py clean.parquet devices.csv call_list.csv"""
import sys, pandas as pd, numpy as np
t=pd.read_parquet(sys.argv[1]); dv=pd.read_csv(sys.argv[2]).set_index('device_id')
t['h']=t.timestamp.dt.hour; t['m']=t.timestamp.dt.to_period('M')
REF=4.1  # kWh/kWp/day reference from healthy grid-tie units (3.9-4.2)
out=[]
for d,x in t.groupby('device_id'):
    v=dv.loc[d]; r=dict(device_id=d,area=v.area,sku=v.sku,reasons=[],score=0,say=[])
    def add(code,pts,msg): r['reasons'].append(code); r['score']+=pts; r['say'].append(msg)
    if v.battery_chemistry=='lfp':   # battery replaced mid-year? cycle_count resets -> judge only the current battery
        c=x.dropna(subset=['cycle_count']).set_index('timestamp').cycle_count.resample('D').last().dropna()
        k=c.diff()<-50
        if k.any(): x=x[x.timestamp>=k[k].index[0]]; r['say'].append(f'Battery was already replaced on {k[k].index[0].date()} (cycle count reset). ')
    if v.battery_chemistry!='none':
        soc5=x[x.h.isin([5,6])].battery_soc_pct.median(); socmin=x.battery_soc_pct.min()
        ratio=x.load_power_w.max()/v.rated_w
        e1=(x.fault_code=='E01').sum(); e4=(x.fault_code=='E04').sum()
        soh=x.battery_soh_pct.dropna(); drop=(soh.iloc[0]-soh.iloc[-1]) if len(soh) else 0
        if e4>500: add('CELL_FAULT',5,f'Battery cell imbalance fault logged {e4} times; BMS SOH ({soh.iloc[-1]:.0f}%) looks fine but is not. Book inspection, likely replace.')
        imb=x.cell_imbalance_mv.dropna().iloc[-2016:].median() if x.cell_imbalance_mv.notna().any() else 0; r['imb']=round(float(imb)); r['imb']=round(float(imb))
        if imb>=40: add('BATTERY_FAILING',5,f'Cell imbalance is {imb:.0f} mV (the 4 batteries replaced this year had 41-52 mV before failing). Replace before it fails.')
        if soc5<25 and v.system_type=='solar_hybrid': add('DEEP_DRAIN',4,f'Battery is empty every morning (~{soc5:.0f}% at 5am). Load runs it flat overnight; propose bigger battery or load audit. SOH already down {drop:.1f} pts.')
        if ratio>=1.4 or e1>100:
            tr='' if v.battery_chemistry=='lead_acid' else f' (overload trips: {e1})'
            add('OVERLOAD',3,f'Peak load {x.load_power_w.max():.0f} W is {ratio:.1f}x rated {v.rated_w:.0f} W{tr}. Likely the second AC/heavy appliance. Move AC to its own circuit or upsize inverter.')
        if drop>=6 and 'DEEP_DRAIN' not in r['reasons']: add('FAST_AGEING',2,f'SOH fell {drop:.1f} pts in a year.')
        if v.battery_chemistry=='lead_acid' and socmin<15: add('OUTAGE_FLAT',2,f'Battery hit {socmin:.0f}% during an outage. Backup too short for local outages; offer larger battery or LFP.')
    if v.pv_capacity_wp>0:
        nd=max(1,x.timestamp.dt.normalize().nunique()); y=x.pv_power_w.fillna(0).sum()*5/60/1000/nd/v.pv_capacity_wp*1000
        if y<0.5: add('NO_SOLAR',4,f'Panels delivered ~{y:.2f} kWh per kWp per day (healthy ~{REF}). Customer is paying for solar that is not working or not being used. Check panels/wiring/settings.')
        elif y<REF*0.65 and v.system_type=='solar_hybrid': add('SOLAR_WASTED',1,f'Only {y/REF*100:.0f}% of possible solar is used; battery fills early and sun is wasted. Add load shifting or battery.')
    if v.system_type=='solar_hybrid':
        if v.output_priority=='utility_first': add('MISCONFIG',3,'Set to utility_first: house runs on mains first, so solar saving is lost. Rs 600 settings visit.')
        elif pd.isna(v.output_priority): add('MISCONFIG',2,'Settings never entered at commissioning. Rs 600 settings audit.')
        elif v.output_priority=='solar_first' and v.charger_priority=='solar_and_utility': add('MISCONFIG',1,'Inconsistent priority settings. Rs 600 settings audit.')
    r['reasons']=' + '.join(r['reasons']); r['say']=' | '.join(r['say']); out.append(r)
o=pd.DataFrame(out); o=o[o.score>0]; o['imb']=o.imb.fillna(0)
o['priority']=np.select([o.reasons.str.contains('BATTERY_FAILING'),o.reasons.str.contains('CELL_FAULT|NO_SOLAR'),o.reasons.str.contains('OVERLOAD|OUTAGE_FLAT')],[1,2,3],4)
o=o.sort_values(['priority','imb','score'],ascending=[True,False,False])
o.to_csv(sys.argv[3],index=False); print(len(o),'units to call')
print(o[['device_id','area','priority','imb','score','reasons']].to_string(index=False))
