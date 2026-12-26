import random
from datetime import datetime, timedelta
from core import analyze_logs

NORMAL = [
    ("INFO", "api", "GET /products 200"),
    ("INFO", "auth", "login success"),
    ("INFO", "payments", "payment processed"),
    ("INFO", "db", "query completed"),
    ("WARN", "api", "slow response"),
]
FAILURES = [
    ("db", "connection pool exhausted, timeout waiting for connection"),
    ("payments", "gateway timeout after 30000ms"),
    ("auth", "token validation failed, signing key mismatch"),
]

def generate(seed):
    rng = random.Random(seed)
    start = datetime(2026, 12, 26, 2, 0, 0)
    incidents = []
    cursor = 20
    for service, message in FAILURES:
        s = cursor + rng.randint(0, 25)
        length = rng.randint(7, 13)
        incidents.append({"start": s, "end": s + length,
                          "service": service, "message": message,
                          "intensity": rng.randint(12, 25)})
        cursor = s + length + 25
    lines = []
    for minute in range(200):
        base = start + timedelta(minutes=minute)
        for _ in range(rng.randint(20, 35)):
            level, service, message = rng.choice(NORMAL)
            ts = base + timedelta(seconds=rng.randint(0, 59))
            lines.append((ts, f"{ts:%Y-%m-%d %H:%M:%S} {level} {service} {message} latency_ms={rng.randint(20, 800)}"))
        for inc in incidents:
            if inc["start"] <= minute < inc["end"]:
                for _ in range(inc["intensity"]):
                    ts = base + timedelta(seconds=rng.randint(0, 59))
                    lines.append((ts, f"{ts:%Y-%m-%d %H:%M:%S} ERROR {inc['service']} {inc['message']} latency_ms={rng.randint(5000, 30000)}"))
    lines.sort()
    return [text for _, text in lines], incidents, start

total_truth = total_found = total_detected = 0
for seed in range(1, 11):
    lines, truth, start = generate(seed)
    result = analyze_logs(lines)
    detected = result["incidents"]
    found = 0
    for t in truth:
        t_start = (start + timedelta(minutes=t["start"])).strftime("%H:%M")
        t_end = (start + timedelta(minutes=t["end"])).strftime("%H:%M")
        if any(d["service"] == t["service"] and d["start"] <= t_end and d["end"] >= t_start
               for d in detected):
            found += 1
    total_truth += len(truth); total_found += found; total_detected += len(detected)
    print(f"seed {seed}: injected {len(truth)}, detected {len(detected)}, matched {found}")

print(f"\nRecall: {total_found}/{total_truth} = {total_found/total_truth:.0%}")
print(f"Detected total: {total_detected} (false alarms = {total_detected - total_found})")