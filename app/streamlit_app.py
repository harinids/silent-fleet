"""Suryavolt 'So what should I buy?'  Run: streamlit run app/streamlit_app.py"""
import sys, os, io, datetime, pandas as pd, numpy as np, streamlit as st, altair as alt
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','src'))
import part4_engine as E
ROOT=os.path.join(os.path.dirname(__file__),'..'); D=lambda p:os.path.join(ROOT,p)
INV_EFF=0.9
P90={'Peenya Industrial Area':80,'Whitefield':60,'Electronic City Phase 1':60,'BTM Layout':31,'Marathahalli':25,'Kadugodi':70,'Koramangala':30,'Sarjapur Road':20,'Yelahanka':68,'Kengeri':75,'Jayanagar':20,'Indiranagar':15}
APPL={'Fridge':150,'Fans and LED lights':250,'TV and Wi-Fi':120,'Laptop / work desk':80,'Water pump':750,'One AC':1200}
TYPES={'Home UPS (battery + inverter)':'home_ups','Solar hybrid (panels + battery)':'solar_hybrid','Grid-tie solar (no battery)':'grid_tie_solar'}
DEMO={'SV-0018 Yelahanka: panels not working':'SV-0018','SV-0044 E-City: overloaded, failing battery':'SV-0044','SV-0008 E-City: well sized':'SV-0008','SV-0036 Peenya: UPS overloaded, outages':'SV-0036','SV-0027 Koramangala: UPS, short outages':'SV-0027'}
RC={'Critical':'#B91C1C','High':'#C2410C','Medium':'#A16207','Low':'#15803D'}
st.set_page_config(page_title='So what should I buy?',layout='wide',initial_sidebar_state='expanded')
st.markdown("""<style>
.block-container{padding-top:1.3rem;max-width:1280px}
footer,#MainMenu{visibility:hidden}
.hdr{border-bottom:2px solid #0F766E;padding-bottom:8px;margin-bottom:6px}
.hdr h1{margin:0;font-size:1.9rem;font-weight:700}
.hdr small{color:#4B5563}
.card{border:1px solid #E5E7EB;border-radius:10px;padding:14px 16px;background:#fff;min-height:112px}
.cl{font-size:.6rem;letter-spacing:.02em;text-transform:uppercase;color:#6B7280}
.cv{font-size:1.1rem;font-weight:700;margin-top:4px;line-height:1.2}
.cs{font-size:.8rem;color:#6B7280;margin-top:3px}
.tg{font-size:.58rem;border-radius:4px;padding:1px 5px;margin-left:6px;font-weight:700;letter-spacing:.04em;vertical-align:middle}
.tg.m{background:#DCFCE7;color:#166534}.tg.e{background:#FEF3C7;color:#92400E}.tg.a{background:#E5E7EB;color:#374151}
.bar{background:#E5E7EB;height:8px;border-radius:4px;margin-top:9px}.bar>div{height:8px;border-radius:4px}
.rec{background:#0B3B3A;color:#fff;border-radius:12px;padding:24px 30px;margin:12px 0 10px 0}
.rec .lab{font-size:.72rem;letter-spacing:.14em;opacity:.7}
.rec .big{font-size:1.9rem;font-weight:700;line-height:1.2;margin:6px 0}
.rec .why{opacity:.9;margin-bottom:16px;max-width:950px}
.rec .nums{display:flex;gap:60px;flex-wrap:wrap}.rec .nums span{display:block;font-size:.78rem;opacity:.7}.rec .nums b{font-size:1.7rem}
.tbl{width:100%;border-collapse:collapse;font-size:.88rem}
.tbl th{text-align:left;background:#F3F4F6;padding:8px 10px;border-bottom:1px solid #D1D5DB;font-size:.72rem;text-transform:uppercase;color:#374151}
.tbl td{padding:8px 10px;border-bottom:1px solid #E5E7EB;vertical-align:top}
.tbl tr.rc td{background:#ECFDF5;font-weight:600}
.pill{padding:2px 10px;border-radius:999px;font-size:.75rem;font-weight:700;color:#fff}
h3{font-weight:650;margin-top:1.2rem}
</style>""",unsafe_allow_html=True)
def tag(t): return {'m':'<span class="tg m">MEASURED</span>','e':'<span class="tg e">ESTIMATE</span>','a':'<span class="tg a">ASSUMPTION</span>'}.get(t,'')
def card(l,v,s='',t='',x=''): return '<div class="card"><div class="cl">%s%s</div><div class="cv">%s</div><div class="cs">%s</div>%s</div>'%(l,tag(t),v,s,x)
def bar(p,c='#0F766E'): return '<div class="bar"><div style="width:%d%%;background:%s"></div></div>'%(max(0,min(100,p)),c)
def pb(x,s): return 'n/a (no bill saving)' if s<=0.5 else ('under 1 month' if x<1 else '%s months (%.1f yr)'%(format(x,',.0f'),x/12))
def kind(o):
    if o=='Buy nothing new': return 'Baseline'
    if o.startswith('Replace failing'): return 'Reliability: avoids a dead battery'
    if o.startswith('Replace battery'): return 'Longer backup'
    if o.startswith('Move') or o.startswith('Upsize'): return 'Stops overload trips'
    if o.startswith('Panel') or o.startswith('Settings'): return 'Bill saving, if panels deliver'
    return 'Bill saving'
