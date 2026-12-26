import re
import pandas as pd
import plotly.express as px
import streamlit as st
from sklearn.ensemble import IsolationForest
from sklearn.cluster import KMeans 
from sklearn.feature_extraction.text import TfidfVectorizer

st.set_page_config(page_title="IncidentIQ", page_icon="🚨", layout="wide")

LOG_PATTERN = re.compile(
    r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) (DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL) (\S+) (.*?)(?: latency_ms=(\d+))?$"
)

def parse_logs(lines):
    rows, skipped = [], 0
    for line in lines:
        match = LOG_PATTERN.match(line.strip())
        if not match:
            skipped += 1
            continue
        ts, level, service, message, latency = match.groups()
        level = {"WARNING": "WARN", "CRITICAL": "ERROR", "FATAL": "ERROR"}.get(level, level)
        rows.append({
            "timestamp": pd.to_datetime(ts),
            "level": level,
            "service": service,
            "message": message,
            "latency_ms": int(latency or 0s),
        })
    return pd.DataFrame(rows), skipped

st.title("🚨 IncidentIQ")
st.subheader("AI SRE Copilot for application logs")

uploaded = st.file_uploader("Upload a .log or .txt file", type=["log", "txt"])

if st.button("▶ Try with sample data (3 injected incidents)"):
    with open("sample.log", encoding="utf-8") as f:
        st.session_state["lines"] = f.read().splitlines()

if uploaded is not None:
    st.session_state["lines"] = uploaded.read().decode("utf-8", errors="ignore").splitlines()

if "lines" not in st.session_state:
    st.info("Upload a log file, or click the sample button to see the dashboard.")
else:
    lines = st.session_state["lines"]
    df, skipped = parse_logs(lines)

    errors = df[df["level"] == "ERROR"]
    error_rate = len(errors) / len(df) * 100 if len(df) else 0
    top_service = errors["service"].mode().iloc[0] if len(errors) else "-"

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Log lines parsed", f"{len(df):,}")
    c2.metric("Errors", f"{len(errors):,}")
    c3.metric("Error rate", f"{error_rate:.1f}%")
    c4.metric("Top failing service", top_service)
    st.caption(f"Skipped malformed lines: {skipped}")

    per_minute = (
        df.assign(minute=df["timestamp"].dt.floor("min"))
          .groupby(["minute", "level"]).size().reset_index(name="count")
    )
    fig = px.line(per_minute, x="minute", y="count", color="level",
                  title="Log volume per minute by level")
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Detected incidents")

    minute_df = df.assign(minute=df["timestamp"].dt.floor("min"))
    features = minute_df.groupby("minute").agg(
        total=("level", "size"),
        errors=("level", lambda s: (s == "ERROR").sum()),
        avg_latency=("latency_ms", "mean"),
    ).reset_index()
    features["error_rate"] = features["errors"] / features["total"]

    model = IsolationForest(contamination=0.15, random_state=42)
    features["anomaly"] = model.fit_predict(
        features[["total", "errors", "error_rate", "avg_latency"]]
    )
    features["flagged"] = (features["anomaly"] == -1) & (features["errors"] >= 8)

    flagged = features[features["flagged"]].copy()
    incidents = []
    if len(flagged):
        flagged["gap"] = flagged["minute"].diff().dt.total_seconds() / 60
        flagged["group"] = (flagged["gap"] > 2).cumsum()
        for _, group in flagged.groupby("group"):
            start, end = group["minute"].min(), group["minute"].max()
            window = errors[
                (errors["timestamp"] >= start)
                & (errors["timestamp"] < end + pd.Timedelta(minutes=1))
            ]
            if len(window) == 0:
                continue
            top = window.groupby(["service", "message"]).size().idxmax()
            incidents.append({
                "start": start.strftime("%H:%M"),
                "end": end.strftime("%H:%M"),
                "duration_min": int((end - start).total_seconds() / 60) + 1,
                "errors": len(window),
                "service": top[0],
                "probable_cause": top[1],
                "severity": "HIGH" if len(window) >= 150 else "MEDIUM",
            })

    if incidents:
        st.dataframe(pd.DataFrame(incidents), use_container_width=True)
        def recommended_action(cause):
            cause = cause.lower()
            if "connection pool" in cause:
                return "Check DB pool size, slow queries and connection leaks; add pool saturation alerts."
            if "gateway timeout" in cause:
                return "Check payment gateway latency/status, retry policy and timeout budget."
            if "signing key" in cause:
                return "Verify auth signing-key rotation and key version across services."
            return "Inspect the failing service logs around the incident window."

        report_lines = [
            "# IncidentIQ Report",
            "",
            f"Log lines parsed: {len(df):,}",
            f"Errors: {len(errors):,} ({error_rate:.1f}%)",
            f"Incidents detected: {len(incidents)}",
            "",
        ]
        for i, inc in enumerate(incidents, 1):
            report_lines += [
                f"## Incident {i}: {inc['service']} ({inc['severity']})",
                f"- Window: {inc['start']} - {inc['end']} ({inc['duration_min']} min)",
                f"- Errors in window: {inc['errors']}",
                f"- Probable cause: {inc['probable_cause']}",
                f"- Recommended action: {recommended_action(inc['probable_cause'])}",
                "",
            ]
        report = "\n".join(report_lines)
        st.download_button(
            "Download incident report (.md)",
            report,
            file_name="incidentiq-report.md",
            mime="text/markdown",
        )
    else:
        st.success("No incidents detected.")

    st.subheader("Top error messages")
    st.dataframe(
        errors.groupby(["service", "message"]).size()
              .reset_index(name="count")
              .sort_values("count", ascending=False),
        use_container_width=True,
    )
    st.subheader("Error clusters (TF-IDF + KMeans)")
    if len(errors) >= 3:
        vectorizer = TfidfVectorizer()
        matrix = vectorizer.fit_transform(errors["message"])
        k = min(3, errors["message"].nunique())
        labels = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(matrix)
        clustered = errors.assign(cluster=labels)
        summary = (
            clustered.groupby("cluster")
            .agg(count=("message", "size"),
                 service=("service", lambda s: s.mode().iloc[0]),
                 representative_error=("message", lambda s: s.mode().iloc[0]))
            .reset_index()
            .sort_values("count", ascending=False)
        )
        st.dataframe(summary, use_container_width=True)