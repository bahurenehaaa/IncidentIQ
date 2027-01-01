"""Parse-rate test on real public logs (Loghub Apache sample, 2k lines).
Source: https://github.com/logpai/loghub (Apache_2k.log)
No accuracy claim: this only measures how many real lines our parser handles.
"""
import urllib.request

from core import parse_logs, analyze_logs

URL = "https://raw.githubusercontent.com/logpai/loghub/master/Apache/Apache_2k.log"

with urllib.request.urlopen(URL) as r:
    lines = r.read().decode("utf-8", errors="ignore").splitlines()

df, skipped = parse_logs(lines)
print(f"Total lines: {len(lines)}")
print(f"Parsed: {len(df)} ({len(df) / len(lines):.1%})")
print(df["level"].value_counts().to_string())

result = analyze_logs(lines)
print(f"Incidents detected: {len(result['incidents'])}")
for inc in result["incidents"][:5]:
    print(inc["start"], "-", inc["end"], inc["service"], ":", inc["probable_cause"])