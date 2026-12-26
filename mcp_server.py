from mcp.server.fastmcp import FastMCP
from core import analyze_logs

mcp = FastMCP("IncidentIQ")

@mcp.tool()
def analyze_log_file(path: str) -> dict:
    """Analyze an application log file and return detected incidents
    with probable root cause, severity and recommended action."""
    with open(path, encoding="utf-8", errors="ignore") as f:
        return analyze_logs(f.read().splitlines())

@mcp.tool()
def get_incidents(path: str) -> list:
    """Return only the incident timeline for a log file."""
    with open(path, encoding="utf-8", errors="ignore") as f:
        return analyze_logs(f.read().splitlines())["incidents"]

@mcp.tool()
def explain_incident(path: str, incident_index: int) -> dict:
    """Explain one detected incident (1-based index) from a log file."""
    with open(path, encoding="utf-8", errors="ignore") as f:
        incidents = analyze_logs(f.read().splitlines())["incidents"]
    if incident_index < 1 or incident_index > len(incidents):
        return {"error": f"No incident {incident_index}. Found {len(incidents)}."}
    return incidents[incident_index - 1]

if __name__ == "__main__":
    mcp.run()