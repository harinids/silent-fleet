# Silent Fleet (Suryavolt hackathon)

Call list, area ranking and "So what should I buy?" advisor for 54 connected home-power units (May 2025 to Apr 2026).

## Run
    pip install -r requirements.txt
    streamlit run app/streamlit_app.py

## Layout
- src/clean.py: cleans raw telemetry (UTC to IST, F to C, sentinels, duplicates)
- src/part2_calls.py: call list (outputs/call_list.csv)
- src/part3_areas.py: area ranking (outputs/part3_areas.csv)
- src/part4_engine.py: buy/no-buy engine used by the app
- src/part5_addmore.py: "should I add more?" leads
- docs/assumptions.md: every assumption and source
- Raw telemetry is not in the repo.