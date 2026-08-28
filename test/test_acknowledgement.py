"""
Unit and Integration Test Suite for STEP 15: Incident Acknowledgement
=====================================================================
Validates:
1. Database Schema & Migration: acknowledged_at and acknowledged_by columns exist and are nullable.
2. Direct Database Operations: acknowledge_incident(incident_id, username) updates status to ACKNOWLEDGED.
3. Idempotency & Conflict: Repeated acknowledgment on already-acknowledged incident returns conflict signal.
4. Cross-Instance Persistence: Acknowledgment metadata is preserved across simulated system restarts.
5. REST API Security & Role Protection:
   - Unauthenticated requests receive HTTP 401.
   - Mission Operator (operator / operator123) receives HTTP 403 Forbidden.
   - Rescue Coordinator (rescuer / rescuer123) receives HTTP 200 OK.
6. API Error Handling: Unknown incident returns HTTP 404; duplicate acknowledgment returns HTTP 409.
7. Audit Integrity: Priority, risk, coordinates, telemetry, and raw detections are untouched.
8. Perception Stability: Spatial re-observation of an acknowledged incident does not reset status to NEW.
9. Rescuer Dashboard UI Components: Verifies existence of Acknowledged metric card, filters, and lifecycle indicators.
"""

import os
import sys
import tempfile
import unittest
import json

# Ensure project root is in sys.path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.database import DatabaseManager
from app.incident import IncidentPacket, IncidentManager
from app.app import app, incident_manager, db_manager


