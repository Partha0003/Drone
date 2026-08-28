"""
ResQ-AI: SQLite Database & Persistence Verification Test Suite (STEP 12)
-------------------------------------------------------------------------
Verifies all 15 acceptance criteria for SQLite persistence:
1. Database initializes successfully and creates tables.
2. Incident can be inserted.
3. Incident can be retrieved.
4. Multiple incidents can be stored.
5. Incident can be updated.
6. Updating preserves incident_id.
7. Nested detection data survives JSON serialization.
8. Risk information survives persistence.
9. Priority information survives persistence.
10. Location survives persistence.
11. Incident status survives persistence.
12. Database can retrieve all incidents.
13. Incident can be deleted.
14. Database can be cleared.
15. Duplicate incident IDs do not create duplicate records.
+ MOST IMPORTANT TEST: Persistence across separate DatabaseManager instances (Simulated Server Restart).
"""

import sys
import os
import shutil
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


def test_database_suite():
    print("=" * 65)
    print("     RESQ-AI: SQLITE DATABASE VERIFICATION TEST (STEP 12)")
    print("=" * 65)

    test_db_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), 'temp_db'))
    os.makedirs(test_db_dir, exist_ok=True)
    test_db_path = os.path.join(test_db_dir, 'test_resq_ai.db')

    if os.path.exists(test_db_path):
        os.remove(test_db_path)

    risk_engine = RiskEngine()
    priority_engine = PriorityEngine()

    dummy_telem = {
        "gps": {"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0},
        "imu": {"roll": 2.0, "pitch": -1.0, "yaw": 87.0},
        "motion": {"speed": 12.0, "heading": 87.0},
        "source": "simulated_gps"
    }

    # TEST 1: Database initializes successfully
    print("\n[TEST 1] Testing database initialization & schema creation...")
    db = DatabaseManager(db_path=test_db_path)
    assert os.path.exists(test_db_path), "Database file was not created"
    print(f"  [PASS] SQLite database successfully created at: {test_db_path}")

    # TEST 2: Incident can be inserted
    print("\n[TEST 2] Testing incident insertion into SQLite...")
    surv_dets = [{"class": "potential_survivor", "conf": 0.92, "bbox": [100, 100, 200, 200]}]
    r1 = risk_engine.assess(surv_dets)
    p1 = priority_engine.evaluate(surv_dets, r1)
    packet1 = IncidentPacket.build(
        incident_id="INC-001",
        detections=surv_dets,
        location=dummy_telem["gps"],
        telemetry=dummy_telem,
        risk=r1,
        priority=p1,
        status="NEW",
        location_source="simulated_gps"
    )
    inserted = db.insert_incident(packet1)
    assert inserted["incident_id"] == "INC-001"
    print("  [PASS] Incident INC-001 successfully inserted.")

    # TEST 3: Incident can be retrieved
    print("\n[TEST 3] Testing incident retrieval by ID...")
    fetched1 = db.get_incident("INC-001")
    assert fetched1 is not None, "Failed to retrieve INC-001"
    assert fetched1["incident_id"] == "INC-001"
    assert fetched1["status"] == "NEW"
    print(f"  [PASS] Retrieved INC-001: Status={fetched1['status']}, Priority={fetched1['priority']['priority']}")

    # TEST 4: Multiple incidents can be stored
    print("\n[TEST 4] Testing multiple incident storage (INC-002, INC-003)...")
    fire_dets = [{"class": "fire", "conf": 0.88, "bbox": [300, 300, 400, 400]}]
    r2 = risk_engine.assess(fire_dets)
    p2 = priority_engine.evaluate(fire_dets, r2)
    packet2 = IncidentPacket.build("INC-002", fire_dets, {"latitude": 13.0900, "longitude": 80.2800, "altitude": 120.0}, dummy_telem, r2, p2, "NEW")
    db.insert_incident(packet2)

    both_dets = [
        {"class": "potential_survivor", "conf": 0.95, "bbox": [100, 100, 200, 200]},
        {"class": "fire", "conf": 0.90, "bbox": [150, 150, 250, 250]}
    ]
    r3 = risk_engine.assess(both_dets)
    p3 = priority_engine.evaluate(both_dets, r3)
    packet3 = IncidentPacket.build("INC-003", both_dets, {"latitude": 13.0950, "longitude": 80.2850, "altitude": 120.0}, dummy_telem, r3, p3, "NEW")
    db.insert_incident(packet3)

    all_incidents = db.get_all_incidents()
    assert len(all_incidents) == 3
    print(f"  [PASS] Stored {len(all_incidents)} incidents: {[i['incident_id'] for i in all_incidents]}")

    # TEST 5 & 6: Incident update & ID preservation
    print("\n[TEST 5 & 6] Testing incident update preserving incident_id...")
    packet1["status"] = "UPDATED"
    packet1["observation_count"] = 5
    packet1["risk"]["risk_level"] = "CRITICAL"
    packet1["risk"]["risk_score"] = 99
    packet1["priority"]["priority"] = "P1"
    packet1["priority"]["priority_label"] = "IMMEDIATE"
    updated = db.update_incident(packet1)
    assert updated["incident_id"] == "INC-001"

    re_fetched = db.get_incident("INC-001")
    assert re_fetched["status"] == "UPDATED"
    assert re_fetched["observation_count"] == 5
    assert re_fetched["priority"]["priority"] == "P1"
    print("  [PASS] Incident INC-001 updated in SQLite while preserving ID.")

    # TEST 7, 8, 9, 10, 11: Data field persistence
    print("\n[TEST 7-11] Testing nested detection, risk, priority, location, and telemetry persistence...")
    p3_fetched = db.get_incident("INC-003")
    assert len(p3_fetched["detection"]["detections"]) == 2
    assert "potential_survivor" in p3_fetched["detection"]["classes"]
    assert "fire" in p3_fetched["detection"]["classes"]
    assert p3_fetched["risk"]["risk_level"] == "CRITICAL"
    assert p3_fetched["risk"]["risk_score"] == r3["risk_score"]
    assert p3_fetched["priority"]["priority"] == "P1"
    assert p3_fetched["location"]["latitude"] == 13.0950
    assert p3_fetched["location_source"] == "simulated_gps"
    assert p3_fetched["telemetry"]["heading"] == 87.0
    print("  [PASS] All complex data structures, floats, integers, and nested lists survived SQLite serialization.")

    # TEST 12: Retrieve all incidents
    print("\n[TEST 12] Testing get_all_incidents()...")
    inc_list = db.get_all_incidents()
    assert len(inc_list) == 3
    print(f"  [PASS] get_all_incidents() returned all {len(inc_list)} records.")

    # TEST 13: Delete incident
    print("\n[TEST 13] Testing delete_incident()...")
    deleted = db.delete_incident("INC-002")
    assert deleted is True
    assert db.get_incident("INC-002") is None
    assert len(db.get_all_incidents()) == 2
    print("  [PASS] Successfully deleted INC-002 from database.")

    # TEST 14: Clear incidents
    print("\n[TEST 14] Testing clear_incidents()...")
    db.clear_incidents()
    assert len(db.get_all_incidents()) == 0
    print("  [PASS] Database successfully cleared.")

    # TEST 15: Duplicate incident IDs do not create duplicate records (upsert)
    print("\n[TEST 15] Testing duplicate ID prevention (upsert behavior)...")
    db.upsert_incident(packet1)
    db.upsert_incident(packet1)
    db.upsert_incident(packet1)
    assert len(db.get_all_incidents()) == 1, "Duplicate records were created for the same ID!"
    print("  [PASS] Upserting same incident 3 times resulted in exactly 1 record.")

    # =========================================================================
    # MOST IMPORTANT TEST: Persistence across instances (Simulated Restart)
    # =========================================================================
    print("\n[MOST IMPORTANT TEST] Testing persistence across separate DatabaseManager instances (Simulated Restart)...")
    db.clear_incidents()

    # Step 1: Insert incident using first database instance
    test_incident = IncidentPacket.build(
        incident_id="INC-001",
        detections=both_dets,
        location={"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0},
        telemetry=dummy_telem,
        risk=r3,
        priority=p3,
        status="NEW",
        location_source="simulated_gps"
    )
    db.insert_incident(test_incident)

    # Step 2: Delete original python database handle to simulate complete server shutdown
    del db

    # Step 3: Instantiate a completely new DatabaseManager instance pointing to the same file
    new_db = DatabaseManager(db_path=test_db_path)

    # Step 4: Verify previous incident is retrieved with 100% fidelity
    persisted_inc = new_db.get_incident("INC-001")
    assert persisted_inc is not None, "Incident was lost after restart!"
    assert persisted_inc["incident_id"] == "INC-001"
    assert persisted_inc["risk"]["risk_level"] == "CRITICAL"
    assert persisted_inc["priority"]["priority"] == "P1"
    assert persisted_inc["location"]["latitude"] == 13.0827
    assert persisted_inc["location_source"] == "simulated_gps"
    assert persisted_inc["status"] == "NEW"

    # Step 5: Test that next sequential ID counter resumes correctly from SQLite
    next_num = new_db.get_next_incident_number()
    assert next_num == 2, f"Expected next ID counter 2, got {next_num}"
    print(f"  [PASS] Server restart simulated: INC-001 preserved with 100% fidelity, next ID resumes at INC-{next_num:03d}!")

    # Cleanup temp test database
    if os.path.exists(test_db_dir):
        try:
            shutil.rmtree(test_db_dir)
        except Exception:
            pass

    print("\n" + "=" * 65)
    print("  ALL 15 SQLITE DATABASE PERSISTENCE TESTS PASSED! [OK]")
    print("=" * 65)
    return 0


if __name__ == '__main__':
    sys.exit(test_database_suite())
