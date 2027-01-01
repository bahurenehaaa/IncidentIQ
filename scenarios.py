"""Harder incident shapes: does IncidentIQ catch them, honestly?

Each scenario is 200 minutes of normal traffic with one injected pattern.
Traffic spike is the control: it should NOT alert.
"""
import random
from datetime import datetime, timedelta

from core import analyze_logs

START = datetime(2026, 12, 26, 2, 0, 0)
NORMAL = [
    ("INFO", "api", "GET /products 200"),
    ("INFO", "auth", "login success"),
    ("INFO", "payments", "payment processed"),
    ("INFO", "db", "query completed"),
    ("WARN", "api", "slow response"),
]


def line(rng, minute, level, service, message, latency):
    ts = START + timedelta(minutes=minute, seconds=rng.randint(0, 59))
    return ts, f"{ts:%Y-%m-%d %H:%M:%S} {level} {service} {message} latency_ms={latency}"


def build(scenario, seed=7):
    rng = random.Random(seed)
    lines = []
    # (start_minute, end_minute) of the injected pattern; None = should not alert
    truth = {"memory_leak": (80, 140), "cascading": (80, 115),
             "slow_burn": (80, 140), "traffic_spike": None,
             "deploy_regression": (100, 150)}[scenario]
    for minute in range(200):
        volume = rng.randint(20, 35)
        if scenario == "traffic_spike" and 80 <= minute < 100:
            volume *= 5  # lots of happy users, no errors
        for _ in range(volume):
            level, service, message = rng.choice(NORMAL)
            lines.append(line(rng, minute, level, service, message, rng.randint(20, 800)))

        if scenario == "memory_leak" and 80 <= minute < 140:
            # Latency creeps up, almost no errors: the quiet killer.
            creep = int(500 + (minute - 80) * 125)
            for _ in range(15):
                lines.append(line(rng, minute, "WARN", "api",
                                  "slow response, heap usage rising",
                                  creep + rng.randint(0, 500)))
        if scenario == "cascading":
            # db fails first, then api, then payments.
            for start, service, message in [
                    (80, "db", "connection pool exhausted, timeout waiting for connection"),
                    (90, "api", "upstream db timeout"),
                    (100, "payments", "gateway timeout after 30000ms")]:
                if start <= minute < start + 15:
                    for _ in range(18):
                        lines.append(line(rng, minute, "ERROR", service, message,
                                          rng.randint(5000, 20000)))
        if scenario == "slow_burn" and 80 <= minute < 140:
            # Error count rises gradually instead of spiking.
            for _ in range(2 + (minute - 80) // 3):
                lines.append(line(rng, minute, "ERROR", "api",
                                  "upstream 502 from inventory service",
                                  rng.randint(2000, 9000)))
        if scenario == "deploy_regression" and 100 <= minute < 150:
            # Errors begin at one exact minute and stay: a bad deploy.
            for _ in range(16):
                lines.append(line(rng, minute, "ERROR", "api",
                                  "NullPointerException in checkout v2.4.1",
                                  rng.randint(100, 900)))
    lines.sort()
    return [text for _, text in lines], truth


def overlaps(incident, truth):
    if truth is None:
        return False
    start = (START + timedelta(minutes=truth[0])).strftime("%H:%M")
    end = (START + timedelta(minutes=truth[1])).strftime("%H:%M")
    return incident["start"] <= end and incident["end"] >= start


if __name__ == "__main__":
    print(f"{'scenario':<20} {'expected':<10} {'detected':<9} result")
    for name in ["memory_leak", "cascading", "slow_burn",
                 "traffic_spike", "deploy_regression"]:
        lines, truth = build(name)
        incidents = analyze_logs(lines)["incidents"]
        if truth is None:
            ok = len(incidents) == 0
            print(f"{name:<20} {'no alert':<10} {len(incidents):<9} "
                  f"{'PASS' if ok else 'FAIL - false alarm'}")
        else:
            hit = any(overlaps(i, truth) for i in incidents)
            print(f"{name:<20} {'alert':<10} {len(incidents):<9} "
                  f"{'CAUGHT' if hit else 'MISSED'}")
            for i in incidents:
                print(f"    {i['start']}-{i['end']} {i['service']}: {i['probable_cause']}")