def src(o):
    if o=='Buy nothing new': return 'n/a'
    if o.startswith('Move'): return 'ASSUMPTION: priced like the Rs 600 service visit'
    if o.startswith('Panel') or o.startswith('Settings'): return 'Catalogue service SVC-CONFIG Rs 600'
    if o.startswith('Grid-tie') or o.startswith('Add'): return 'Catalogue (inverter + PV kit) less PM Surya Ghar subsidy'
    return 'Catalogue'
@st.cache_data
def load():
    H=pd.read_parquet(D('data/clean/hourly.parquet')); dv=pd.read_csv(D('data/raw/devices.csv')).set_index('device_id'); cat=pd.read_csv(D('data/raw/catalogue.csv'))
    cp=D('outputs/call_list.csv'); calls=pd.read_csv(cp).set_index('device_id') if os.path.exists(cp) else None
    F=pd.read_csv(D('outputs/household_facts.csv')).set_index('device_id'); shape=E.pv_shape(H,dv)
    B={d:E.household(d,H,dv,cat,shape,calls=calls)[1]['base_bill_month'] for d in dv.index}
    return H,dv,cat,shape,calls,pd.Series(B),F
H,dv,cat,shape,calls,B,F=load()
with st.sidebar:
    st.header('Customer')
    areas=sorted(dv.area.unique()); area=st.selectbox('Showroom area',areas,index=areas.index('Peenya Industrial Area'))
    typ=TYPES[st.selectbox('What do they have now?',list(TYPES))]
    bill=st.number_input('Monthly electricity bill (Rs)',0,20000,1600,100)
    budget=st.number_input('Budget (Rs)',0,500000,60000,5000)
    roof=st.slider('Roof space for solar (kWp)',0.0,5.0,3.0,0.5)
    gj=st.checkbox('Enrolled in Gruha Jyothi',False)
    st.subheader('Must stay on in a power cut')
    sel=[(k,w) for k,w in APPL.items() if st.checkbox('%s (%d W)'%(k,w),k in('Fridge','Fans and LED lights','TV and Wi-Fi'))]
    crit=sum(w for _,w in sel)
    st.divider()
    pick=st.selectbox('Real household profile',['Closest match to the customer']+list(DEMO))
if pick.startswith('Closest'):
    c0=dv[dv.system_type==typ]; d=((B[c0.index]-bill).abs()/max(bill,1)+0.3*(c0.area!=area)).idxmin()
else: d=DEMO[pick]
r=dv.loc[d]; f=F.loc[d]
R,info=E.household(d,H,dv,cat,shape,calls=calls,gj=gj,roof_kwp=roof)
rec,why=E.recommend(R,info,budget); row=R[R.option==rec].iloc[0]
risk='Low'; rsn=''
if calls is not None and d in calls.index:
    risk={1:'Critical',2:'High',3:'Medium'}.get(int(calls.loc[d,'priority']),'Low'); rsn=str(calls.loc[d,'reasons']).replace(' + ',', ')
