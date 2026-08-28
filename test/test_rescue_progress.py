"""
ResQ-AI: Automated Acceptance Test Suite for STEP 17 — Rescue In Progress
========================================================================
Tests all 24 required unit, database, business logic, API, and authorization cases:
1. ASSIGNED incident can start rescue.
2. Status changes: ASSIGNED -> RESCUE_IN_PROGRESS
3. rescue_started_by is stored.
4. rescue_started_at is stored.
5. Assignment information remains intact.
6. Acknowledgement information remains intact.
7. Detection information remains intact.
8. Risk information remains intact.
9. Priority information remains intact.
10. GPS information remains intact.
11. Telemetry remains intact.
12. Rescue progress survives database restart.
13. NEW cannot start rescue.
14. ACKNOWLEDGED cannot start rescue.
15. Already RESCUE_IN_PROGRESS cannot start again.
16. Unknown incident returns 404.
17. Unauthenticated request rejected (401).
18. Mission Operator receives 403.
19. Rescue Coordinator can start rescue (200).
20. Client cannot spoof rescue_started_by.
21. Rolling perception does not reset RESCUE_IN_PROGRESS.
22. Dashboard contains START RESCUE UI.
23. Dashboard displays RESCUE IN PROGRESS state.
24. Status filter contains RESCUE IN PROGRESS.
"""

import os
import sys
import tempfile
import unittest
import json

# Add project root to sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.database import DatabaseManager
from app.incident import IncidentPacket, IncidentManager
from app.app import app


