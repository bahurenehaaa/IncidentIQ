import json
import random
from datetime import datetime, timedelta

random.seed(42)

START = datetime(2026, 12, 26, 2, 0, 0)
MINUTES = 180

NORMAL = [
    ("INFO", "api", "GET /products 200"),
    ("INFO", "api", "POST /cart 201"),
    ("INFO", "auth", "login success"),
    ("INFO", "payments", "payment processed"),
    ("INFO", "db", "query completed"),
    ("WARN", "api", "slow response"),
]

INCIDENTS = [
    {"start": 40, "end": 52, "service": "db",
     "message": "connection pool exhausted, timeout waiting for connection"},
    {"start": 90, "end": 100, "service": "payments",
     "message": "gateway timeout after 30000ms"},
    {"start": 140, "end": 148, "service": "auth",
     "message": "token validation failed, signing key mismatch"},
]

lines = []
for minute in range(MINUTES):
    base = START + timedelta(minutes=minute)
    for _ in range(random.randint(20, 35)):
        level, service, message = random.choice(NORMAL)
        ts = base + timedelta(seconds=random.randint(0, 59))
        latency = random.randint(20, 800)
        lines.append((ts, f"{ts:%Y-%m-%d %H:%M:%S} {level} {service} {message} latency_ms={latency}"))
    for inc in INCIDENTS:
        if inc["start"] <= minute < inc["end"]:
            for _ in range(random.randint(15, 25)):
                ts = base + timedelta(seconds=random.randint(0, 59))
                lines.append((ts, f"{ts:%Y-%m-%d %H:%M:%S} ERROR {inc['service']} {inc['message']} latency_ms={random.randint(5000, 30000)}"))

lines.sort()
with open("sample.log", "w") as f:
    f.write("\n".join(text for _, text in lines))

truth = [
    {"service": i["service"], "message": i["message"],
     "start": str(START + timedelta(minutes=i["start"])),
     "end": str(START + timedelta(minutes=i["end"]))}
    for i in INCIDENTS
]
with open("incidents.json", "w") as f:
    json.dump(truth, f, indent=2)

print(f"Wrote {len(lines)} lines to sample.log")
print("Injected incidents:", len(truth))