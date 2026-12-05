"""Part 4 engine: replays a real household's year (hourly) against each option.
python part4_engine.py <clean.parquet> <devices.csv> <catalogue.csv>   -> demo table"""
import sys, numpy as np, pandas as pd
REF=4.1; RETAIL=5.80; FIXED_KW=150; SANC_KW=2; REBATE_KW=25; RESERVE=0.18; MAXPAYBACK=84; TRIPX=1.3  # months; overload counted only above 1.3x rated
IDX=pd.date_range('2025-05-01',periods=8760,freq='h')
def subsidy(kw):  # PM Surya Ghar: 30k/kW first 2 kW + 18k third kW, cap 78k
    return 0 if kw<=0 else min(kw,2)*30000+max(0,min(kw,3)-2)*18000
def build_hourly(clean,out):
    t=pd.read_parquet(clean,columns=['device_id','timestamp','grid_voltage_v','pv_power_w','load_power_w'])
    for c in ['pv_power_w','load_power_w']: t[c]=t[c].astype('float64')
    t['h']=t.timestamp.dt.floor('h'); t['out']=(t.grid_voltage_v<150).astype(float); t.loc[t.grid_voltage_v.isna(),'out']=np.nan
    H=t.groupby(['device_id','h']).agg(load_w=('load_power_w','mean'),peak_w=('load_power_w','max'),out=('out','mean'),pv_w=('pv_power_w','mean')).reset_index()
    H.to_parquet(out)
def series(H,d):
    x=H[H.device_id==d].set_index('h').reindex(IDX)
    hod=x.index.hour
    for c in ['load_w','peak_w']:
        x[c]=x[c].fillna(x.groupby(hod)[c].transform('median'))
    return (x.load_w.fillna(0).values/1000, x.peak_w.fillna(0).values, x.out.fillna(0).values, x.pv_w.fillna(0).values/1000)
def pv_shape(H,dv):
    gt=dv[dv.system_type=='grid_tie_solar']
    S=[]
    for d,r in gt.iterrows():
        x=H[H.device_id==d].set_index('h').reindex(IDX).pv_w.fillna(0).values/1000/(r.pv_capacity_wp/1000); S.append(x)
    return np.median(S,axis=0)
def sim(L,F,P,batt,kind,reserve=RESERVE):
    soc=batt; imp=exp=uns=0.0
    for i in range(len(L)):
        l,f,p=L[i],F[i],P[i]; lo=l*f; lg=l-lo; pg=p*(1-f)
        if kind in('none','gt'):
            uns+=lo; use=min(lg,pg) if kind=='gt' else 0; imp+=lg-use; exp+=(pg-use) if kind=='gt' else 0; continue
        if kind=='ups':                                   # battery backup; any PV is a separate grid-tie
            use=min(lg,pg); exp+=pg-use; rem=lg-use
            need=lo; d=min(need,soc); soc-=d; uns+=need-d
            if soc<batt: r=min(batt-soc,1.0); soc+=r; rem+=r
            imp+=rem; continue
        po=p*f                                            # hybrid
        need=lo-min(lo,po); d=min(need,soc); soc-=d; uns+=need-d
        use=min(lg,pg); ch=min(pg-use,batt-soc); soc+=ch; rem=lg-use     # surplus beyond a full battery is curtailed
        d2=min(rem,max(0,soc-reserve*batt)); soc-=d2; rem-=d2
        if soc<reserve*batt: r=min(reserve*batt-soc,1.0); soc+=r; rem+=r
        imp+=rem
    return imp,exp,uns
def bill(imp,exp,free,kwp=0):
    net=imp-exp; units=max(0.0,net/12-free)*12
    xr=1.96 if kwp<=2 else (2.14 if kwp<=3 else 2.58)
    fixed=max(0.0,FIXED_KW*SANC_KW-REBATE_KW*min(kwp,SANC_KW))*12
    return units*RETAIL-xr*max(0.0,-net)+fixed
