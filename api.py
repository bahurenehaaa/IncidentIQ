import json
import os
import urllib.request

from fastapi import FastAPI, UploadFile

from core import analyze_logs

app = FastAPI(title="IncidentIQ API")


def send_alert(result):
    """POST a Slack/Discord-compatible alert if ALERT_WEBHOOK_URL is set."""
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if not url or not result["incidents"]:
        return False
    lines = [f"IncidentIQ: {len(result['incidents'])} incident(s) detected"]
    for inc in result["incidents"]:
        lines.append(
            f"- {inc['start']}-{inc['end']} [{inc['severity']}] "
            f"{inc['service']}: {inc['probable_cause']}")
    payload = json.dumps({"text": "\n".join(lines),
                          "content": "\n".join(lines)}).encode()
    request = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(request, timeout=5)
        return True
    except Exception:
        return False


@app.get("/health")
def health():
    return {"status": "ok", "service": "IncidentIQ"}


@app.post("/analyze")
async def analyze(file: UploadFile):
    content = await file.read()
    lines = content.decode("utf-8", errors="ignore").splitlines()
    result = analyze_logs(lines)
    result["alert_sent"] = send_alert(result)
    return results