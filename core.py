import re
import pandas as pd
from sklearn.ensemble import IsolationForest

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
        rows.append({"timestamp": pd.to_datetime(ts), "level": level,
                     "service": service, "message": message,
                     "latency_ms": int(latency or 0)})
    return pd.DataFrame(rows), skipped

def recommended_action(cause):
    cause = cause.lower()
    if "connection pool" in cause:
        return "Check DB pool size, slow queries and connection leaks; add pool saturation alerts."
    if "gateway timeout" in cause:
        return "Check payment gateway latency/status, retry policy and timeout budget."
    if "signing key" in cause:
        return "Verify auth signing-key rotation and key version across services."
    return "Inspect the failing service logs around the incident window."

def analyze_logs(lines):
    df, skipped = parse_logs(lines)
    if df.empty:
        return {"parsed": 0, "skipped": skipped, "errors": 0,
                "error_rate": 0, "incidents": []}
    errors = df[df["level"] == "ERROR"]
    minute_df = df.assign(minute=df["timestamp"].dt.floor("min"))
    features = minute_df.groupby("minute").agg(
        total=("level", "size"),
        errors=("level", lambda s: (s == "ERROR").sum()),
        avg_latency=("latency_ms", "mean"),
    ).reset_index()
    features["error_rate"] = features["errors"] / features["total"]
    model = IsolationForest(contamination=0.15, random_state=42)
    features["anomaly"] = model.fit_predict(
        features[["total", "errors", "error_rate", "avg_latency"]])
    flagged = features[(features["anomaly"] == -1) & (features["errors"] >= 8)].copy()
    incidents = []
    if len(flagged):
        flagged["gap"] = flagged["minute"].diff().dt.total_seconds() / 60
        flagged["group"] = (flagged["gap"] > 2).cumsum()
        for _, group in flagged.groupby("group"):
            start, end = group["minute"].min(), group["minute"].max()
            window = errors[(errors["timestamp"] >= start) &
                            (errors["timestamp"] < end + pd.Timedelta(minutes=1))]
            if len(window) == 0:
                continue
            top = window.groupby(["service", "message"]).size().idxmax()
            incidents.append({
                "start": start.strftime("%H:%M"), "end": end.strftime("%H:%M"),
                "duration_min": int((end - start).total_seconds() / 60) + 1,
                "errors": int(len(window)), "service": top[0],
                "probable_cause": top[1],
                "severity": "HIGH" if len(window) >= 150 else "MEDIUM",
                "recommended_action": recommended_action(top[1]),
            })
    return {"parsed": int(len(df)), "skipped": int(skipped),
            "errors": int(len(errors)),
            "error_rate": round(len(errors) / len(df) * 100, 1),
            "incidents": incidents}