b0=E.usable(r.battery_chemistry,r.system_voltage_v,r.battery_capacity_ah) if r.battery_chemistry!='none' else 0
st.markdown('<div class="hdr"><h1>So what should I buy?</h1><small>Suryavolt showroom advisor. Replays one real household year (12 months of 5-minute readings) against every option.</small></div>',unsafe_allow_html=True)
st.markdown('<small>%s from device readings &nbsp; %s calculated from readings and tariffs &nbsp; %s stated in docs/assumptions.md</small>'%(tag('m'),tag('e'),tag('a')),unsafe_allow_html=True)
st.caption('Replaying %s (%s, %s). Their bill is Rs %s/month; the customer says Rs %s.'%(d,r.sku,r.area,format(B[d],',.0f'),format(bill,',.0f')))
c=st.columns(5)
yl=('%.2f kWh/kWp/day'%f.pv_yield) if pd.notna(f.pv_yield) else 'No panels'
c[0].markdown(card('Household',d,'%s, %s'%(r.sku,r.area)),unsafe_allow_html=True)
c[1].markdown(card('Monthly bill','Rs '+format(info['base_bill_month'],',.0f'),('incl. fixed charge Rs 300' if not (rb:=25*min((float(r.pv_capacity_wp) if pd.notna(r.pv_capacity_wp) else 0)/1000,2)) else 'fixed charge Rs %d (Rs 300 less solar rebate Rs %d)'%(300-rb,rb)),'e'),unsafe_allow_html=True)
c[2].markdown(card('Outages','%.0f h / year'%info['outage_h'],'grid voltage below 150 V','m'),unsafe_allow_html=True)
c[3].markdown(card('Solar yield',yl,'healthy is about 4.1','m' if pd.notna(f.pv_yield) else ''),unsafe_allow_html=True)
c[4].markdown(card('Battery','%.2f kWh usable'%b0 if b0 else 'None','%s, %.0f V'%(r.battery_chemistry,r.system_voltage_v),'e'),unsafe_allow_html=True)
st.write('')
h1,h2,h3=st.columns(3)
if r.battery_chemistry=='none': hc=card('Battery health','No battery','Grid-tie unit')
elif pd.isna(f.soh_now): hc=card('Battery health','Not reported','Lead-acid units report no SOH or cell imbalance','m')
else:
    if f.imb_mv>=40: s,col='Failing: cell imbalance at or above 40 mV','#B91C1C'
    elif f.soh_now<80: s,col='Low SOH','#C2410C'
    elif f.soh_drop>=6: s,col='Ageing fast','#A16207'
    else: s,col='Healthy','#15803D'
    sw=(' Battery replaced on %s.'%f.swap) if isinstance(f.swap,str) else ''
    hc=card('Battery health (SOH)','%.0f%%'%f.soh_now,'%s. Imbalance %.0f mV, SOH down %.1f pts, 5am charge %.0f%%.%s'%(s,f.imb_mv,f.soh_drop,f.soc5,sw),'m',bar(f.soh_now,col))
