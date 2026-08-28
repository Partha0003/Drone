"""
ResQ-AI: Rescue Teams Registry & ETA Configuration (STEP 16)
============================================================
Provides a trusted, server-side catalog of simulated response teams
and standardized arrival estimates for operational disaster dispatch.
"""

from typing import List, Dict, Any, Optional

# Predefined static rescue team registry for prototype dispatch
RESCUE_TEAMS: List[Dict[str, Any]] = [
    {
        "team_id": "TEAM-001",
        "name": "Ground Team Alpha",
        "type": "GROUND_RESPONSE",
        "description": "Primary ground search and rescue team.",
        "capabilities": ["Survivor Extraction", "Ground Navigation", "First Aid"]
    },
    {
        "team_id": "TEAM-002",
        "name": "Ground Team Bravo",
        "type": "GROUND_RESPONSE",
        "description": "Secondary ground search and rescue team.",
        "capabilities": ["Wildfire Containment", "Search Perimeter", "Heavy Rescue"]
    },
    {
        "team_id": "TEAM-003",
        "name": "UAV Squad Beta",
        "type": "UAV_RESPONSE",
        "description": "Aerial reconnaissance and rapid assessment team.",
        "capabilities": ["Aerial Thermal Scanning", "Live Video Feed", "Drop Kits"]
    },
    {
        "team_id": "TEAM-004",
        "name": "Medical Response Team",
        "type": "MEDICAL_RESPONSE",
        "description": "Medical support and casualty response team.",
        "capabilities": ["Emergency Triage", "Critical Stabilization", "Patient Transport"]
    }
]

# Standard predefined ETA options (prototype estimated minutes)
ALLOWED_ETA_MINUTES: List[int] = [5, 10, 15, 20, 30]


def get_all_teams() -> List[Dict[str, Any]]:
    """Return a copy of all registered rescue teams."""
    return [dict(t) for t in RESCUE_TEAMS]


def get_team_by_id(team_id: str) -> Optional[Dict[str, Any]]:
    """Look up a rescue team by its unique team_id (e.g. 'TEAM-001')."""
    if not team_id:
        return None
    for team in RESCUE_TEAMS:
        if team["team_id"] == str(team_id).strip().upper():
            return dict(team)
    return None


def is_valid_team(team_id: str) -> bool:
    """Validate if a team_id exists in the trusted server registry."""
    return get_team_by_id(team_id) is not None


def is_valid_eta(minutes: Any) -> bool:
    """Validate if estimated arrival minutes is one of the supported preset values."""
    try:
        val = int(minutes)
        return val in ALLOWED_ETA_MINUTES
    except (ValueError, TypeError):
        return False
