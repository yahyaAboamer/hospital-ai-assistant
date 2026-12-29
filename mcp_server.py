"""MCP server with one read-only tool: check_clinic_hours.

The app starts this file as a separate process and talks to it over stdio.
Run it alone with: python mcp_server.py
"""

import json
from pathlib import Path
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

CLINICS = json.loads((Path(__file__).parent / "clinics.json").read_text(encoding="utf-8"))["clinics"]
CLINIC_IDS = [clinic["id"] for clinic in CLINICS]

Day = Literal["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]

server = MCPServer("clinic-hours")


@server.tool(
    description=(
        "Look up the opening days and hours of one outpatient clinic. "
        f"Known clinic ids: {', '.join(CLINIC_IDS)}. "
        "If the user names a different clinic, pass that name in English. "
        "Leave day empty to get the whole week."
    ),
    annotations=ToolAnnotations(read_only_hint=True),
)
def check_clinic_hours(clinic: str, day: Day | None = None) -> dict[str, Any]:
    match = next((c for c in CLINICS if c["id"] == clinic.strip().lower()), None)
    if match is None:
        return {"found": False, "available": [{"en": c["name_en"], "ar": c["name_ar"]} for c in CLINICS]}

    hours = match["hours"] if day is None else {day: match["hours"][day]}
    return {
        "found": True,
        "name": {"en": match["name_en"], "ar": match["name_ar"]},
        "location": {"en": match["location_en"], "ar": match["location_ar"]},
        "hours": hours,  # {"sunday": ["09:00", "15:00"], "friday": None}; None means closed
    }


if __name__ == "__main__":
    server.run()  # stdio is the default transport