def usable(chem,v,ah): return (0.8 if chem=='lead_acid' else 1.0)*v*ah/1000
def evaluate(L,peakW,F,existing,cat,shape,gj=False,roof_kwp=3.0,budget=1e9,failing=False):
    """existing: dict(kind,batt,pv_kwp,rated_w,v,pv_works,max_pv_kwp)"""
    k=existing['kind']; b0=existing['batt']; kw0=existing['pv_kwp']; v=existing['v']; Fo=F; Lq=L
    def run(batt,kind,kwp,works=True,rated=existing['rated_w']):
        P=shape*kwp*(1 if works else 0.01)
        imp,exp,uns=sim(Lq,Fo,P,batt,kind); return imp,exp,uns
    imp0,exp0,uns0=run(b0,k,kw0,existing['pv_works'])
    free=min(200,(imp0-exp0)/12+10) if (gj and (imp0-exp0)/12<=200) else 0
    base_bill=bill(imp0,exp0,free,kw0 if kw0>0 else 0); outE=(Lq*Fo).sum(); outH=Fo.sum()
    cover0=1-uns0/outE if outE>0 else 1
    trips0=int((peakW>TRIPX*existing['rated_w']).sum())
    rows=[dict(option='Buy nothing new',capex=0,subsidy=0,saving=0,cover=cover0,trips=trips0,note='baseline')]
    def add(name,capex,sub,imp,exp,uns,kwp,rated=None,note=''):
        sv=base_bill-bill(imp,exp,free,kwp); cv=1-uns/outE if outE>0 else 1
        tr=int((peakW>TRIPX*(rated or existing['rated_w'])).sum())
        rows.append(dict(option=name,capex=capex,subsidy=sub,saving=sv,cover=cv,trips=tr,note=note))
    if k=='hyb' and kw0>0:
        a=run(b0,k,kw0,True)
        if existing['pv_works']: add('Settings audit (Rs 600)',600,0,*a,kw0,note='saving if settings are the cause')
        else: add('Panel and wiring check + settings (Rs 600 visit)',600,0,*a,kw0,note='panels gave ~0 output all year; saving counts ONLY IF the visit restores output')
    bats=cat[(cat.category=='battery')&(cat.system_voltage_v==v)]
    for _,bt in bats.iterrows():
        if bt.usable_kwh>b0*1.2 and k in('ups','hyb') and not failing:
            a=run(bt.usable_kwh,k,kw0,existing['pv_works']); add(f'Replace battery: {bt.product_name}',bt.price_inr,0,*a,kw0)
    if failing and k in('ups','hyb'):
        fb=bats[bats.usable_kwh>=b0]
        if k=='hyb': fb=fb[fb.product_name.str.contains('LFP')]
        if len(fb):
            bt=fb.sort_values('price_inr').iloc[0]; a=run(bt.usable_kwh,k,kw0,existing['pv_works'])
            add(f'Replace failing battery now: {bt.product_name}',bt.price_inr,0,*a,kw0,note='reliability fix, not judged on payback')
    if k=='hyb':
        room=max(0,existing['max_pv_kwp']-kw0)
        for n in (1,2,3):
            if n<=room and n<=roof_kwp and existing['pv_works']:
                a=run(b0,k,kw0+n,existing['pv_works']); add(f'Add {n} kWp panels',42000*n,subsidy(n),*a,kw0+n,note='subsidy eligibility with battery to be confirmed')
    if k=='ups':
        for n in (1,2,3):
            if n<=roof_kwp:
                P=shape*n; imp,exp,uns=sim(Lq,Fo,P,b0,'ups'); add(f'Grid-tie solar {n} kWp + HELIOS-GT-3K',42000+42000*n,subsidy(n),imp,exp,uns,n)
    if trips0>0:
        add('Move heavy appliance (AC) off the inverter circuit (Rs 600 visit)',600,0,imp0,exp0,uns0,kw0,rated=1e9,note='assumes the overloading appliance is wired to mains')
        inv=cat[cat.category.isin(['home_ups','solar_hybrid'] if k=='hyb' else ['home_ups'])&(cat.rated_w>=1.15*np.percentile(peakW,99.9))].sort_values('price_inr')
        if len(inv): r=inv.iloc[0]; add(f'Upsize inverter: {r.product_name}',r.price_inr,0,imp0,exp0,uns0,kw0,rated=r.rated_w,note='stops overload trips, no bill saving')
    R=pd.DataFrame(rows); R['net_cost']=R.capex-R.subsidy; R['saving_m']=R.saving/12
    R['payback_m']=np.where(R.saving>1,R.net_cost/(R.saving/12),np.nan)
    R['outage_h_covered']=(R.cover*outH).round(0)
    return R,dict(base_bill_month=base_bill/12,imp_month=imp0/12,outage_h=outH,cover0=cover0,trips0=trips0,gj_free=free)