class TestStep17RescueProgress(unittest.TestCase):

    def setUp(self):
        # Create a clean temporary database for isolated test runs
        self.temp_db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.temp_db_path = self.temp_db_file.name
        self.temp_db_file.close()

        self.db = DatabaseManager(db_path=self.temp_db_path)
        self.manager = IncidentManager(cluster_distance_meters=35.0, db_manager=self.db)

        # Configure Flask test client
        app.config['TESTING'] = True
        app.config['SECRET_KEY'] = 'test_secret_key'
        self.client = app.test_client()

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    def _create_sample_incident(self, inc_id="INC-001", status="NEW"):
        packet = IncidentPacket.build(
            incident_id=inc_id,
            detections=[
                {"class": "potential_survivor", "conf": 0.92, "bbox": [100, 150, 200, 350]},
                {"class": "fire", "conf": 0.88, "bbox": [300, 200, 450, 400]}
            ],
            location={"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0},
            telemetry={"speed": 12.5, "heading": 90.0, "imu": {"roll": 1.2, "pitch": -0.8, "yaw": 90.0}},
            risk={"risk_score": 90, "risk_level": "CRITICAL", "risk_reason": "Survivor near fire detected.", "factors": ["potential_survivor", "fire"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Critical P1 triage."},
            status=status
        )
        return self.db.insert_incident(packet)

    def _create_assigned_incident(self, inc_id="INC-001"):
        self._create_sample_incident(inc_id=inc_id, status="NEW")
        self.db.acknowledge_incident(inc_id, username="rescuer")
        return self.db.assign_team(
            incident_id=inc_id,
            team_id="TEAM-001",
            team_name="Ground Team Alpha",
            team_type="GROUND_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=10,
        )

    # 1. ASSIGNED incident can start rescue
    def test_01_assigned_incident_can_start_rescue(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="rescuer")
        self.assertIsInstance(res, dict)
        self.assertEqual(res.get("status"), "RESCUE_IN_PROGRESS")

    # 2. Status changes: ASSIGNED -> RESCUE_IN_PROGRESS
    def test_02_status_changes_assigned_to_rescue_in_progress(self):
        self._create_assigned_incident("INC-001")
        before = self.db.get_incident("INC-001")
        self.assertEqual(before.get("status"), "ASSIGNED")

        updated = self.db.start_rescue("INC-001", username="rescuer")
        self.assertEqual(updated.get("status"), "RESCUE_IN_PROGRESS")

        persisted = self.db.get_incident("INC-001")
        self.assertEqual(persisted.get("status"), "RESCUE_IN_PROGRESS")

    # 3. rescue_started_by is stored
    def test_03_rescue_started_by_is_stored(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="lead_coordinator")
        self.assertEqual(res.get("rescue_started_by"), "lead_coordinator")

        persisted = self.db.get_incident("INC-001")
        self.assertEqual(persisted.get("rescue_started_by"), "lead_coordinator")

    # 4. rescue_started_at is stored
    def test_04_rescue_started_at_is_stored(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="rescuer")
        self.assertIsNotNone(res.get("rescue_started_at"))
        self.assertRegex(res.get("rescue_started_at"), r"^\d{2}:\d{2}:\d{2}$")

    # 5. Assignment information remains intact
    def test_05_assignment_information_remains_intact(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="rescuer")
        self.assertEqual(res.get("assigned_team_id"), "TEAM-001")
        self.assertEqual(res.get("assigned_team_name"), "Ground Team Alpha")
        self.assertEqual(res.get("assigned_team_type"), "GROUND_RESPONSE")
        self.assertEqual(res.get("assigned_by"), "rescuer")
        self.assertEqual(res.get("estimated_arrival_minutes"), 10)
        self.assertIsNotNone(res.get("assigned_at"))

    # 6. Acknowledgement information remains intact
    def test_06_acknowledgement_information_remains_intact(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="coordinator_2")
        self.assertEqual(res.get("acknowledged_by"), "rescuer")
        self.assertIsNotNone(res.get("acknowledged_at"))

    # 7. Detection information remains intact
    def test_07_detection_information_remains_intact(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="rescuer")
        det = res.get("detection", {})
        self.assertIn("potential_survivor", det.get("classes", []))
        self.assertIn("fire", det.get("classes", []))
        self.assertEqual(len(det.get("detections", [])), 2)

    # 8. Risk information remains intact
    def test_08_risk_information_remains_intact(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="rescuer")
        risk = res.get("risk", {})
        self.assertEqual(risk.get("risk_score"), 90)
        self.assertEqual(risk.get("risk_level"), "CRITICAL")
        self.assertEqual(risk.get("risk_reason"), "Survivor near fire detected.")

    # 9. Priority information remains intact
    def test_09_priority_information_remains_intact(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="rescuer")
        prio = res.get("priority", {})
        self.assertEqual(prio.get("priority"), "P1")
        self.assertEqual(prio.get("priority_label"), "IMMEDIATE")
        self.assertEqual(prio.get("priority_score"), 95)

    # 10. GPS information remains intact
    def test_10_gps_information_remains_intact(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="rescuer")
        loc = res.get("location", {})
        self.assertAlmostEqual(loc.get("latitude"), 13.0827, places=4)
        self.assertAlmostEqual(loc.get("longitude"), 80.2707, places=4)
        self.assertEqual(res.get("location_source"), "simulated_gps")

    # 11. Telemetry remains intact
    def test_11_telemetry_remains_intact(self):
        self._create_assigned_incident("INC-001")
        res = self.db.start_rescue("INC-001", username="rescuer")
        telem = res.get("telemetry", {})
        self.assertEqual(telem.get("speed"), 12.5)
        self.assertEqual(telem.get("heading"), 90.0)
        self.assertEqual(telem.get("roll"), 1.2)

    # 12. Rescue progress survives database restart
    def test_12_rescue_progress_survives_database_restart(self):
        self._create_assigned_incident("INC-001")
        self.db.start_rescue("INC-001", username="rescuer")

        # Simulate new DatabaseManager connection instance to same file
        db2 = DatabaseManager(db_path=self.temp_db_path)
        persisted = db2.get_incident("INC-001")
        self.assertIsNotNone(persisted)
        self.assertEqual(persisted.get("status"), "RESCUE_IN_PROGRESS")
        self.assertEqual(persisted.get("rescue_started_by"), "rescuer")
        self.assertIsNotNone(persisted.get("rescue_started_at"))
        self.assertEqual(persisted.get("assigned_team_name"), "Ground Team Alpha")

    # 13. NEW cannot start rescue
    def test_13_new_cannot_start_rescue(self):
        self._create_sample_incident("INC-NEW", status="NEW")
        res = self.db.start_rescue("INC-NEW", username="rescuer")
        self.assertEqual(res, "MUST_BE_ASSIGNED")

    # 14. ACKNOWLEDGED cannot start rescue
    def test_14_acknowledged_cannot_start_rescue(self):
        self._create_sample_incident("INC-ACK", status="NEW")
        self.db.acknowledge_incident("INC-ACK", username="rescuer")
        res = self.db.start_rescue("INC-ACK", username="rescuer")
        self.assertEqual(res, "MUST_BE_ASSIGNED")

    # 15. Already RESCUE_IN_PROGRESS cannot start again
    def test_15_already_rescue_in_progress_cannot_start_again(self):
        self._create_assigned_incident("INC-001")
        first = self.db.start_rescue("INC-001", username="rescuer")
        self.assertEqual(first.get("status"), "RESCUE_IN_PROGRESS")

        second = self.db.start_rescue("INC-001", username="rescuer")
        self.assertEqual(second, "ALREADY_IN_PROGRESS")

    # 16. Unknown incident returns 404
    def test_16_unknown_incident_returns_404(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        response = self.client.post('/api/incidents/INC-NONEXISTENT/start-rescue')
        self.assertEqual(response.status_code, 404)
        data = response.get_json()
        self.assertFalse(data['success'])
        self.assertIn("not found", data['error'].lower())

    # 17. Unauthenticated request rejected (401)
    def test_17_unauthenticated_request_rejected(self):
        response = self.client.post('/api/incidents/INC-001/start-rescue')
        self.assertEqual(response.status_code, 401)
        data = response.get_json()
        self.assertFalse(data['success'])

    # 18. Mission Operator receives 403
    def test_18_mission_operator_receives_403(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'operator'
            sess['role'] = 'mission_operator'

        response = self.client.post('/api/incidents/INC-001/start-rescue')
        self.assertEqual(response.status_code, 403)
        data = response.get_json()
        self.assertFalse(data['success'])

    # 19. Rescue Coordinator can start rescue (200)
    def test_19_rescue_coordinator_can_start_rescue(self):
        from app.app import incident_manager
        # Initialize an assigned incident inside app's incident_manager
        inc = self._create_assigned_incident("INC-API-01")
        incident_manager._incidents.append(inc)

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        response = self.client.post('/api/incidents/INC-API-01/start-rescue')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['incident']['status'], 'RESCUE_IN_PROGRESS')
        self.assertEqual(data['incident']['rescue_started_by'], 'rescuer')

    # 20. Client cannot spoof rescue_started_by
    def test_20_client_cannot_spoof_rescue_started_by(self):
        from app.app import incident_manager
        inc = self._create_assigned_incident("INC-SPOOF")
        incident_manager._incidents.append(inc)

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'real_coordinator'
            sess['role'] = 'rescue_coordinator'

        # Client attempts to pass spoofed username in body
        response = self.client.post(
            '/api/incidents/INC-SPOOF/start-rescue',
            data=json.dumps({"rescue_started_by": "spoofed_admin"}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data['incident']['rescue_started_by'], 'real_coordinator')

    # 21. Rolling perception does not reset RESCUE_IN_PROGRESS
    def test_21_rolling_perception_does_not_reset_rescue_in_progress(self):
        # Create assigned incident and start rescue
        inc = self._create_assigned_incident("INC-ROLL")
        self.manager._incidents.append(inc)
        self.manager.start_rescue("INC-ROLL", username="rescuer")

        # Frame 2: Same spatial location (5m offset)
        new_detections = [
            {"class": "potential_survivor", "conf": 0.95, "bbox": [105, 155, 205, 355]},
            {"class": "fire", "conf": 0.90, "bbox": [305, 205, 455, 405]}
        ]
        new_telemetry = {"gps": {"latitude": 13.08272, "longitude": 80.27072, "altitude": 120.0}}
        new_risk = {"risk_score": 92, "risk_level": "CRITICAL", "risk_reason": "Survivor near fire detected.", "factors": ["potential_survivor", "fire"]}
        new_priority = {"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 96, "priority_reason": "Critical triage."}

        synced = self.manager.process_and_sync(
            detections=new_detections,
            telemetry=new_telemetry,
            risk=new_risk,
            priority=new_priority,
        )
        self.assertIsNotNone(synced)
        self.assertEqual(synced["status"], "RESCUE_IN_PROGRESS")
        self.assertEqual(synced["rescue_started_by"], "rescuer")
        self.assertEqual(synced["assigned_team_name"], "Ground Team Alpha")
        self.assertEqual(synced["observation_count"], 2)

    # 22. Dashboard contains START RESCUE UI
    def test_22_dashboard_contains_start_rescue_ui(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        response = self.client.get('/rescuer')
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("start-rescue-modal-backdrop", html)
        self.assertIn("START RESCUE OPERATION", html)
        self.assertIn("btn-confirm-start-rescue", html)

    # 23. Dashboard displays RESCUE IN PROGRESS state
    def test_23_dashboard_displays_rescue_in_progress_state(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        response = self.client.get('/rescuer')
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("metric-in-progress", html)
        self.assertIn("modal-rescue-started-by", html)
        self.assertIn("modal-rescue-started-at", html)

    # 24. Status filter contains RESCUE IN PROGRESS
    def test_24_status_filter_contains_rescue_in_progress(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        response = self.client.get('/rescuer')
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn('<option value="RESCUE_IN_PROGRESS">Rescue In Progress</option>', html)


if __name__ == "__main__":
    unittest.main()
