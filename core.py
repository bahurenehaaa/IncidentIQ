import json
import re

import pandas as pd

from sklearn.ensemble import IsolationForest


LOG_PATTERN = re.compile(
    r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) (DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL) (\S+) (.*?)(?: latency_ms=(\d+))?$"
)

APACHE_PATTERN = re.compile(
    r'\[(\d{2}/[A-Za-z]{3}/\d{4}:\d{2}:\d{2}:\d{2}) [^\]]+\] "(\S+) (\S+) [^"]*" (\d{3})'
)

GENERIC_TS = re.compile(r"(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})")
GENERIC_LEVEL = re.compile(r"\b(DEBUG|INFO|WARN|WARNING|ERROR|CRITICAL|FATAL)\b", re.IGNORECASE)

LEVEL_MAP = {"WARNING": "WARN", "CRITICAL": "ERROR", "FATAL": "ERROR"}


def _row(ts, level, service, message, latency=0):
    level = str(level).upper()
    return {
        "timestamp": pd.to_datetime(ts),
        "level": LEVEL_MAP.get(level, level),
        "service": str(service),
        "message": str(message),
        "latency_ms": int(latency or 0),
    }


def _parse_json(line):
    try:
        data = json.loads(line)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    ts = data.get("timestamp") or data.get("time") or data.get("ts") or data.get("@timestamp")
    level = data.get("level") or data.get("severity") or "INFO"
    service = data.get("service") or data.get("app") or data.get("logger") or "unknown"
    message = data.get("message") or data.get("msg") or data.get("event") or ""
    latency = data.get("latency_ms") or data.get("duration_ms") or 0
    if ts is None:
        return None
    try:
        return _row(ts, level, service, message, latency)
    except (ValueError, TypeError):
        return None


def _parse_apache(line):
    match = APACHE_PATTERN.search(line)
    if not match:
        return None
    ts, method, path, status = match.groups()
    status = int(status)
    level = "ERROR" if status >= 500 else "WARN" if status >= 400 else "INFO"
    try:
        return _row(pd.to_datetime(ts, format="%d/%b/%Y:%H:%M:%S"),
                    level, "web", f"{method} {path} -> {status}")
    except (ValueError, TypeError):
        return None


def _parse_generic(line):
    ts_match = GENERIC_TS.search(line)
    level_match = GENERIC_LEVEL.search(line)
    if not ts_match or not level_match:
        return None
    try:
        return _row(ts_match.group(1), level_match.group(1), "unknown", line)
    except (ValueError, TypeError):
        return None


def parse_logs(lines):
    rows, skipped = [], 0
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith("{"):
            row = _parse_json(line)
            if row is None:
                skipped += 1
            else:
                rows.append(row)
            continue
        match = LOG_PATTERN.match(line)
        if match:
            ts, level, service, message, latency = match.groups()
            rows.append(_row(ts, level, service, message, latency))
            continue
        row = _parse_apache(line) or _parse_generic(line)
        if row is None:
            skipped += 1
        else:
            rows.append(row)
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