h1.markdown(hc,unsafe_allow_html=True)
pr=f.peak_w/r.rated_w; ut=f.p95_w/r.rated_w
os_,oc=('Overload risk','#B91C1C') if pr>=1.4 else (('Near the limit','#A16207') if pr>=1.0 else ('Comfortable','#15803D'))
h2.markdown(card('Inverter load',os_,'Peak %s W on a %s W inverter (%.1fx). Typical high load %.0f%% of rating. %d hours above 1.3x.'%(format(f.peak_w,',.0f'),format(r.rated_w,',.0f'),pr,ut*100,info['trips0']),'m',bar(ut*100,oc)),unsafe_allow_html=True)
h3.markdown(card('Customer risk','<span class="pill" style="background:%s">%s</span>'%(RC[risk],risk),rsn if rsn else 'No Part 2 flags','m'),unsafe_allow_html=True)
st.markdown('<div class="rec"><div class="lab">RECOMMENDATION</div><div class="big">%s</div><div class="why">%s</div><div class="nums"><div><span>You pay %s</span><b>Rs %s</b></div><div><span>You save per month %s</span><b>%s</b></div><div><span>Pays back in %s</span><b>%s</b></div></div></div>'%(rec,why,tag('e'),format(row.net_cost,',.0f'),tag('e'),('Rs '+format(row.saving_m,',.0f')) if row.saving_m>0.5 else 'No bill saving',tag('e'),pb(row.payback_m,row.saving_m)),unsafe_allow_html=True)
if row.net_cost<=budget: bt,bc='Within budget: Rs %s of Rs %s used (Rs %s left)'%(format(row.net_cost,',.0f'),format(budget,',.0f'),format(budget-row.net_cost,',.0f')),'#15803D'
else: bt,bc='Over budget by Rs %s'%format(row.net_cost-budget,',.0f'),'#B91C1C'
st.markdown('<b>Budget suitability:</b> <span style="color:%s;font-weight:700">%s</span>%s'%(bc,bt,bar(100*row.net_cost/max(budget,1),bc)),unsafe_allow_html=True)
st.subheader('Why this recommendation')
w1,w2=st.columns(2)
fa=[]
if info.get('failing'): fa.append('Cell imbalance is %.0f mV; the 4 batteries replaced this year showed 41-52 mV before failing. %s'%(f.imb_mv,tag('m')))
if info['trips0']>0: fa.append('%d hours above 1.3x rated load (peak %s W on %s W). %s'%(info['trips0'],format(f.peak_w,',.0f'),format(r.rated_w,',.0f'),tag('m')))
fa.append('%.0f outage hours a year; the current battery covers %.0f%% of the outage load in the replay. %s'%(info['outage_h'],info['cover0']*100,tag('e'))+(' Lowest battery level actually reached: %.0f%%. %s%s'%(f.soc_min,tag('m'),(' The real battery fell lower than the replay shows.' if f.soc_min<15 and info['cover0']>0.9 else '')) if pd.notna(f.soc_min) else ''))
fa.append(('Replay saving: Rs %s a month. %s'%(format(row.saving_m,',.0f'),tag('e'))) if row.saving_m>0.5 else 'This option does not cut the bill; its value is %s. %s'%(kind(rec).lower(),tag('e')))
w1.markdown('**Facts behind it**\n\n'+'\n\n'.join('- '+x for x in fa),unsafe_allow_html=True)
def wn(x):
    if x.net_cost>budget: return 'over budget by Rs %s'%format(x.net_cost-budget,',.0f')
    if x.saving_m<=0.5: return 'does not reduce the bill'
    if x.payback_m>E.MAXPAYBACK: return 'pays back in %.0f months, beyond 7 years'%x.payback_m
    return 'slower payback (%.0f months)'%x.payback_m
alt_=R[(R.option!=rec)&(R.option!='Buy nothing new')].sort_values('net_cost').head(4)
w2.markdown('**Why not the others**\n\n'+'\n\n'.join('- %s: %s'%(x.option,wn(x)) for x in alt_.itertuples()))
st.subheader('Buy nothing versus upgrade, over 5 years')
n5=info['base_bill_month']*60; u5=row.net_cost+(info['base_bill_month']-row.saving_m)*60
k1,k2,k3=st.columns(3)
k1.metric('Buy nothing: 5 years of bills (Rs)',format(n5,',.0f')); k2.metric('Recommended: spend + 5 years of bills (Rs)',format(u5,',.0f'))
k3.metric('Difference (Rs)',format(abs(n5-u5),',.0f'),('ahead by upgrading' if n5>u5 else 'buying nothing is cheaper'),delta_color='normal' if n5>u5 else 'inverse')
st.caption('ESTIMATE. Does not count the value of fewer failures or longer backup.')
st.subheader('All options')
R2=pd.concat([R[R.option==rec],R[R.option!=rec].sort_values('net_cost')])
t='<table class="tbl"><tr><th>Option</th><th>You pay (Rs)</th><th>Saves (Rs/month)</th><th>Payback</th><th>Main benefit</th><th>Budget</th><th>Price source</th></tr>'
for x in R2.itertuples():
    t+='<tr%s><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>'%(' class="rc"' if x.option==rec else '',x.option,format(x.net_cost,',.0f'),format(x.saving_m,',.0f') if x.saving_m>0.5 else '0',pb(x.payback_m,x.saving_m),kind(x.option),'Within' if x.net_cost<=budget else 'Over by Rs '+format(x.net_cost-budget,',.0f'),src(x.option))
