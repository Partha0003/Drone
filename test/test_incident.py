"""
ResQ-AI: Incident Data Packet Verification Test Suite (STEP 11)
----------------------------------------------------------------
Verifies all 12 acceptance criteria for IncidentPacket and IncidentManager:
1. Create basic survivor incident (verify required fields, status=NEW).
2. Create fire incident (verify class=fire, risk, priority).
3. Create combined survivor + fire incident (risk=CRITICAL, priority=P1).
4. Verify sequential incident IDs (INC-001, INC-002, INC-003).
5. Verify retrieving incident by ID.
6. Verify retrieving all incidents.
7. Verify updating an existing incident preserves incident_id.
8. Verify incident packet is JSON serializable.
9. Verify required fields exist and validation logic.
10. Verify repeated observation of the same spatial incident does NOT create duplicate IDs.
11. Verify location_source remains 'simulated_gps'.
12. Verify model confidence remains strictly separate from risk score and priority.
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

from incident import IncidentPacket, IncidentManager
from risk_engine import RiskEngine
from priority_engine import PriorityEngine


def test_incident_suite():
    print("=" * 65)
    print("     RESQ-AI: INCIDENT PACKET VERIFICATION TEST (STEP 11)")
    print("=" * 65)

    manager = IncidentManager(cluster_distance_meters=35.0)
    risk_engine = RiskEngine()
    priority_engine = PriorityEngine()

    dummy_telem = {
        "gps": {"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0},
        "imu": {"roll": 2.0, "pitch": -1.0, "yaw": 87.0},
        "motion": {"speed": 12.0, "heading": 87.0},
        "source": "simulated_gps"
    }

    # TEST 1: Create basic survivor incident
    print("\n[TEST 1] Testing basic survivor incident packet creation...")
    surv_dets = [{"class": "potential_survivor", "conf": 0.91, "bbox": [100, 100, 200, 200]}]
    r1 = risk_engine.assess(surv_dets)
    p1 = priority_engine.evaluate(surv_dets, r1)
    inc1 = manager.create_incident(
        detections=surv_dets,
        location=dummy_telem["gps"],
        telemetry=dummy_telem,
        risk=r1,
        priority=p1,
        status="NEW",
        location_source="simulated_gps"
    )

    assert inc1["incident_id"] == "INC-001", f"Expected INC-001, got {inc1['incident_id']}"
    assert inc1["status"] == "NEW", f"Expected status NEW, got {inc1['status']}"
    assert "potential_survivor" in inc1["detection"]["classes"]
    assert inc1["location"]["latitude"] == 13.0827
    assert inc1["risk"]["risk_level"] == "MEDIUM"
    assert inc1["priority"]["priority"] == "P3"
    assert "timestamp" in inc1
    print(f"  [PASS] Incident {inc1['incident_id']} created with status={inc1['status']}, Priority={inc1['priority']['priority']}, Risk={inc1['risk']['risk_level']}")

    # TEST 2: Create fire incident
    print("\n[TEST 2] Testing fire incident packet creation...")
    fire_dets = [{"class": "fire", "conf": 0.88, "bbox": [300, 300, 400, 400]}]
    r2 = risk_engine.assess(fire_dets)
    p2 = priority_engine.evaluate(fire_dets, r2)
    inc2 = manager.create_incident(
        detections=fire_dets,
        location={"latitude": 13.0900, "longitude": 80.2800, "altitude": 120.0},
        telemetry=dummy_telem,
        risk=r2,
        priority=p2,
        status="NEW"
    )

    assert inc2["incident_id"] == "INC-002"
    assert "fire" in inc2["detection"]["classes"]
    assert inc2["risk"]["risk_level"] == "HIGH"
    assert inc2["priority"]["priority"] == "P2"
    print(f"  [PASS] Incident {inc2['incident_id']} created for fire: Risk={inc2['risk']['risk_level']}, Priority={inc2['priority']['priority']}")

    # TEST 3: Create combined survivor + fire incident
    print("\n[TEST 3] Testing combined survivor + fire incident packet...")
    both_dets = [
        {"class": "potential_survivor", "conf": 0.93, "bbox": [100, 100, 200, 200]},
        {"class": "fire", "conf": 0.89, "bbox": [150, 150, 250, 250]}
    ]
    r3 = risk_engine.assess(both_dets)
    p3 = priority_engine.evaluate(both_dets, r3)
    inc3 = manager.create_incident(
        detections=both_dets,
        location={"latitude": 13.0950, "longitude": 80.2850, "altitude": 120.0},
        telemetry=dummy_telem,
        risk=r3,
        priority=p3,
        status="NEW"
    )

    assert inc3["incident_id"] == "INC-003"
    assert inc3["risk"]["risk_level"] == "CRITICAL"
    assert inc3["priority"]["priority"] == "P1"
    assert inc3["priority"]["priority_label"] == "IMMEDIATE"
    print(f"  [PASS] Incident {inc3['incident_id']} evaluated to Risk={inc3['risk']['risk_level']}, Priority={inc3['priority']['priority']} ({inc3['priority']['priority_label']})")

    # TEST 4: Verify incident IDs are sequential
    print("\n[TEST 4] Testing sequential incident ID progression...")
    assert [inc1["incident_id"], inc2["incident_id"], inc3["incident_id"]] == ["INC-001", "INC-002", "INC-003"]
    print("  [PASS] Incident IDs are strictly sequential: INC-001, INC-002, INC-003.")

    # TEST 5: Verify retrieving incident by ID
    print("\n[TEST 5] Testing get_incident(id)...")
    fetched = manager.get_incident("INC-002")
    assert fetched is not None and fetched["incident_id"] == "INC-002"
    assert "fire" in fetched["detection"]["classes"]
    print(f"  [PASS] Successfully retrieved incident by ID: {fetched['incident_id']}")

    # TEST 6: Verify retrieving all incidents
    print("\n[TEST 6] Testing get_all_incidents()...")
    all_inc = manager.get_all_incidents()
    assert len(all_inc) == 3
    assert [i["incident_id"] for i in all_inc] == ["INC-001", "INC-002", "INC-003"]
    print(f"  [PASS] get_all_incidents() returned {len(all_inc)} incidents.")

    # TEST 7: Verify updating an existing incident preserves incident_id
    print("\n[TEST 7] Testing update_incident() preserving incident ID...")
    updated = manager.update_incident("INC-001", {
        "status": "UPDATED",
        "risk": {"risk_score": 99, "risk_level": "CRITICAL", "risk_reason": "Escalated hazard near survivor."},
        "priority": {"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 99}
    })
    assert updated["incident_id"] == "INC-001", "Incident ID must not change upon update"
    assert updated["status"] == "UPDATED"
    assert updated["risk"]["risk_level"] == "CRITICAL"
    assert updated["priority"]["priority"] == "P1"
    print("  [PASS] Incident INC-001 updated in-place; preserved original incident ID.")

    # TEST 8: Verify incident packet is JSON serializable
    print("\n[TEST 8] Testing JSON serializability...")
    serialized = json.dumps(inc3)
    deserialized = json.loads(serialized)
    assert deserialized["incident_id"] == "INC-003"
    assert deserialized["priority"]["priority"] == "P1"
    print("  [PASS] Incident packet is 100% JSON-serializable.")

    # TEST 9: Verify required fields and validation
    print("\n[TEST 9] Testing required fields validation...")
    assert IncidentPacket.validate(inc1) is True
    assert IncidentPacket.validate(inc2) is True
    assert IncidentPacket.validate(inc3) is True
    # Test invalid packet
    invalid_packet = {"incident_id": "INC-999"}
    assert IncidentPacket.validate(invalid_packet) is False
    print("  [PASS] All valid packets passed validation; invalid packet rejected.")

    # TEST 10: Verify repeated observation does NOT create duplicate incident IDs
    print("\n[TEST 10] Testing spatial deduplication & repeated observation...")
    # Process 5 consecutive frames at same GPS location
    loc_test = {"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0}
    for _ in range(5):
        matched = manager.process_and_sync(
            detections=surv_dets,
            telemetry=dummy_telem,
            risk=r1,
            priority=p1
        )
    assert matched["incident_id"] == "INC-001", f"Expected INC-001, got {matched['incident_id']}"
    assert matched["observation_count"] >= 5
    # Total incidents in manager must still be 3 (no new duplicate IDs created)
    assert len(manager.get_all_incidents()) == 3, f"Duplicate created! Count={len(manager.get_all_incidents())}"
    print(f"  [PASS] 5 consecutive frames matched existing INC-001 (observation_count={matched['observation_count']}). No duplicate created.")

    # TEST 11: Verify location_source remains 'simulated_gps'
    print("\n[TEST 11] Testing location_source labeling...")
    assert inc1["location_source"] == "simulated_gps"
    assert inc2["location_source"] == "simulated_gps"
    assert inc3["location_source"] == "simulated_gps"
    print("  [PASS] location_source strictly designated as 'simulated_gps'.")

    # TEST 12: Verify model confidence remains separate from risk and priority
    print("\n[TEST 12] Testing semantic separation of detection confidence vs risk vs priority...")
    det_entry = inc1["detection"]["detections"][0]
    assert det_entry["conf"] == 0.91, "Raw YOLO confidence must remain unmodified"
    assert inc1["risk"]["risk_score"] != det_entry["conf"]
    assert inc1["priority"]["priority_score"] != det_entry["conf"]
    print("  [PASS] Detection confidence (0.91), Risk Level (MEDIUM), and Priority (P3) remain distinct metrics.")

    print("\n" + "=" * 65)
    print("  ALL 12 INCIDENT PACKET VERIFICATION TESTS PASSED! [OK]")
    print("=" * 65)
    return 0


if __name__ == '__main__':
    sys.exit(test_incident_suite())
