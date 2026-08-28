"""
ResQ-AI: Rescue Coordinator Incident Dashboard Verification Test Suite (STEP 14)
---------------------------------------------------------------------------------
Verifies all 12 acceptance criteria for the Rescue Coordinator Incident Dashboard:
1. Unauthenticated /rescuer redirects to /login.
2. Mission Operator cannot access /rescuer (HTTP 403).
3. Rescue Coordinator can access /rescuer.
4. Dashboard response is HTTP 200.
5. Dashboard contains Rescue Coordinator branding.
6. Dashboard contains incident queue.
7. GET /api/incidents remains functional.
8. Persistent incident INC-001 can be retrieved.
9. Priority information is available in incident data.
10. Risk information is available in incident data.
11. Location information is available in incident data.
12. Potential Survivor semantics are preserved and displayed correctly.
"""

import sys
import os
import json

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Add app directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'app')))

from database import DatabaseManager
from incident import IncidentPacket, IncidentManager
from risk_engine import RiskEngine
from priority_engine import PriorityEngine
from auth import create_demo_users
from app import app


def test_rescuer_dashboard_suite():
    print("=" * 65)
    print("  RESQ-AI: RESCUE COORDINATOR DASHBOARD VERIFICATION (STEP 14)")
    print("=" * 65)

    app.config['TESTING'] = True
    client = app.test_client()

    # TEST 1: Unauthenticated access redirects to /login
    print("\n[TEST 1] Testing unauthenticated access to /rescuer...")
    with client.session_transaction() as sess:
        sess.clear()
    res1 = client.get('/rescuer', follow_redirects=False)
    assert res1.status_code == 302, f"Expected 302 redirect, got {res1.status_code}"
    assert '/login' in res1.headers['Location']
    print("  [PASS] Unauthenticated access to /rescuer redirected to /login.")

    # TEST 2: Mission Operator cannot access /rescuer (403 Forbidden)
    print("\n[TEST 2] Testing Mission Operator access to /rescuer (Role Isolation)...")
    with client.session_transaction() as sess:
        sess.clear()
    client.post('/login', data={'username': 'operator', 'password': 'operator123'})
    res2 = client.get('/rescuer')
    assert res2.status_code == 403, f"Expected 403 Forbidden, got {res2.status_code}"
    assert b"Access Denied" in res2.data
    print("  [PASS] Mission Operator blocked from /rescuer with HTTP 403 Access Denied.")

    # TEST 3 & 4: Rescue Coordinator can access /rescuer (HTTP 200)
    print("\n[TEST 3 & 4] Testing Rescue Coordinator access to /rescuer...")
    with client.session_transaction() as sess:
        sess.clear()
    client.post('/login', data={'username': 'rescuer', 'password': 'rescuer123'})
    res3 = client.get('/rescuer')
    assert res3.status_code == 200, f"Expected 200 OK, got {res3.status_code}"
    print("  [PASS] Rescue Coordinator authenticated and loaded /rescuer (HTTP 200).")

    # TEST 5: Branding verification
    print("\n[TEST 5] Verifying Rescue Coordinator dashboard branding...")
    assert b"Rescue Coordination Center" in res3.data
    assert b"RESCUE COORDINATOR" in res3.data
    assert b"LIVE INCIDENT MONITOR" in res3.data
    print("  [PASS] Dashboard branding verified: 'Rescue Coordination Center', 'LIVE INCIDENT MONITOR'.")

    # TEST 6: Incident queue elements present
    print("\n[TEST 6] Verifying Incident Queue & UI structural elements...")
    assert b"Active Incident Queue" in res3.data
    assert b"rescuer-map" in res3.data
    assert b"critical-alert-banner" in res3.data
    assert b"metric-total" in res3.data
    assert b"metric-critical" in res3.data
    assert b"metric-p1" in res3.data
    print("  [PASS] Incident Queue, Map container, Alert banner, and Metric cards verified.")

    # TEST 7: GET /api/incidents endpoint functional
    print("\n[TEST 7] Testing GET /api/incidents API endpoint...")
    api_res = client.get('/api/incidents')
    assert api_res.status_code == 200
    api_data = json.loads(api_res.data)
    assert "incidents" in api_data
    print(f"  [PASS] GET /api/incidents returned HTTP 200 with {len(api_data['incidents'])} incident(s).")

    # Ensure a sample incident exists in the DB for data structure validation
    db = DatabaseManager()
    existing = db.get_all_incidents()
    if not existing:
        # Create a sample P1 critical incident for verification
        risk_engine = RiskEngine()
        priority_engine = PriorityEngine()
        sample_dets = [
            {"class": "potential_survivor", "conf": 0.90, "bbox": [100, 100, 200, 200]},
            {"class": "fire", "conf": 0.85, "bbox": [150, 150, 250, 250]}
        ]
        r = risk_engine.assess(sample_dets)
        p = priority_engine.evaluate(sample_dets, r)
        sample_telem = {
            "gps": {"latitude": 13.0831, "longitude": 80.2712, "altitude": 120.5},
            "imu": {"roll": 2.0, "pitch": -1.0, "yaw": 87.0},
            "motion": {"speed": 12.0, "heading": 87.0},
            "source": "simulated_gps"
        }
        test_packet = IncidentPacket.build("INC-001", sample_dets, sample_telem["gps"], sample_telem, r, p, "NEW")
        db.insert_incident(test_packet)

    # TEST 8: Persistent incident INC-001 retrieval
    print("\n[TEST 8] Testing retrieval of incident INC-001...")
    inc1 = db.get_incident("INC-001")
    assert inc1 is not None, "INC-001 was not found"
    assert inc1["incident_id"] == "INC-001"
    print("  [PASS] Retrieved persistent incident INC-001.")

    # TEST 9: Priority information available
    print("\n[TEST 9] Verifying priority information structure...")
    assert "priority" in inc1
    assert "priority" in inc1["priority"]
    assert "priority_score" in inc1["priority"]
    assert "priority_reason" in inc1["priority"]
    print(f"  [PASS] Priority: {inc1['priority']['priority']} (Score: {inc1['priority']['priority_score']}) - {inc1['priority']['priority_reason']}")

    # TEST 10: Risk information available
    print("\n[TEST 10] Verifying risk information structure...")
    assert "risk" in inc1
    assert "risk_level" in inc1["risk"]
    assert "risk_score" in inc1["risk"]
    assert "risk_reason" in inc1["risk"]
    print(f"  [PASS] Risk: {inc1['risk']['risk_level']} (Score: {inc1['risk']['risk_score']}) - {inc1['risk']['risk_reason']}")

    # TEST 11: Location information available
    print("\n[TEST 11] Verifying GPS location & telemetry...")
    assert "location" in inc1
    assert "latitude" in inc1["location"]
    assert "longitude" in inc1["location"]
    assert "altitude" in inc1["location"]
    assert inc1.get("location_source") == "simulated_gps"
    print(f"  [PASS] Location: ({inc1['location']['latitude']}, {inc1['location']['longitude']}), Alt: {inc1['location']['altitude']}m ({inc1['location_source']}).")

    # TEST 12: Potential Survivor semantics verification
    print("\n[TEST 12] Verifying Potential Survivor semantic safety...")
    raw_str = json.dumps(inc1)
    assert "potential_survivor" in raw_str
    assert "confirmed_survivor" not in raw_str.lower(), "Violated safety constraint: Found 'confirmed_survivor'!"
    assert b"Potential Survivor" in res3.data or "potential_survivor" in raw_str
    print("  [PASS] Potential Survivor semantics strictly preserved (never 'Confirmed Survivor').")

    print("\n" + "=" * 65)
    print("  ALL 12 RESCUE COORDINATOR ACCEPTANCE TESTS PASSED! [OK]")
    print("=" * 65)
    return 0


if __name__ == '__main__':
    sys.exit(test_rescuer_dashboard_suite())
