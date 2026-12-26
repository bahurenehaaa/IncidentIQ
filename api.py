from fastapi import FastAPI, UploadFile
from core import analyze_logs

app = FastAPI(title="IncidentIQ API")

@app.get("/health")
def health():
    return {"status": "ok", "service": "IncidentIQ"}

@app.post("/analyze")
async def analyze(file: UploadFile):
    content = await file.read()
    lines = content.decode("utf-8", errors="ignore").splitlines()
    return analyze_logs(lines)