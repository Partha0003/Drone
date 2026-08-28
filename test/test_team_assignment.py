"""
ResQ-AI: Automated Acceptance Test Suite for STEP 16 — Rescue Team Assignment
=============================================================================
Tests all 24 required unit, database, business logic, API, and authorization cases:
1. Team registry validity
2. Team lookup and validation helpers
3. Allowed ETA minutes validation
4. SQLite schema migration for assignment columns
5. DatabaseManager.assign_team success
6. DatabaseManager.assign_team on non-existent incident (returns None)
7. DatabaseManager.assign_team from NEW state fails (MUST_BE_ACKNOWLEDGED)
8. DatabaseManager.assign_team when already ASSIGNED fails (ALREADY_ASSIGNED)
9. IncidentPacket.build supports assignment metadata
10. IncidentManager.assign_team updates cache and SQLite persistence
11. IncidentManager.process_and_sync preserves ASSIGNED status across video frames
12. GET /api/teams returns teams list and allowed ETAs
13. POST /api/incidents/<id>/assign unauthenticated returns 401
14. POST /api/incidents/<id>/assign with operator role returns 403 Forbidden
15. POST /api/incidents/<id>/assign with rescuer role succeeds (200 OK)
16. POST /api/incidents/<id>/assign missing team_id returns 400 Bad Request
17. POST /api/incidents/<id>/assign invalid team_id returns 400 Bad Request
18. POST /api/incidents/<id>/assign invalid ETA returns 400 Bad Request
19. POST /api/incidents/<id>/assign non-existent incident returns 404 Not Found
20. POST /api/incidents/<id>/assign on NEW incident returns 409 Conflict
21. POST /api/incidents/<id>/assign on ASSIGNED incident returns 409 Conflict
22. POST /api/incidents/<id>/assign strictly records server session username in assigned_by
23. Complete lifecycle transition: NEW -> ACKNOWLEDGED -> ASSIGNED
24. Rescuer dashboard template contains Step 16 UI components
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

from app.rescue_teams import (
    RESCUE_TEAMS,
    ALLOWED_ETA_MINUTES,
    get_all_teams,
    get_team_by_id,
    is_valid_team,
    is_valid_eta,
)
from app.database import DatabaseManager
from app.incident import IncidentPacket, IncidentManager
from app.app import app


class TestStep16TeamAssignment(unittest.TestCase):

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

    # 1. Team registry validity
    def test_01_rescue_teams_registry_structure(self):
        teams = get_all_teams()
        self.assertEqual(len(teams), 4)
        expected_ids = {"TEAM-001", "TEAM-002", "TEAM-003", "TEAM-004"}
        actual_ids = {t["team_id"] for t in teams}
        self.assertEqual(expected_ids, actual_ids)

        for team in teams:
            self.assertIn("team_id", team)
            self.assertIn("name", team)
            self.assertIn("type", team)
            self.assertIn("description", team)

    # 2. Team lookup and validation helpers
    def test_02_team_lookup_and_validation(self):
        team1 = get_team_by_id("TEAM-001")
        self.assertIsNotNone(team1)
        self.assertEqual(team1["name"], "Ground Team Alpha")
        self.assertEqual(team1["type"], "GROUND_RESPONSE")

        team3 = get_team_by_id("team-003")  # Case insensitive
        self.assertIsNotNone(team3)
        self.assertEqual(team3["name"], "UAV Squad Beta")

        self.assertIsNone(get_team_by_id("TEAM-999"))
        self.assertTrue(is_valid_team("TEAM-002"))
        self.assertFalse(is_valid_team("INVALID_TEAM"))

    # 3. Allowed ETA minutes validation
    def test_03_allowed_eta_values(self):
        self.assertEqual(ALLOWED_ETA_MINUTES, [5, 10, 15, 20, 30])
        for eta in [5, 10, 15, 20, 30]:
            self.assertTrue(is_valid_eta(eta))
            self.assertTrue(is_valid_eta(str(eta)))

        for invalid_eta in [0, 7, 25, 45, -5, "fast", None]:
            self.assertFalse(is_valid_eta(invalid_eta))

    # 4. SQLite schema migration for assignment columns
    def test_04_database_schema_has_assignment_columns(self):
        with self.db._get_connection() as conn:
            cur = conn.execute("PRAGMA table_info(incidents);")
            columns = [row["name"] for row in cur.fetchall()]

        for col in [
            "assigned_team_id",
            "assigned_team_name",
            "assigned_team_type",
            "assigned_by",
            "assigned_at",
            "estimated_arrival_minutes",
        ]:
            self.assertIn(col, columns)

    # Helper to insert a test incident
    def _create_sample_incident(self, incident_id="INC-001", status="NEW"):
        packet = IncidentPacket.build(
            incident_id=incident_id,
            detections=[{"class": "potential_survivor", "conf": 0.88, "bbox": [10, 10, 50, 50]}],
            location={"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0},
            telemetry={"speed": 12.0, "heading": 90.0},
            risk={"risk_score": 85, "risk_level": "CRITICAL", "risk_reason": "Wildfire threat", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Immediate rescue response"},
            status=status
        )
        self.db.insert_incident(packet)
        return packet

    # 5. DatabaseManager.assign_team success
    def test_05_database_assign_team_success(self):
        self._create_sample_incident("INC-001", status="NEW")
        # Must acknowledge first
        ack_res = self.db.acknowledge_incident("INC-001", "rescuer")
        self.assertIsInstance(ack_res, dict)
        self.assertEqual(ack_res["status"], "ACKNOWLEDGED")

        assign_res = self.db.assign_team(
            incident_id="INC-001",
            team_id="TEAM-001",
            team_name="Ground Team Alpha",
            team_type="GROUND_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=10,
        )

        self.assertIsInstance(assign_res, dict)
        self.assertEqual(assign_res["status"], "ASSIGNED")
        self.assertEqual(assign_res["assigned_team_id"], "TEAM-001")
        self.assertEqual(assign_res["assigned_team_name"], "Ground Team Alpha")
        self.assertEqual(assign_res["assigned_team_type"], "GROUND_RESPONSE")
        self.assertEqual(assign_res["assigned_by"], "rescuer")
        self.assertIsNotNone(assign_res["assigned_at"])
        self.assertEqual(assign_res["estimated_arrival_minutes"], 10)

        # Verify persisted row in SQLite
        persisted = self.db.get_incident("INC-001")
        self.assertEqual(persisted["status"], "ASSIGNED")
        self.assertEqual(persisted["assigned_team_id"], "TEAM-001")
        self.assertEqual(persisted["estimated_arrival_minutes"], 10)

    # 6. DatabaseManager.assign_team on non-existent incident (returns None)
    def test_06_database_assign_team_non_existent(self):
        res = self.db.assign_team(
            incident_id="INC-999",
            team_id="TEAM-001",
            team_name="Ground Team Alpha",
            team_type="GROUND_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=10,
        )
        self.assertIsNone(res)

    # 7. DatabaseManager.assign_team from NEW state fails (MUST_BE_ACKNOWLEDGED)
    def test_07_database_assign_team_from_new_fails(self):
        self._create_sample_incident("INC-002", status="NEW")
        res = self.db.assign_team(
            incident_id="INC-002",
            team_id="TEAM-001",
            team_name="Ground Team Alpha",
            team_type="GROUND_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=10,
        )
        self.assertEqual(res, "MUST_BE_ACKNOWLEDGED")

    # 8. DatabaseManager.assign_team when already ASSIGNED fails (ALREADY_ASSIGNED)
    def test_08_database_assign_team_already_assigned_fails(self):
        self._create_sample_incident("INC-003", status="NEW")
        self.db.acknowledge_incident("INC-003", "rescuer")
        self.db.assign_team(
            incident_id="INC-003",
            team_id="TEAM-001",
            team_name="Ground Team Alpha",
            team_type="GROUND_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=10,
        )

        second_attempt = self.db.assign_team(
            incident_id="INC-003",
            team_id="TEAM-002",
            team_name="Ground Team Bravo",
            team_type="GROUND_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=15,
        )
        self.assertEqual(second_attempt, "ALREADY_ASSIGNED")

    # 9. IncidentPacket.build supports assignment metadata
    def test_09_incident_packet_build_with_assignment(self):
        packet = IncidentPacket.build(
            incident_id="INC-004",
            detections=[{"class": "potential_survivor", "conf": 0.90, "bbox": [0, 0, 10, 10]}],
            location={"latitude": 13.0827, "longitude": 80.2707, "altitude": 100.0},
            telemetry={"speed": 10.0, "heading": 45.0},
            risk={"risk_score": 75, "risk_level": "HIGH", "risk_reason": "Heat", "factors": ["potential_survivor"]},
            priority={"priority": "P2", "priority_label": "HIGH", "priority_score": 80, "priority_reason": "High urgency"},
            status="ASSIGNED",
            acknowledged_at="20:00:00",
            acknowledged_by="rescuer",
            assigned_team_id="TEAM-003",
            assigned_team_name="UAV Squad Beta",
            assigned_team_type="UAV_RESPONSE",
            assigned_by="rescuer",
            assigned_at="20:05:00",
            estimated_arrival_minutes=15,
        )
        self.assertEqual(packet["status"], "ASSIGNED")
        self.assertEqual(packet["assigned_team_id"], "TEAM-003")
        self.assertEqual(packet["assigned_team_name"], "UAV Squad Beta")
        self.assertEqual(packet["assigned_team_type"], "UAV_RESPONSE")
        self.assertEqual(packet["assigned_by"], "rescuer")
        self.assertEqual(packet["assigned_at"], "20:05:00")
        self.assertEqual(packet["estimated_arrival_minutes"], 15)

    # 10. IncidentManager.assign_team updates cache and SQLite persistence
    def test_10_incident_manager_assign_team(self):
        inc = self.manager.process_and_sync(
            detections=[{"class": "potential_survivor", "conf": 0.91, "bbox": [10, 10, 50, 50]}],
            telemetry={"gps": {"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0}, "motion": {"speed": 12.0, "heading": 90.0}, "imu": {}},
            risk={"risk_score": 90, "risk_level": "CRITICAL", "risk_reason": "Immediate danger", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Immediate"}
        )
        inc_id = inc["incident_id"]

        self.manager.acknowledge_incident(inc_id, "rescuer")
        assign_res = self.manager.assign_team(
            incident_id=inc_id,
            team_id="TEAM-004",
            team_name="Medical Response Team",
            team_type="MEDICAL_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=5,
        )

        self.assertIsInstance(assign_res, dict)
        self.assertEqual(assign_res["status"], "ASSIGNED")
        self.assertEqual(assign_res["assigned_team_id"], "TEAM-004")
        self.assertEqual(assign_res["estimated_arrival_minutes"], 5)

        # Check retrieval from manager
        retrieved = self.manager.get_incident(inc_id)
        self.assertEqual(retrieved["status"], "ASSIGNED")
        self.assertEqual(retrieved["assigned_team_name"], "Medical Response Team")

    # 11. IncidentManager.process_and_sync preserves ASSIGNED status across video frames
    def test_11_process_and_sync_preserves_assigned(self):
        inc = self.manager.process_and_sync(
            detections=[{"class": "potential_survivor", "conf": 0.85, "bbox": [10, 10, 50, 50]}],
            telemetry={"gps": {"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0}, "motion": {"speed": 12.0, "heading": 90.0}, "imu": {}},
            risk={"risk_score": 90, "risk_level": "CRITICAL", "risk_reason": "Wildfire danger", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "P1 immediate"}
        )
        inc_id = inc["incident_id"]
        self.manager.acknowledge_incident(inc_id, "rescuer")
        self.manager.assign_team(
            incident_id=inc_id,
            team_id="TEAM-001",
            team_name="Ground Team Alpha",
            team_type="GROUND_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=10,
        )

        # Simulate subsequent camera video frames matching same location
        for _ in range(5):
            updated_frame = self.manager.process_and_sync(
                detections=[{"class": "potential_survivor", "conf": 0.89, "bbox": [12, 12, 52, 52]}],
                telemetry={"gps": {"latitude": 13.082705, "longitude": 80.270705, "altitude": 120.0}, "motion": {"speed": 12.0, "heading": 90.0}, "imu": {}},
                risk={"risk_score": 90, "risk_level": "CRITICAL", "risk_reason": "Wildfire danger", "factors": ["potential_survivor"]},
                priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "P1 immediate"}
            )
            # Status and assignment fields MUST remain ASSIGNED and not revert!
            self.assertEqual(updated_frame["status"], "ASSIGNED")
            self.assertEqual(updated_frame["assigned_team_id"], "TEAM-001")
            self.assertEqual(updated_frame["assigned_team_name"], "Ground Team Alpha")
            self.assertEqual(updated_frame["assigned_by"], "rescuer")
            self.assertEqual(updated_frame["estimated_arrival_minutes"], 10)

    # 12. GET /api/teams returns teams list and allowed ETAs
    def test_12_api_get_teams_endpoint(self):
        resp = self.client.get('/api/teams')
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.data)
        self.assertIn("teams", data)
        self.assertIn("allowed_etas", data)
        self.assertEqual(len(data["teams"]), 4)
        self.assertEqual(data["allowed_etas"], [5, 10, 15, 20, 30])

    # 13. POST /api/incidents/<id>/assign unauthenticated returns 401
    def test_13_api_assign_unauthenticated(self):
        resp = self.client.post('/api/incidents/INC-001/assign', json={
            "team_id": "TEAM-001",
            "estimated_arrival_minutes": 10
        })
        self.assertEqual(resp.status_code, 401)
        data = json.loads(resp.data)
        self.assertFalse(data["success"])

    # 14. POST /api/incidents/<id>/assign with operator role returns 403 Forbidden
    def test_14_api_assign_operator_forbidden(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'operator'
            sess['role'] = 'mission_operator'

        resp = self.client.post('/api/incidents/INC-001/assign', json={
            "team_id": "TEAM-001",
            "estimated_arrival_minutes": 10
        })
        self.assertEqual(resp.status_code, 403)
        data = json.loads(resp.data)
        self.assertFalse(data["success"])

    # 15. POST /api/incidents/<id>/assign with rescuer role succeeds (200 OK)
    def test_15_api_assign_rescuer_success(self):
        # Create and acknowledge incident in global incident_manager
        from app.app import incident_manager
        inc = incident_manager.process_and_sync(
            detections=[{"class": "potential_survivor", "conf": 0.85, "bbox": [10, 10, 50, 50]}],
            telemetry={"gps": {"latitude": 13.1000, "longitude": 80.3000, "altitude": 120.0}, "motion": {"speed": 12.0, "heading": 90.0}, "imu": {}},
            risk={"risk_score": 85, "risk_level": "CRITICAL", "risk_reason": "Wildfire", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Immediate"}
        )
        inc_id = inc["incident_id"]
        incident_manager.acknowledge_incident(inc_id, "rescuer")

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.post(f'/api/incidents/{inc_id}/assign', json={
            "team_id": "TEAM-001",
            "estimated_arrival_minutes": 10
        })
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.data)
        self.assertTrue(data["success"])
        self.assertEqual(data["incident"]["status"], "ASSIGNED")
        self.assertEqual(data["incident"]["assigned_team_id"], "TEAM-001")
        self.assertEqual(data["incident"]["assigned_team_name"], "Ground Team Alpha")
        self.assertEqual(data["incident"]["estimated_arrival_minutes"], 10)

    # 16. POST /api/incidents/<id>/assign missing team_id returns 400 Bad Request
    def test_16_api_assign_missing_team_id(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.post('/api/incidents/INC-001/assign', json={
            "estimated_arrival_minutes": 10
        })
        self.assertEqual(resp.status_code, 400)
        data = json.loads(resp.data)
        self.assertFalse(data["success"])

    # 17. POST /api/incidents/<id>/assign invalid team_id returns 400 Bad Request
    def test_17_api_assign_invalid_team_id(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.post('/api/incidents/INC-001/assign', json={
            "team_id": "TEAM-999",
            "estimated_arrival_minutes": 10
        })
        self.assertEqual(resp.status_code, 400)
        data = json.loads(resp.data)
        self.assertFalse(data["success"])

    # 18. POST /api/incidents/<id>/assign invalid ETA returns 400 Bad Request
    def test_18_api_assign_invalid_eta(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.post('/api/incidents/INC-001/assign', json={
            "team_id": "TEAM-001",
            "estimated_arrival_minutes": 45  # Not in allowed list
        })
        self.assertEqual(resp.status_code, 400)
        data = json.loads(resp.data)
        self.assertFalse(data["success"])

    # 19. POST /api/incidents/<id>/assign non-existent incident returns 404 Not Found
    def test_19_api_assign_non_existent(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.post('/api/incidents/INC-NON-EXISTENT/assign', json={
            "team_id": "TEAM-001",
            "estimated_arrival_minutes": 10
        })
        self.assertEqual(resp.status_code, 404)
        data = json.loads(resp.data)
        self.assertFalse(data["success"])

    # 20. POST /api/incidents/<id>/assign on NEW incident returns 409 Conflict
    def test_20_api_assign_on_new_incident_returns_409(self):
        from app.app import incident_manager
        inc = incident_manager.process_and_sync(
            detections=[{"class": "potential_survivor", "conf": 0.85, "bbox": [10, 10, 50, 50]}],
            telemetry={"gps": {"latitude": 13.1500, "longitude": 80.3500, "altitude": 120.0}, "motion": {"speed": 12.0, "heading": 90.0}, "imu": {}},
            risk={"risk_score": 85, "risk_level": "CRITICAL", "risk_reason": "Wildfire", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Immediate"}
        )
        inc_id = inc["incident_id"]
        # Do NOT acknowledge

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.post(f'/api/incidents/{inc_id}/assign', json={
            "team_id": "TEAM-001",
            "estimated_arrival_minutes": 10
        })
        self.assertEqual(resp.status_code, 409)
        data = json.loads(resp.data)
        self.assertFalse(data["success"])
        self.assertIn("must be acknowledged", data["error"].lower())

    # 21. POST /api/incidents/<id>/assign on ASSIGNED incident returns 409 Conflict
    def test_21_api_assign_already_assigned_returns_409(self):
        from app.app import incident_manager
        inc = incident_manager.process_and_sync(
            detections=[{"class": "potential_survivor", "conf": 0.85, "bbox": [10, 10, 50, 50]}],
            telemetry={"gps": {"latitude": 13.2000, "longitude": 80.4000, "altitude": 120.0}, "motion": {"speed": 12.0, "heading": 90.0}, "imu": {}},
            risk={"risk_score": 85, "risk_level": "CRITICAL", "risk_reason": "Wildfire", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Immediate"}
        )
        inc_id = inc["incident_id"]
        incident_manager.acknowledge_incident(inc_id, "rescuer")

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        # First assignment succeeds
        resp1 = self.client.post(f'/api/incidents/{inc_id}/assign', json={
            "team_id": "TEAM-001",
            "estimated_arrival_minutes": 10
        })
        self.assertEqual(resp1.status_code, 200)

        # Second assignment receives 409 Conflict
        resp2 = self.client.post(f'/api/incidents/{inc_id}/assign', json={
            "team_id": "TEAM-002",
            "estimated_arrival_minutes": 15
        })
        self.assertEqual(resp2.status_code, 409)
        data = json.loads(resp2.data)
        self.assertFalse(data["success"])
        self.assertIn("already assigned", data["error"].lower())

    # 22. POST /api/incidents/<id>/assign strictly records server session username in assigned_by
    def test_22_api_assign_uses_server_session_username(self):
        from app.app import incident_manager
        inc = incident_manager.process_and_sync(
            detections=[{"class": "potential_survivor", "conf": 0.85, "bbox": [10, 10, 50, 50]}],
            telemetry={"gps": {"latitude": 13.2500, "longitude": 80.4500, "altitude": 120.0}, "motion": {"speed": 12.0, "heading": 90.0}, "imu": {}},
            risk={"risk_score": 85, "risk_level": "CRITICAL", "risk_reason": "Wildfire", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Immediate"}
        )
        inc_id = inc["incident_id"]
        incident_manager.acknowledge_incident(inc_id, "rescuer")

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'coordinator_jane'
            sess['role'] = 'rescue_coordinator'

        # Client attempts to spoof assigned_by in JSON body
        resp = self.client.post(f'/api/incidents/{inc_id}/assign', json={
            "team_id": "TEAM-002",
            "estimated_arrival_minutes": 15,
            "assigned_by": "spoofed_admin"
        })
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.data)
        # Server must ignore client body assigned_by and use session['username']
        self.assertEqual(data["incident"]["assigned_by"], "coordinator_jane")

    # 23. Complete lifecycle transition: NEW -> ACKNOWLEDGED -> ASSIGNED
    def test_23_complete_lifecycle_transitions(self):
        from app.app import incident_manager
        inc = incident_manager.process_and_sync(
            detections=[{"class": "potential_survivor", "conf": 0.88, "bbox": [10, 10, 50, 50]}],
            telemetry={"gps": {"latitude": 13.3000, "longitude": 80.5000, "altitude": 120.0}, "motion": {"speed": 12.0, "heading": 90.0}, "imu": {}},
            risk={"risk_score": 90, "risk_level": "CRITICAL", "risk_reason": "Life risk", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Urgent"}
        )
        inc_id = inc["incident_id"]

        # Step 1: Initial state is NEW
        self.assertEqual(inc["status"], "NEW")

        # Step 2: Transition to ACKNOWLEDGED
        ack_inc = incident_manager.acknowledge_incident(inc_id, "rescuer")
        self.assertEqual(ack_inc["status"], "ACKNOWLEDGED")
        self.assertEqual(ack_inc["acknowledged_by"], "rescuer")

        # Step 3: Transition to ASSIGNED
        assigned_inc = incident_manager.assign_team(
            incident_id=inc_id,
            team_id="TEAM-003",
            team_name="UAV Squad Beta",
            team_type="UAV_RESPONSE",
            username="rescuer",
            estimated_arrival_minutes=20
        )
        self.assertEqual(assigned_inc["status"], "ASSIGNED")
        self.assertEqual(assigned_inc["assigned_team_name"], "UAV Squad Beta")
        self.assertEqual(assigned_inc["estimated_arrival_minutes"], 20)

    # 24. Rescuer dashboard template contains Step 16 UI components
    def test_24_dashboard_template_contains_step16_ui(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.get('/rescuer')
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode('utf-8')

        # Check metric card
        self.assertIn('id="metric-assigned"', html)
        self.assertIn('Assigned', html)

        # Check filter option
        self.assertIn('<option value="ASSIGNED">Assigned</option>', html)

        # Check modal components
        self.assertIn('id="assign-modal-backdrop"', html)
        self.assertIn('id="assign-teams-list"', html)
        self.assertIn('id="assign-eta-select"', html)
        self.assertIn('id="btn-confirm-assignment"', html)
        self.assertIn('id="modal-assigned-team"', html)


if __name__ == '__main__':
    unittest.main()
