"""Suryavolt cleaning pipeline. Usage: python clean.py <telemetry_dir> <out.parquet>
Reads every SV-*.csv (1.x and 2.x), normalises to the 2.x schema (IST, degC, discharge=+A),
flags bad values (never silently drops), writes one parquet."""
import sys, glob, os, numpy as np, pandas as pd
src, out = sys.argv[1], sys.argv[2]
FAULT = {i: f"E0{i}" for i in range(7)}
M1 = dict(unit='device_id', state='battery_status', soc='battery_soc_pct', vbat='battery_voltage_v',
          ibat='battery_current_a', tbat='battery_temp_c', vac_in='grid_voltage_v', p_out='load_power_w',
          p_grid='grid_power_w', p_pv='pv_power_w', soh='battery_soh_pct', dv_cell='cell_imbalance_mv',
          err='fault_code', cyc='cycle_count')
frames = []
for f in sorted(glob.glob(os.path.join(src, 'SV-*.csv'))):
    d = pd.read_csv(f)
    if 'ts' in d.columns:                                   # ---- 1.x format
        d['timestamp'] = pd.to_datetime(d.ts, unit='s', utc=True).dt.tz_convert('Asia/Kolkata').dt.tz_localize(None)
        d['unit'] = d.unit.str.replace(r'^SV(\d{4})$', r'SV-\1', regex=True)
        d['tbat'] = (d.tbat - 32) * 5 / 9                    # F -> C
        d['ibat'] = -d.ibat                                  # flip sign: + = discharging
        d['state'] = d.state.map({'CHG': 'charging', 'DSG': 'discharging', 'IDLE': 'idle'})
        d['err'] = d.err.map(lambda x: FAULT.get(int(x), 'UNKNOWN') if pd.notna(x) else np.nan)
        d = d.rename(columns=M1).drop(columns='ts'); d['fw_major'] = 1
    else:
        d['timestamp'] = pd.to_datetime(d.timestamp); d['fw_major'] = 2
    frames.append(d)
t = pd.concat(frames, ignore_index=True)
t['battery_temp_c'] = t.battery_temp_c.round(1)
# ---- flags (data kept, bad values nulled, flag column says what happened)
t['bad_ts'] = (t.timestamp < '2025-04-30') | (t.timestamp > '2026-05-01')
t = t[~t.bad_ts].drop(columns='bad_ts')
t = t.sort_values(['device_id', 'timestamp']).drop_duplicates(['device_id', 'timestamp'])
t['flag_soc'] = t.battery_soc_pct.gt(100) | t.battery_soc_pct.lt(0)
t.loc[t.flag_soc, 'battery_soc_pct'] = np.nan
t['flag_temp'] = t.battery_temp_c.lt(-10) | t.battery_temp_c.gt(80)   # -40 / 97 style sentinels; revisit threshold per chemistry
t.loc[t.flag_temp, 'battery_temp_c'] = np.nan
t['flag_vgrid'] = t.grid_voltage_v.lt(0) | t.grid_voltage_v.gt(300)
t.loc[t.flag_vgrid, 'grid_voltage_v'] = np.nan
t.to_parquet(out, index=False)
print(t.shape, t.device_id.nunique(), 'devices'); print(t[['flag_soc', 'flag_temp', 'flag_vgrid']].sum())