st.markdown(t+'</table>',unsafe_allow_html=True)
st.caption('Highlighted row is the recommendation. Savings, payback and cost are ESTIMATES from the replay; prices come from the catalogue less PM Surya Ghar subsidy where it applies.')
st.subheader('Comparison of all options')
g=pd.DataFrame({'Option':np.repeat(R.option.values,2),'Measure':['You pay','Saved in 5 years']*len(R),'Rs':np.ravel(np.column_stack([R.net_cost.values,R.saving_m.values*60]))})
base=alt.Chart(g).encode(y=alt.Y('Option:N',sort=list(R.option),title=None,axis=alt.Axis(labelLimit=430)),yOffset='Measure:N')
bars=base.mark_bar().encode(x=alt.X('Rs:Q',title='Rupees'),color=alt.Color('Measure:N',scale=alt.Scale(domain=['You pay','Saved in 5 years'],range=['#9CA3AF','#0F766E']),legend=alt.Legend(orient='top',title=None)))
txt=base.mark_text(align='left',dx=3,fontSize=11).encode(x='Rs:Q',text=alt.Text('Rs:Q',format=',.0f'))
st.altair_chart((bars+txt).properties(height=50*len(R)),use_container_width=True)
st.subheader('Backup time for the must-keep list')
p90=P90.get(r.area,60)/60; need=crit/1000*p90/INV_EFF; bk=[]
if crit==0: st.write('Tick at least one appliance in the sidebar.')
elif b0==0: st.write('This system has no battery: nothing stays on in a power cut.')
else:
    t='<table class="tbl"><tr><th>Appliance</th><th>Watts</th><th>Runs alone for</th></tr>'
    for k,w in sel: t+='<tr><td>%s</td><td>%d</td><td>%.1f h</td></tr>'%(k,w,b0*INV_EFF/(w/1000)); bk.append((k,w,b0*INV_EFF/(w/1000)))
    hrs=b0*INV_EFF/(crit/1000); t+='<tr class="rc"><td>All together</td><td>%d</td><td>%.1f h</td></tr></table>'%(crit,hrs)
    st.markdown(t,unsafe_allow_html=True)
    ok=hrs>=p90
    st.markdown('A bad outage in %s (90th percentile, %s) lasts %d min: <b style="color:%s">%s</b>. ESTIMATE using %d%% inverter efficiency and typical appliance watts (ASSUMPTION).'%(r.area,tag('m'),p90*60,'#15803D' if ok else '#B91C1C','covered' if ok else 'NOT covered',INV_EFF*100),unsafe_allow_html=True)
    if crit>r.rated_w: st.warning('The list (%d W) is above the inverter rating (%d W): it will trip.'%(crit,r.rated_w))
    if not ok:
        bt_=cat[(cat.category=='battery')&(cat.system_voltage_v==r.system_voltage_v)&(cat.usable_kwh>=need)].sort_values('price_inr')
        if len(bt_): st.write('Catalogue batteries that would cover it (needs %.2f kWh usable):'%need); st.dataframe(bt_[['product_name','usable_kwh','price_inr']].head(3).rename(columns={'product_name':'Battery','usable_kwh':'Usable kWh','price_inr':'Catalogue price (Rs)'}),hide_index=True,use_container_width=True)
        else: st.write('No single catalogue battery at this voltage is big enough.')
