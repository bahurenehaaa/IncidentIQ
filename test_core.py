"""Pytest tests for IncidentIQ core: parser formats + detection."""
from core import parse_logs, analyze_logs


def test_structured_format():
    df, skipped = parse_logs(
        ["2026-12-26 02:41:07 ERROR db pool exhausted latency_ms=9000"])
    assert len(df) == 1 and skipped == 0
    assert df.iloc[0]["level"] == "ERROR"
    assert df.iloc[0]["latency_ms"] == 9000


def test_json_format_flexible_keys():
    df, _ = parse_logs(
        ['{"ts": "2026-12-26 02:41:09", "severity": "WARNING",'
         ' "app": "api", "msg": "slow response", "duration_ms": 2400}'])
    assert len(df) == 1
    assert df.iloc[0]["level"] == "WARN"


def test_apache_access_format():
    df, _ = parse_logs(
        ['127.0.0.1 - - [26/Dec/2026:02:41:08 +0000] "GET /api/pay HTTP/1.1" 500 123'])
    assert len(df) == 1
    assert df.iloc[0]["level"] == "ERROR"


def test_apache_error_format():
    df, _ = parse_logs(
        ["[Sun Dec 04 04:47:44 2005] [error] mod_jk child workerEnv in error state 6",
         "[Sun Dec 04 04:47:44 2005] [notice] workerEnv.init() ok"])
    assert len(df) == 2
    assert list(df["level"]) == ["ERROR", "INFO"]


def test_generic_and_garbage():
    df, skipped = parse_logs(
        ["[2026-12-26 02:41:10] ERROR something exploded", "total garbage"])
    assert len(df) == 1 and skipped == 1


def test_detects_error_spike():
    lines = []
    for minute in range(60):
        for i in range(25):
            lines.append(
                f"2026-12-26 02:{minute:02d}:{i:02d} INFO api GET /products 200 latency_ms=100")
        if 30 <= minute < 40:
            for i in range(20):
                lines.append(
                    f"2026-12-26 02:{minute:02d}:{i:02d} ERROR db pool exhausted latency_ms=9000")
    result = analyze_logs(lines)
    assert len(result["incidents"]) >= 1
    assert result["incidents"][0]["service"] == "db"


def test_no_alert_on_quiet_logs():
    lines = [f"2026-12-26 02:{m:02d}:{i:02d} INFO api GET /products 200 latency_ms=100"
             for m in range(60) for i in range(25)]
    result = analyze_logs(lines)
    assert result["incidents"] == []