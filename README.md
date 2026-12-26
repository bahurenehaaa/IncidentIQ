# IncidentIQ
**live demo:** https://incideniq-n.streamlit.app
AI SRE copilot for application logs. Upload logs, detect incident
windows with anomaly detection, and get an incident timeline with
probable root cause and severity.

## Problem
Small teams without a dedicated SRE/DevOps function debug production
incidents by manually reading thousands of log lines. IncidentIQ
automates the first pass: parse, measure, detect, explain.

## How it works
1. Regex log parser converts raw lines into structured records
   (timestamp, level, service, message, latency).
2. Per-minute features are built: total volume, error count,
   error rate, average latency.
3. Isolation Forest flags anomalous minutes; consecutive flagged
   minutes are grouped into incident windows.
4. Each incident is summarised with duration, error count, top
   failing service, probable cause and severity.

## Results (synthetic benchmark)
- 5,616 log lines parsed, 594 errors (10.6% error rate)
- 3 injected incidents, 3 detected with correct service and cause:
  db connection pool exhaustion, payments gateway timeout,
  auth signing-key mismatch

## Tech stack
Python, Streamlit, pandas, scikit-learn (Isolation Forest), Plotly.
Runs fully on free/open-source tooling.

## Run locally
    python -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe generate_logs.py
    .venv\Scripts\python.exe -m streamlit run app.py

Then upload sample.log in the browser.

## Limitations
- Benchmark data is synthetic with injected incidents; results show
  detection behaviour, not real-world accuracy.
- Parser currently targets one structured log format.
- Probable cause is evidence-based ranking, not causal proof.

## Roadmap
Error clustering, downloadable incident report, FastAPI endpoint,
MCP server, public deployment.