def make_pdf():
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,Spacer
    buf=io.BytesIO(); doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=34,rightMargin=34,topMargin=34,bottomMargin=34)
    ss=getSampleStyleSheet(); sm=ss['BodyText']; sm.fontSize=8.5; sm.leading=11
    P=lambda x:Paragraph(str(x),sm)
    def T(rows,w):
        tb=Table([[P(c) for c in rw] for rw in rows],colWidths=w,repeatRows=1)
        tb.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP')])); return tb
    e=[Paragraph('Suryavolt: purchase recommendation',ss['Title']),
       P('Date %s. Showroom area %s. Current system %s. Customer bill Rs %s/month. Budget Rs %s.'%(datetime.date.today().isoformat(),area,r.system_type,format(bill,',.0f'),format(budget,',.0f'))),
       P('Replayed real household %s (%s, %s) over 12 months. Customer risk: %s %s.'%(d,r.sku,r.area,risk,('('+rsn+')') if rsn else '')),Spacer(1,8),
       Paragraph('Recommendation: %s'%rec,ss['Heading2']),P(why),
       P('You pay Rs %s. You save %s per month. Payback: %s. Budget: %s.'%(format(row.net_cost,',.0f'),('Rs '+format(row.saving_m,',.0f')) if row.saving_m>0.5 else 'nothing on the bill',pb(row.payback_m,row.saving_m),bt)),Spacer(1,6),
       Paragraph('Measured from the device',ss['Heading3']),
       P('Lowest battery level reached in the year: %s (measured).'%(('%.0f%%'%f.soc_min) if pd.notna(f.soc_min) else 'not reported')),P('Outage hours a year %.0f. Peak load %s W on a %s W inverter. Battery SOH %s, cell imbalance %s mV, solar yield %s kWh/kWp/day.'%(info['outage_h'],format(f.peak_w,',.0f'),format(r.rated_w,',.0f'),('%.0f%%'%f.soh_now) if pd.notna(f.soh_now) else 'not reported',('%.0f'%f.imb_mv) if pd.notna(f.imb_mv) else 'not reported',('%.2f'%f.pv_yield) if pd.notna(f.pv_yield) else 'no panels')),
       Paragraph('Buy nothing versus upgrade, 5 years (estimate)',ss['Heading3']),
       P('Buy nothing: Rs %s in bills. Recommended: Rs %s (spend plus bills).'%(format(n5,',.0f'),format(u5,',.0f'))),Spacer(1,6),
       Paragraph('All options (estimates)',ss['Heading3']),
       T([['Option','You pay (Rs)','Saves (Rs/month)','Payback','Price source']]+[[x.option,format(x.net_cost,',.0f'),format(x.saving_m,',.0f') if x.saving_m>0.5 else '0',pb(x.payback_m,x.saving_m),src(x.option)] for x in R2.itertuples()],[165,60,65,85,150]),Spacer(1,8)]
    if bk: e+=[Paragraph('Backup time (estimate)',ss['Heading3']),T([['Appliance','Watts','Runs alone for']]+[[k,w,'%.1f h'%h_] for k,w,h_ in bk]+[['All together',crit,'%.1f h'%hrs]],[200,80,100]),Spacer(1,8)]
    e+=[Paragraph('Assumptions and sources (checked 5 Dec 2026)',ss['Heading3']),
        P('BESCOM Rs 5.80/unit and Rs 150/kW fixed charge (KERC order as reported). Export Rs 1.96-2.58/unit (KERC order 25 Aug 2026). PM Surya Ghar subsidy Rs 30,000/kW for 2 kW + Rs 18,000 for the third kW, cap Rs 78,000. Gruha Jyothi: average + 10 units, max 200. Product prices from the Suryavolt catalogue. Sanctioned load 2 kW assumed. Backup uses 90% efficiency and typical appliance watts. Full list: docs/assumptions.md.')]
    doc.build(e); return buf.getvalue()
st.divider()
try: st.download_button('Download customer report (PDF)',make_pdf(),file_name='recommendation_%s.pdf'%d,mime='application/pdf')
except ImportError: st.info('Run: pip install reportlab')
with st.expander('Assumptions and sources'):
    st.write('BESCOM Rs 5.80/unit + Rs 150/kW fixed (FY26-27); export Rs 1.96-2.58/unit (KERC 25 Aug 2026); PM Surya Ghar subsidy; Gruha Jyothi; sanctioned load 2 kW; inverter efficiency 90%; typical appliance watts; SOH bands: failing at 40 mV imbalance or more, low under 80%. See docs/assumptions.md.')