def recommend(R,info,budget):
    ok=R[(R.net_cost<=budget)&(R.option!='Buy nothing new')]
    if info.get('failing'):
        f=ok[ok.option.str.startswith('Replace failing')]
        if len(f): return f.iloc[0].option,'Battery is close to failing (high cell imbalance). Replace it first (avoiding a dead battery, not payback). If the AC runs on the inverter, move it off too (Rs 600) or the new battery drains the same way.'
    if info['trips0']>200:
        f=ok[ok.option.str.startswith('Move heavy')]
        if len(f): return f.iloc[0].option,'Inverter overloads %d hours a year: fix that first, then consider the rest.'%info['trips0']
    if info['cover0']<0.8:
        c=ok[ok.cover>=max(0.9,info['cover0']+0.1)].sort_values('net_cost')
        if len(c): return c.iloc[0].option,'Backup runs out in many outages; cheapest fix that restores cover.'
    b=ok[(ok.payback_m<=MAXPAYBACK)].sort_values('payback_m')
    if len(b):
        p=b.iloc[0]; return p.option,('Pays back in '+('under 1 month' if p.payback_m<1 else f'{p.payback_m:.0f} months')+'.')+((' '+p.note) if isinstance(p.note,str) and p.note else '')
    if info['trips0']>20 and len(ok[ok.option.str.startswith('Upsize')]): r=ok[ok.option.str.startswith('Upsize')].iloc[0]; return r.option,'Appliance overload trips are the real problem.'
    return 'Buy nothing new','No option pays back within 7 years or fixes a real backup gap.'
def household(d,H,dv,cat,shape,calls=None,**kw):
    r=dv.loc[d]; L,pk,F,pvm=series(H,d)
    chem=r.battery_chemistry; kind={'home_ups':'ups','solar_hybrid':'hyb','grid_tie_solar':'gt'}[r.system_type]
    ex=dict(kind=kind,batt=usable(chem,r.system_voltage_v,r.battery_capacity_ah) if chem!='none' else 0,pv_kwp=r.pv_capacity_wp/1000,
            rated_w=r.rated_w,v=r.system_voltage_v,pv_works=(pvm.sum()/365/max(r.pv_capacity_wp/1000,0.001)>0.5) if r.pv_capacity_wp>0 else True,
            max_pv_kwp=cat[cat.sku==r.sku].max_pv_wp.fillna(0).iloc[0]/1000)
    if kind=='ups': ex['pv_kwp']=0
    fl=bool(calls is not None and d in calls.index and any(c in str(calls.loc[d,'reasons']) for c in('BATTERY_FAILING','CELL_FAULT')))
    R,info=evaluate(L,pk,F,ex,cat,shape,failing=fl,**kw); info['failing']=fl; return R,info
if __name__=='__main__':
    import os
    H=pd.read_parquet('data/clean/hourly.parquet') if os.path.exists('data/clean/hourly.parquet') else (build_hourly(sys.argv[1],'data/clean/hourly.parquet') or pd.read_parquet('data/clean/hourly.parquet'))
    dv=pd.read_csv(sys.argv[2]).set_index('device_id'); cat=pd.read_csv(sys.argv[3]); shape=pv_shape(H,dv); CALLS=pd.read_csv('outputs/call_list.csv').set_index('device_id') if os.path.exists('outputs/call_list.csv') else None
    pd.set_option('display.width',250,'display.max_columns',30)
    for d in sys.argv[4:]:
        R,info=household(d,H,dv,cat,shape,calls=CALLS); rec=recommend(R,info,300000)
        print('\n==',d,dv.loc[d,'sku'],dv.loc[d,'area'],{k:round(v,2) for k,v in info.items()},'\nRECOMMEND:',rec)
        print(R[['option','net_cost','saving_m','payback_m','outage_h_covered','trips']].round(0).to_string(index=False))