class TestStep15IncidentAcknowledgement(unittest.TestCase):

    def setUp(self):
        # Create a temporary isolated database for unit testing
        self.temp_dir = tempfile.TemporaryDirectory()
        self.test_db_path = os.path.join(self.temp_dir.name, "test_ack.db")
        self.db = DatabaseManager(self.test_db_path)
        self.manager = IncidentManager(db=self.db)
        
        # Configure Flask test client
        app.config['TESTING'] = True
        app.config['SECRET_KEY'] = 'test_secret_key_step15'
        self.client = app.test_client()

    def tearDown(self):
        try:
            self.temp_dir.cleanup()
        except Exception:
            pass

    def _create_sample_incident(self, inc_id="INC-001", priority="P1", risk_level="CRITICAL", status="NEW"):
        packet = IncidentPacket.build(
            incident_id=inc_id,
            detections=[
                {"class": "potential_survivor", "conf": 0.92, "bbox": [100, 120, 200, 300]},
                {"class": "fire", "conf": 0.85, "bbox": [300, 200, 400, 350]},
            ],
            location={"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.5},
            telemetry={"speed": 14.2, "heading": 88.0, "roll": 1.5, "pitch": -0.5, "yaw": 88.0},
            risk={"risk_score": 95, "risk_level": risk_level, "risk_reason": "Survivor near active wildfire.", "factors": ["potential_survivor", "fire"]},
            priority={"priority": priority, "priority_label": "IMMEDIATE", "priority_score": 99, "priority_reason": "Urgent life safety threat."},
            status=status
        )
        return self.db.insert_incident(packet)

    # -------------------------------------------------------------
    # 1. Database Schema & Migration Tests
    # -------------------------------------------------------------

    def test_01_schema_has_acknowledgment_columns(self):
        """Verify acknowledged_at and acknowledged_by columns are created in SQLite."""
        with self.db._get_connection() as conn:
            cur = conn.execute("PRAGMA table_info(incidents);")
            col_names = [row["name"] for row in cur.fetchall()]

        self.assertIn("acknowledged_at", col_names)
        self.assertIn("acknowledged_by", col_names)

    def test_02_new_incident_acknowledgment_fields_are_null(self):
        """Verify that newly created incidents have NULL acknowledged_at and acknowledged_by."""
        self._create_sample_incident("INC-001")
        inc = self.db.get_incident("INC-001")
        self.assertIsNotNone(inc)
        self.assertEqual(inc["status"], "NEW")
        self.assertIsNone(inc.get("acknowledged_at"))
        self.assertIsNone(inc.get("acknowledged_by"))

    # -------------------------------------------------------------
    # 2. Database Method & State Transition Tests
    # -------------------------------------------------------------

    def test_03_acknowledge_incident_state_transition(self):
        """Verify acknowledge_incident changes status from NEW to ACKNOWLEDGED with audit info."""
        self._create_sample_incident("INC-001")
        updated = self.db.acknowledge_incident("INC-001", username="rescuer")
        
        self.assertIsInstance(updated, dict)
        self.assertEqual(updated["status"], "ACKNOWLEDGED")
        self.assertEqual(updated["acknowledged_by"], "rescuer")
        self.assertIsNotNone(updated["acknowledged_at"])

        # Fetch fresh from DB to verify on-disk write
        fresh = self.db.get_incident("INC-001")
        self.assertEqual(fresh["status"], "ACKNOWLEDGED")
        self.assertEqual(fresh["acknowledged_by"], "rescuer")
        self.assertEqual(fresh["acknowledged_at"], updated["acknowledged_at"])

    def test_04_repeat_acknowledgment_returns_already_acknowledged(self):
        """Verify that acknowledging an already acknowledged incident returns ALREADY_ACKNOWLEDGED."""
        self._create_sample_incident("INC-001")
        res1 = self.db.acknowledge_incident("INC-001", username="rescuer")
        self.assertIsInstance(res1, dict)

        # Attempt second acknowledgment
        res2 = self.db.acknowledge_incident("INC-001", username="rescuer")
        self.assertEqual(res2, "ALREADY_ACKNOWLEDGED")

    def test_05_acknowledge_nonexistent_incident_returns_none(self):
        """Verify acknowledging an unknown incident returns None."""
        res = self.db.acknowledge_incident("INC-999", username="rescuer")
        self.assertIsNone(res)

    def test_06_cross_instance_restart_preserves_acknowledgment(self):
        """Verify that opening a new DatabaseManager instance retains acknowledgment metadata."""
        self._create_sample_incident("INC-002")
        self.db.acknowledge_incident("INC-002", username="coordinator_lead")

        # Simulate system shutdown and restart
        restarted_db = DatabaseManager(self.test_db_path)
        inc = restarted_db.get_incident("INC-002")
        self.assertIsNotNone(inc)
        self.assertEqual(inc["status"], "ACKNOWLEDGED")
        self.assertEqual(inc["acknowledged_by"], "coordinator_lead")
        self.assertIsNotNone(inc["acknowledged_at"])

    def test_07_audit_data_integrity_preserved(self):
        """Verify that acknowledgment does not alter risk, priority, GPS, or detections."""
        self._create_sample_incident("INC-003")
        before = self.db.get_incident("INC-003")
        
        self.db.acknowledge_incident("INC-003", username="rescuer")
        after = self.db.get_incident("INC-003")

        self.assertEqual(after["risk"]["risk_score"], before["risk"]["risk_score"])
        self.assertEqual(after["risk"]["risk_level"], before["risk"]["risk_level"])
        self.assertEqual(after["priority"]["priority"], before["priority"]["priority"])
        self.assertEqual(after["priority"]["priority_score"], before["priority"]["priority_score"])
        self.assertEqual(after["location"]["latitude"], before["location"]["latitude"])
        self.assertEqual(after["location"]["longitude"], before["location"]["longitude"])
        self.assertEqual(after["detection"]["classes"], before["detection"]["classes"])
        self.assertEqual(after["first_seen"], before["first_seen"])

    # -------------------------------------------------------------
    # 3. IncidentManager & Perception Stability Tests
    # -------------------------------------------------------------

    def test_08_incident_manager_acknowledge_updates_cache_and_db(self):
        """Verify IncidentManager.acknowledge_incident updates memory cache and DB."""
        packet = self._create_sample_incident("INC-004")
        self.manager._incidents = [packet]

        res = self.manager.acknowledge_incident("INC-004", username="rescuer")
        self.assertIsInstance(res, dict)
        self.assertEqual(res["status"], "ACKNOWLEDGED")
        self.assertEqual(res["acknowledged_by"], "rescuer")

        # Verify in memory
        cached = self.manager.get_incident("INC-004")
        self.assertEqual(cached["status"], "ACKNOWLEDGED")
        self.assertEqual(cached["acknowledged_by"], "rescuer")

    def test_09_spatial_clustering_preserves_acknowledged_status(self):
        """Verify that subsequent frame detections do NOT overwrite ACKNOWLEDGED status to NEW."""
        self._create_sample_incident("INC-005")
        self.manager.acknowledge_incident("INC-005", username="rescuer")

        # Simulate subsequent perception frame detecting survivor at virtually same GPS coordinate
        matched = self.manager.process_and_sync(
            detections=[{"class": "potential_survivor", "conf": 0.94, "bbox": [105, 122, 202, 305]}],
            telemetry={"gps": {"latitude": 13.0827, "longitude": 80.2707, "altitude": 121.0}, "source": "simulated"},
            risk={"risk_score": 95, "risk_level": "CRITICAL", "risk_reason": "Survivor near fire."},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 99, "priority_reason": "Urgent."}
        )

        self.assertIsNotNone(matched)
        self.assertEqual(matched["incident_id"], "INC-005")
        self.assertEqual(matched["status"], "ACKNOWLEDGED")
        self.assertEqual(matched["acknowledged_by"], "rescuer")
        self.assertGreaterEqual(matched["observation_count"], 2)

    # -------------------------------------------------------------
    # 4. REST API Endpoint Tests: POST /api/incidents/<id>/acknowledge
    # -------------------------------------------------------------

    def test_10_api_unauthenticated_request_returns_401(self):
        """Verify unauthenticated POST /api/incidents/<id>/acknowledge returns 401."""
        response = self.client.post('/api/incidents/INC-001/acknowledge')
        self.assertEqual(response.status_code, 401)
        data = json.loads(response.data.decode('utf-8'))
        self.assertFalse(data.get("success", True))

    def test_11_api_operator_forbidden_returns_403(self):
        """Verify Mission Operator (role: mission_operator) is forbidden (403) from acknowledging."""
        # Authenticate as operator
        login_res = self.client.post('/login', data={'username': 'operator', 'password': 'operator123'}, follow_redirects=False)
        self.assertEqual(login_res.status_code, 302)

        # Attempt acknowledgment
        ack_res = self.client.post('/api/incidents/INC-001/acknowledge')
        self.assertEqual(ack_res.status_code, 403)
        data = json.loads(ack_res.data.decode('utf-8'))
        self.assertFalse(data.get("success", True))
        self.assertIn("Rescue Coordinator role required", data.get("error", ""))

    def test_12_api_rescuer_can_acknowledge_returns_200(self):
        """Verify Rescue Coordinator (role: rescue_coordinator) successfully acknowledges incident."""
        # Insert test incident into active incident_manager
        incident_manager.clear_incidents()
        sample = IncidentPacket.build(
            incident_id="INC-001",
            detections=[{"class": "potential_survivor", "conf": 0.91, "bbox": [10, 10, 100, 100]}],
            location={"latitude": 13.0827, "longitude": 80.2707, "altitude": 120.0},
            telemetry={"speed": 12.0, "heading": 87.0, "roll": 0.0, "pitch": 0.0, "yaw": 87.0},
            risk={"risk_score": 90, "risk_level": "CRITICAL", "risk_reason": "Survivor detected.", "factors": ["potential_survivor"]},
            priority={"priority": "P1", "priority_label": "IMMEDIATE", "priority_score": 95, "priority_reason": "Immediate response."},
            status="NEW"
        )
        incident_manager.create_incident(
            detections=sample["detection"]["detections"],
            location=sample["location"],
            telemetry=sample["telemetry"],
            risk=sample["risk"],
            priority=sample["priority"],
            status="NEW"
        )

        # Authenticate as rescuer
        login_res = self.client.post('/login', data={'username': 'rescuer', 'password': 'rescuer123'}, follow_redirects=False)
        self.assertEqual(login_res.status_code, 302)

        # Acknowledge INC-001
        ack_res = self.client.post('/api/incidents/INC-001/acknowledge')
        self.assertEqual(ack_res.status_code, 200)
        data = json.loads(ack_res.data.decode('utf-8'))
        self.assertTrue(data.get("success"))
        self.assertEqual(data["incident"]["status"], "ACKNOWLEDGED")
        self.assertEqual(data["incident"]["acknowledged_by"], "rescuer")
        self.assertIsNotNone(data["incident"]["acknowledged_at"])

    def test_13_api_duplicate_acknowledgment_returns_409_conflict(self):
        """Verify acknowledging an already-acknowledged incident returns HTTP 409 Conflict."""
        # Ensure rescuer logged in
        self.client.post('/login', data={'username': 'rescuer', 'password': 'rescuer123'}, follow_redirects=False)

        # First acknowledgment -> 200
        # (Incident was acknowledged in test_12, or acknowledge again)
        ack_res2 = self.client.post('/api/incidents/INC-001/acknowledge')
        self.assertEqual(ack_res2.status_code, 409)
        data = json.loads(ack_res2.data.decode('utf-8'))
        self.assertFalse(data.get("success", True))
        self.assertIn("already acknowledged", data.get("error", ""))

    def test_14_api_unknown_incident_returns_404(self):
        """Verify acknowledging a non-existent incident returns HTTP 404 Not Found."""
        self.client.post('/login', data={'username': 'rescuer', 'password': 'rescuer123'}, follow_redirects=False)
        res = self.client.post('/api/incidents/INC-999/acknowledge')
        self.assertEqual(res.status_code, 404)
        data = json.loads(res.data.decode('utf-8'))
        self.assertFalse(data.get("success", True))

    # -------------------------------------------------------------
    # 5. UI Elements & Semantic Safety Verification
    # -------------------------------------------------------------

    def test_15_rescuer_dashboard_contains_step15_ui(self):
        """Verify Rescue Coordinator dashboard HTML contains Step 15 metrics, filters, and modal fields."""
        self.client.post('/login', data={'username': 'rescuer', 'password': 'rescuer123'}, follow_redirects=False)
        res = self.client.get('/rescuer')
        self.assertEqual(res.status_code, 200)
        html = res.data.decode('utf-8')

        # Check metric cards
        self.assertIn('id="metric-total"', html)
        self.assertIn('id="metric-critical"', html)
        self.assertIn('id="metric-p1"', html)
        self.assertIn('id="metric-new"', html)
        self.assertIn('id="metric-ack"', html)

        # Check status filter options
        self.assertIn('value="ACKNOWLEDGED"', html)

        # Check modal acknowledgment audit elements
        self.assertIn('id="modal-ack-by"', html)
        self.assertIn('id="modal-ack-at"', html)

        # Check Semantic Safety
        self.assertIn('Potential Survivor', html)
        self.assertNotIn('Confirmed Survivor', html)


def run_tests():
    suite = unittest.TestLoader().loadTestsFromTestCase(TestStep15IncidentAcknowledgement)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
