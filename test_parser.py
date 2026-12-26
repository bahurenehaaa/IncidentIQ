from core import parse_logs

lines = [
    '{"timestamp": "2026-12-26 02:41:07", "level": "ERROR", "service": "db", "message": "pool exhausted", "latency_ms": 9000}',
    '{"ts": "2026-12-26 02:41:09", "severity": "WARNING", "app": "api", "msg": "slow response", "duration_ms": 2400}',
    "2026-12-26 02:41:08 INFO api ok latency_ms=12",
    '127.0.0.1 - - [26/Dec/2026:02:41:07 +0530] "GET /api/pay HTTP/1.1" 500 1234',
    "[2026-12-26 02:41:10] ERROR something exploded badly",
    "garbage line",
]

df, skipped = parse_logs(lines)
print(df)
print("skipped", skipped)