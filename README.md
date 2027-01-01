# IncidentIQ

🔗 **Live demo:** https://incidentiq-n.streamlit.app

AI SRE copilot for application logs. Upload logs, detect incident windows
with anomaly detection, and get an incident timeline with probable root
cause, severity and recommended action.

## Problem
Small teams without a dedicated SRE/DevOps function debug production
incidents by manually reading thousands of log lines. IncidentIQ
automates the first pass: parse, measure, detect, explain.

## How it works
1. Multi-format parser converts raw lines into structured records
   (timestamp, level, service, message, latency). Supports structured
   text, JSON logs with flexible key names, Apache/Nginx access logs,
   Apache error logs, and a generic timestamp+level fallback.
   Malformed lines are counted as skipped, not crashed on.
2. Per-minute features: total volume, error count, error rate, avg latency.
3. Two detectors: Isolation Forest flags anomalous error minutes, and a
   sustained-latency detector catches quiet memory-leak style creep with
   no error spike. Flagged minutes are grouped into incident windows,
   and fragments of the same failure are merged.
4. Each incident is summarised with duration, error count, top failing
   service, probable cause, severity and recommended action.
5. TF-IDF + KMeans clusters recurring error messages.
6. One shared core engine powers three interfaces: Streamlit dashboard,
   FastAPI endpoint, and an MCP server for AI tools.

## Architecture

```mermaid 
flowchart LR
A[Log file upload] --> B[Parser<br/>core.py]
B --> C[Per-minute features]
C --> D[Isolation Forest<br/>anomaly detection]
D --> E[Incident windows<br/>+ probable cause]
E --> F[Streamlit dashboard]
E --> G[FastAPI /analyze]
E --> H[MCP server tools]
B --> I[TF-IDF + KMeans<br/>error clusters] 
```

## Results (synthetic benchmark)
- 5,616 log lines parsed, 594 errors (10.6% error rate)
- 3 injected incidents, 3 detected with correct service and cause:
  db connection pool exhaustion, payments gateway timeout,
  auth signing-key mismatch

## Evaluation
Tested on 10 synthetic scenarios (different seeds, incident timings,
durations and intensities; 3 injected incidents each) via `evaluate.py`:
- Recall: 30/30 incidents detected (100%)
- False alarms: 0 after incident merging (was 4 extra detections)

Synthetic benchmark only — not a real-world accuracy claim.

Harder failure shapes via `scenarios.py`: memory leak (latency creep),
cascading failure (db -> api -> payments), slow burn, deploy regression
all caught; harmless traffic spike correctly does not alert.

Real public data via `loghub_test.py`: Loghub Apache error-log sample,
2,000 lines, 100% parsed (1,405 INFO / 595 ERROR), 4 incidents detected.
Parse rate only — no accuracy claim without labels.

## Interfaces
- **Dashboard:** Streamlit, deployed publicly (link above), one-click sample data
- **API:** FastAPI — `POST /analyze` with a log file returns incidents as
  JSON; set `ALERT_WEBHOOK_URL` to also POST a Slack/Discord alert
- **MCP server:** tools `analyze_log_file`, `get_incidents`, `explain_incident`

## Tech stack
Python, Streamlit, FastAPI, MCP, pandas, scikit-learn
(Isolation Forest, TF-IDF, KMeans), Plotly.
Runs fully on free/open-source tooling.

## Run locally
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe generate_logs.py
    .venv\Scripts\python.exe -m streamlit run app.py

Then click "Try with sample data" or upload sample.log.

API: `.venv\Scripts\python.exe -m uvicorn api:app --reload` → localhost:8000/docs
Evaluation: `.venv\Scripts\python.exe evaluate.py`
Scenarios: `.venv\Scripts\python.exe scenarios.py`
Real-data test: `.venv\Scripts\python.exe loghub_test.py`
Tests: `.venv\Scripts\python.exe -m pytest test_core.py -q` (7 tests)
Docker: `docker build -t incidentiq . && docker run -p 8501:8501 incidentiq`

## Limitations
- Benchmark data is synthetic with injected incidents; results show
  detection behaviour, not real-world accuracy.
- Parser covers five formats; other formats fall back to generic
  timestamp+level extraction or are counted as skipped.
- Probable cause is evidence-based ranking, not causal proof.

## Roadmap
- Historical incident comparison across uploads
- Labelled real-world evaluation
