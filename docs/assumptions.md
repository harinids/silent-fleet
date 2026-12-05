# Assumptions and sources (checked 5 Dec 2026)
## Tariffs and policy
- Energy charge Rs 5.80/unit, fixed charge Rs 150/kW/month (BESCOM domestic, FY2026-27). KERC multi-year order Mar 2025, as reported by Deccan Herald (Mar 2025) and ThePrint. Primary order not opened.
- Solar rooftop rebate Rs 25/kW on fixed charge (ThePrint, same KERC order).
- Export rate, PM Surya Ghar systems: Rs 1.96 (1-2 kW), 2.14 (2-3 kW), 2.58 (above 3 kW). KERC order 25 Aug 2026, valid to 30 Jun 2029 (Energetica India 28 Aug 2026; Power Peak Digest; BESCOM SRTPV portal srtpv.bescom.org). Non-subsidised: Rs 3.89.
- PM Surya Ghar subsidy: Rs 30,000/kW first 2 kW + Rs 18,000 third kW, cap Rs 78,000. Grid-connected residential rooftop, once per connection (Business Standard 26 Aug 2026; PMO). Eligibility of hybrid-with-battery NOT confirmed.
- Gruha Jyothi: free units = own average + 10, max 200. Average above 200: nothing. Any month above 200: full bill payable (Star of Mysore 23 Nov 2025; CSIS Jan 2024).
- Not applied: FY25 true-up of 56 paise per FY25 unit (May 2026-Apr 2027, same for every option); possible 35 paise cut in 2027-28 (Deccan Herald 27 Nov 2026, not final).
## Model simplifications
- Sanctioned load assumed 2 kW (fixed charge Rs 300/month before rebate).
- Net metering: annual import/export netted, surplus paid at the export rate (monthly payment source is a secondary blog).
- Gruha Jyothi: the "any month above 200" rule is ignored.
- Taxes and surcharges not modelled.
- Overload counted only above 1.3x rated; "move AC" assumes the heavy appliance is on the inverter.
- Savings from fixing SV-0018 panels hold only if the visit restores output.
## Data
- Cleaning flags: soc 0-100, temp -10 to 80 C, grid voltage 0-300 V, outage = grid voltage below 150 V.
- Reference solar yield 4.1 kWh/kWp/day (grid-tie units 3.9-4.2). Imbalance failure level 40 mV (4 replacements only).
## Part 3
- Outage = grid voltage below 150 V; episode = consecutive readings; 5 min per reading.
- Area score = 0.5 x outage hours per unit + 0.3 x units in fleet + 0.2 x lead-acid share (each min-max scaled). Units in fleet is a PROXY for demand (no dealer sales data exists); ranking on outage hours alone gives the same top 3.
- Only 3-7 units per area: findings are indicative, not statistical proof.
- Energy needed = P90 outage minutes x P90 load during outages / 0.9 efficiency.
- Solar yield per area is pulled down by broken panels (SV-0018 Yelahanka, SV-0021 E-City), so it is not used to rank areas.
- Tier A: 80+ outage hours/unit/yr; tier B: 35-80; tier C: under 35.
- Peenya is the only area where P90 outage energy (2.0 kWh) exceeds a 100Ah lead-acid battery (0.96 kWh); LFP justified there on backup length. Elsewhere LFP/hybrid is justified by solar, bill or heavy load, not outage length.
- Showroom area for Part 4 story: Peenya (highest outage hours per unit, 178 h/yr, and top score).

## Added 5 Dec 2026
- Telemetry values are instantaneous snapshots every 5 minutes, not averages (data_dictionary.md). Energy = power x 5/60 h.
- Fault codes: E01 overload, E02 battery over-temperature, E03 low-battery shutdown, E04 cell imbalance, E05 mains out of range, E06 sensor fault. Lead-acid units do not report faults.
- grid_power_w negative = exporting. battery_current_a positive = discharging (fw 2.x).
- Add-more lead (hybrids): spare roof >= 0.5 kWp (SKU max PV minus installed PV), daytime (9am-4pm) grid import >= 1 kWh/day, battery >= 98% for under 30% of daytime readings, yield >= 2 kWh/kWp/day.
- Add-more saving = min(spare kWp x 4.1 x (1 - battery-full share), daytime grid import) x 30 days x Rs 5.80. Export credit not counted, so this is conservative.
- Result: 2 of 25 hybrids are leads (SV-0043, SV-0030), both after a battery swap. SV-0002, SV-0018, SV-0021 have broken panels, so they are not leads.
- SV-0036: simulated outage cover is 100% but the measured lowest battery level is shown beside it (soc_min).
