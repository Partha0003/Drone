"""
ResQ-AI: Simulated Mission Scenarios Registry
============================================
Provides deterministic simulated drone telemetry and mission context
for uploaded images during prototype demonstration.

PROTOTYPE NOTICE:
No physical drone or hardware GPS module is connected during prototype demonstrations.
All GPS coordinates and IMU telemetry values provided here are simulated to demonstrate
end-to-end edge AI incident generation, geo-tagging, risk assessment, and rescue workflows.
"""

import os
from typing import Dict, Any, Optional

SIMULATED_MISSION_SCENARIOS = {
    "person.jpg": {
        "scenario": "Potential Survivor Search",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "altitude": 120.0,
        "speed": 12.0,
        "heading": 87.0,
        "roll": 2.0,
        "pitch": -1.0,
        "yaw": 87.0,
    },
    "person": {
        "scenario": "Potential Survivor Search",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "altitude": 120.0,
        "speed": 12.0,
        "heading": 87.0,
        "roll": 2.0,
        "pitch": -1.0,
        "yaw": 87.0,
    },
    "fire.png": {
        "scenario": "Fire / Smoke Hazard",
        "latitude": 13.0831,
        "longitude": 80.2712,
        "altitude": 118.0,
        "speed": 11.5,
        "heading": 91.0,
        "roll": 1.5,
        "pitch": -0.5,
        "yaw": 91.0,
    },
    "fire": {
        "scenario": "Fire / Smoke Hazard",
        "latitude": 13.0831,
        "longitude": 80.2712,
        "altitude": 118.0,
        "speed": 11.5,
        "heading": 91.0,
        "roll": 1.5,
        "pitch": -0.5,
        "yaw": 91.0,
    },
    "person_and_fire.jpg": {
        "scenario": "Critical Combined Incident",
        "latitude": 13.0835,
        "longitude": 80.2718,
        "altitude": 115.0,
        "speed": 12.2,
        "heading": 95.0,
        "roll": 2.3,
        "pitch": -0.8,
        "yaw": 95.0,
    },
    "person_fire": {
        "scenario": "Critical Combined Incident",
        "latitude": 13.0835,
        "longitude": 80.2718,
        "altitude": 115.0,
        "speed": 12.2,
        "heading": 95.0,
        "roll": 2.3,
        "pitch": -0.8,
        "yaw": 95.0,
    },
    "both": {
        "scenario": "Critical Combined Incident",
        "latitude": 13.0835,
        "longitude": 80.2718,
        "altitude": 115.0,
        "speed": 12.2,
        "heading": 95.0,
        "roll": 2.3,
        "pitch": -0.8,
        "yaw": 95.0,
    },
}

DEFAULT_CUSTOM_SCENARIO = {
    "scenario": "Custom Test Image",
    "latitude": 13.0840,
    "longitude": 80.2725,
    "altitude": 120.0,
    "speed": 12.0,
    "heading": 90.0,
    "roll": 0.0,
    "pitch": 0.0,
    "yaw": 90.0,
}


def get_mission_telemetry(filename_or_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Get deterministic prototype simulated telemetry for a given image filename or test key.
    """
    raw_key = (filename_or_key or "").strip().lower()
    base_name = os.path.basename(raw_key).lower() if raw_key else "uploaded_image.jpg"

    scenario_data = SIMULATED_MISSION_SCENARIOS.get(
        base_name,
        SIMULATED_MISSION_SCENARIOS.get(raw_key, DEFAULT_CUSTOM_SCENARIO)
    )

    return {
        "gps": {
            "latitude": float(scenario_data["latitude"]),
            "longitude": float(scenario_data["longitude"]),
            "altitude": float(scenario_data["altitude"]),
        },
        "imu": {
            "roll": float(scenario_data["roll"]),
            "pitch": float(scenario_data["pitch"]),
            "yaw": float(scenario_data["yaw"]),
        },
        "motion": {
            "speed": float(scenario_data["speed"]),
            "heading": float(scenario_data["heading"]),
        },
        "source": "simulated",
        "scenario": scenario_data.get("scenario", "Simulated Mission"),
        "input_source": "uploaded_simulated_drone",
        "source_filename": os.path.basename(filename_or_key) if filename_or_key else "uploaded_image.jpg",
    }
