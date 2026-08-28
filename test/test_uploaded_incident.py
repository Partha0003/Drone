"""
ResQ-AI: Acceptance Test Suite — Step 17A (Uploaded Image -> Incident -> Rescuer Dashboard)
==========================================================================================
Comprehensive automated tests verifying:
1. Uploaded fire image creates incident.
2. Uploaded person image creates incident.
3. Uploaded combined image creates incident.
4. Incident has correct source metadata (input_source, source_filename).
5. Incident has deterministic simulated GPS coordinates.
6. Incident has deterministic simulated telemetry (speed, heading, altitude, roll, pitch, yaw).
7. Risk engine assessment is generated and attached.
8. Priority triage assessment is generated and attached.
9. Sequential Incident ID is generated (e.g. INC-001).
10. Initial status is strictly NEW.
11. Incident is persisted in SQLite (data/resq_ai.db).
12. Incident appears through GET /api/incidents.
13. Incident survives simulated database / application restart.
14. Blank / No-detection image does not create an incident.
15. Confidence filtering remains strictly >= 0.50.
16. Original detection bounding boxes and confidence remain unaltered.
17. Potential Survivor semantics are strictly preserved (never 'Confirmed Survivor').
18. Existing lifecycle operations function on uploaded-image incidents.
19. Rescue Coordinator can perform Acknowledgement (NEW -> ACKNOWLEDGED).
20. Rescue Coordinator can perform Team Assignment (ACKNOWLEDGED -> ASSIGNED).
21. Rescue Coordinator can Start Rescue (ASSIGNED -> RESCUE_IN_PROGRESS).
22. Uploaded incident cannot bypass lifecycle states (e.g. NEW -> ASSIGNED returns 409).
23. Mission Operator receives HTTP 403 Forbidden on lifecycle action attempts.
24. End-to-End complete lifecycle execution (Upload -> SQLite -> Rescuer -> Ack -> Assign -> Start Rescue).
"""

import os
import io
import sys
import json
import shutil
import unittest
import numpy as np
import cv2

# Add project root to sys.path
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import app.app as flask_app_module
from app.app import app, process_uploaded_image
from app.database import DatabaseManager
from app.incident import IncidentManager, IncidentPacket
from app.simulated_mission import get_mission_telemetry, SIMULATED_MISSION_SCENARIOS


class TestStep17AUploadedIncident(unittest.TestCase):
    """
    Step 17A Test Suite for Uploaded Disaster Image -> Incident Generation & Rescuer Lifecycle.
    """

    @classmethod
    def setUpClass(cls):
        cls.test_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "test"))
        cls.fire_path = os.path.join(cls.test_dir, "fire.png")
        cls.person_path = os.path.join(cls.test_dir, "person.jpg")
        cls.both_path = os.path.join(cls.test_dir, "person_and_fire.jpg")

    def setUp(self):
        import tempfile
        self.temp_db_file = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.temp_db_path = self.temp_db_file.name
        self.temp_db_file.close()

        self.db = DatabaseManager(db_path=self.temp_db_path)
        self.manager = IncidentManager(cluster_distance_meters=35.0, db_manager=self.db)

        # Inject into Flask app for isolated API testing
        flask_app_module.db_manager = self.db
        flask_app_module.incident_manager = self.manager

        app.config['TESTING'] = True
        app.config['SECRET_KEY'] = 'test_secret_step17a'
        self.client = app.test_client()

    def tearDown(self):
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except Exception:
                pass

    # 1. Uploaded fire image can create incident
    def test_01_uploaded_fire_image_creates_incident(self):
        img = cv2.imread(self.fire_path)
        self.assertIsNotNone(img, "fire.png should exist")
        res = process_uploaded_image(img, filename="fire.png")
        self.assertTrue(res["success"])
        self.assertTrue(res["incident_created"])
        self.assertIsNotNone(res["incident"])
        self.assertIn("fire", res["incident"]["detection"]["classes"])

    # 2. Uploaded person image can create incident
    def test_02_uploaded_person_image_creates_incident(self):
        img = cv2.imread(self.person_path)
        self.assertIsNotNone(img, "person.jpg should exist")
        res = process_uploaded_image(img, filename="person.jpg")
        self.assertTrue(res["success"])
        self.assertTrue(res["incident_created"])
        self.assertIsNotNone(res["incident"])
        self.assertIn("potential_survivor", res["incident"]["detection"]["classes"])

    # 3. Uploaded combined image can create incident
    def test_03_uploaded_combined_image_creates_incident(self):
        img = cv2.imread(self.both_path)
        self.assertIsNotNone(img, "person_and_fire.jpg should exist")
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        self.assertTrue(res["success"])
        self.assertTrue(res["incident_created"])
        self.assertIsNotNone(res["incident"])
        classes = res["incident"]["detection"]["classes"]
        self.assertIn("potential_survivor", classes)
        self.assertIn("fire", classes)

    # 4. Incident has correct source metadata
    def test_04_incident_has_correct_source_metadata(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc = res["incident"]
        self.assertEqual(inc["input_source"], "uploaded_simulated_drone")
        self.assertEqual(inc["source_filename"], "person_and_fire.jpg")
        self.assertEqual(inc["location_source"], "simulated_gps")

    # 5. Incident has simulated GPS
    def test_05_incident_has_simulated_gps(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc = res["incident"]
        # person_and_fire.jpg scenario is 13.0835, 80.2718, 115.0m
        self.assertAlmostEqual(inc["location"]["latitude"], 13.0835, places=4)
        self.assertAlmostEqual(inc["location"]["longitude"], 80.2718, places=4)
        self.assertEqual(inc["location"]["altitude"], 115.0)

    # 6. Incident has simulated telemetry
    def test_06_incident_has_simulated_telemetry(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        telem = res["incident"]["telemetry"]
        self.assertEqual(telem["speed"], 12.2)
        self.assertEqual(telem["heading"], 95.0)
        self.assertEqual(telem["roll"], 2.3)
        self.assertEqual(telem["pitch"], -0.8)
        self.assertEqual(telem["yaw"], 95.0)

    # 7. Risk is generated
    def test_07_risk_is_generated(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        risk = res["incident"]["risk"]
        self.assertEqual(risk["risk_level"], "CRITICAL")
        self.assertGreaterEqual(risk["risk_score"], 80)
        self.assertTrue(len(risk["risk_reason"]) > 0)

    # 8. Priority is generated
    def test_08_priority_is_generated(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        prio = res["incident"]["priority"]
        self.assertEqual(prio["priority"], "P1")
        self.assertEqual(prio["priority_label"], "IMMEDIATE")
        self.assertGreaterEqual(prio["priority_score"], 90)

    # 9. Incident ID is generated
    def test_09_incident_id_is_generated(self):
        img = cv2.imread(self.person_path)
        res = process_uploaded_image(img, filename="person.jpg")
        self.assertTrue(res["incident"]["incident_id"].startswith("INC-"))

    # 10. Initial status is NEW
    def test_10_initial_status_is_new(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        self.assertEqual(res["incident"]["status"], "NEW")
        self.assertIsNone(res["incident"]["acknowledged_at"])
        self.assertIsNone(res["incident"]["assigned_team_id"])
        self.assertIsNone(res["incident"]["rescue_started_at"])

    # 11. Incident is stored in SQLite
    def test_11_incident_is_stored_in_sqlite(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc_id = res["incident"]["incident_id"]

        db_inc = self.db.get_incident(inc_id)
        self.assertIsNotNone(db_inc)
        self.assertEqual(db_inc["incident_id"], inc_id)
        self.assertEqual(db_inc["input_source"], "uploaded_simulated_drone")
        self.assertEqual(db_inc["source_filename"], "person_and_fire.jpg")
        self.assertEqual(db_inc["status"], "NEW")

    # 12. Incident appears through GET /api/incidents
    def test_12_incident_appears_through_api_incidents(self):
        img = cv2.imread(self.both_path)
        process_uploaded_image(img, filename="person_and_fire.jpg")

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.get('/api/incidents')
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn('incidents', data)
        self.assertGreaterEqual(len(data['incidents']), 1)
        inc = data['incidents'][0]
        self.assertEqual(inc['input_source'], 'uploaded_simulated_drone')
        self.assertEqual(inc['source_filename'], 'person_and_fire.jpg')

    # 13. Incident survives application restart
    def test_13_incident_survives_application_restart(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc_id = res["incident"]["incident_id"]

        # Simulate fresh app/database restart
        fresh_db = DatabaseManager(db_path=self.temp_db_path)
        fresh_manager = IncidentManager(cluster_distance_meters=35.0, db_manager=fresh_db)
        recovered = fresh_manager.get_incident(inc_id)

        self.assertIsNotNone(recovered)
        self.assertEqual(recovered["incident_id"], inc_id)
        self.assertEqual(recovered["status"], "NEW")
        self.assertEqual(recovered["input_source"], "uploaded_simulated_drone")
        self.assertEqual(recovered["source_filename"], "person_and_fire.jpg")
        self.assertEqual(recovered["risk"]["risk_level"], "CRITICAL")
        self.assertEqual(recovered["priority"]["priority"], "P1")

    # 14. No-detection image does not create incident
    def test_14_no_detection_image_does_not_create_incident(self):
        blank_img = np.zeros((416, 416, 3), dtype=np.uint8)
        res = process_uploaded_image(blank_img, filename="blank.jpg")
        self.assertTrue(res["success"])
        self.assertFalse(res["incident_created"])
        self.assertIsNone(res["incident"])
        self.assertEqual(len(res["detections"]), 0)
        self.assertIn("No qualifying person or hazard detected", res["message"])
        self.assertEqual(len(self.manager.get_all_incidents()), 0)

    # 15. Confidence filtering remains >= 0.50
    def test_15_confidence_filtering_remains_ge_050(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        for d in res["detections"]:
            self.assertGreaterEqual(d["conf"], 0.50)

    # 16. Original detections remain unchanged
    def test_16_original_detections_remain_unchanged(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        raw_dets = res["incident"]["detection"]["detections"]
        self.assertGreater(len(raw_dets), 0)
        for d in raw_dets:
            self.assertIn("bbox", d)
            self.assertEqual(len(d["bbox"]), 4)
            self.assertIn("conf", d)

    # 17. Potential Survivor semantic remains unchanged
    def test_17_potential_survivor_semantic_preserved(self):
        img = cv2.imread(self.person_path)
        res = process_uploaded_image(img, filename="person.jpg")
        classes = res["incident"]["detection"]["classes"]
        self.assertIn("potential_survivor", classes)
        self.assertNotIn("confirmed_survivor", classes)

    # 18. Existing lifecycle actions still work
    def test_18_existing_lifecycle_actions_work_on_uploaded_incident(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc_id = res["incident"]["incident_id"]

        ack = self.manager.acknowledge_incident(inc_id, username="rescuer")
        self.assertEqual(ack["status"], "ACKNOWLEDGED")

    # 19. Acknowledgement can be performed (API)
    def test_19_acknowledgement_can_be_performed_via_api(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc_id = res["incident"]["incident_id"]

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        resp = self.client.post(f'/api/incidents/{inc_id}/acknowledge')
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['incident']['status'], 'ACKNOWLEDGED')
        self.assertEqual(data['incident']['acknowledged_by'], 'rescuer')

    # 20. Team assignment can be performed (API)
    def test_20_team_assignment_can_be_performed_via_api(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc_id = res["incident"]["incident_id"]

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        # Ack first
        self.client.post(f'/api/incidents/{inc_id}/acknowledge')

        # Assign team
        resp = self.client.post(
            f'/api/incidents/{inc_id}/assign',
            data=json.dumps({"team_id": "TEAM-001", "estimated_arrival_minutes": 10}),
            content_type='application/json'
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['incident']['status'], 'ASSIGNED')
        self.assertEqual(data['incident']['assigned_team_name'], 'Ground Team Alpha')
        self.assertEqual(data['incident']['estimated_arrival_minutes'], 10)

    # 21. Rescue In Progress can be performed (API)
    def test_21_rescue_in_progress_can_be_performed_via_api(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc_id = res["incident"]["incident_id"]

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        # Ack & Assign first
        self.client.post(f'/api/incidents/{inc_id}/acknowledge')
        self.client.post(
            f'/api/incidents/{inc_id}/assign',
            data=json.dumps({"team_id": "TEAM-001", "estimated_arrival_minutes": 10}),
            content_type='application/json'
        )

        # Start rescue
        resp = self.client.post(f'/api/incidents/{inc_id}/start-rescue')
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['incident']['status'], 'RESCUE_IN_PROGRESS')
        self.assertEqual(data['incident']['rescue_started_by'], 'rescuer')
        self.assertIsNotNone(data['incident']['rescue_started_at'])

    # 22. Uploaded incident does not bypass lifecycle states
    def test_22_uploaded_incident_does_not_bypass_lifecycle_states(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc_id = res["incident"]["incident_id"]

        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        # Attempt to assign before acknowledging (MUST return 409)
        assign_resp = self.client.post(
            f'/api/incidents/{inc_id}/assign',
            data=json.dumps({"team_id": "TEAM-001", "estimated_arrival_minutes": 10}),
            content_type='application/json'
        )
        self.assertEqual(assign_resp.status_code, 409)

        # Attempt to start rescue before assigning (MUST return 409)
        start_resp = self.client.post(f'/api/incidents/{inc_id}/start-rescue')
        self.assertEqual(start_resp.status_code, 409)

    # 23. Mission Operator cannot acknowledge/assign/start rescue
    def test_23_operator_forbidden_from_lifecycle_actions(self):
        img = cv2.imread(self.both_path)
        res = process_uploaded_image(img, filename="person_and_fire.jpg")
        inc_id = res["incident"]["incident_id"]

        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'operator'
            sess['role'] = 'mission_operator'

        ack_resp = self.client.post(f'/api/incidents/{inc_id}/acknowledge')
        self.assertEqual(ack_resp.status_code, 403)

        assign_resp = self.client.post(
            f'/api/incidents/{inc_id}/assign',
            data=json.dumps({"team_id": "TEAM-001", "estimated_arrival_minutes": 10}),
            content_type='application/json'
        )
        self.assertEqual(assign_resp.status_code, 403)

        start_resp = self.client.post(f'/api/incidents/{inc_id}/start-rescue')
        self.assertEqual(start_resp.status_code, 403)

    # 24. Full End-to-End complete lifecycle execution
    def test_24_full_end_to_end_lifecycle_pipeline(self):
        """
        Complete pipeline test:
        UPLOAD -> INCIDENT CREATED -> PERSISTED -> RESCUER DASHBOARD -> ACK -> ASSIGN -> RESCUE IN PROGRESS
        """
        # Step A: Upload image via multipart/form-data as operator
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'operator'
            sess['role'] = 'mission_operator'

        with open(self.both_path, 'rb') as f:
            upload_resp = self.client.post(
                '/api/upload_image',
                data={'image': (io.BytesIO(f.read()), 'person_and_fire.jpg')},
                content_type='multipart/form-data'
            )

        self.assertEqual(upload_resp.status_code, 200)
        up_data = upload_resp.get_json()
        self.assertTrue(up_data['success'])
        self.assertTrue(up_data['incident_created'])
        inc_id = up_data['incident']['incident_id']
        self.assertEqual(up_data['incident']['status'], 'NEW')
        self.assertEqual(up_data['incident']['priority']['priority'], 'P1')
        self.assertEqual(up_data['incident']['risk']['risk_level'], 'CRITICAL')

        # Step B: Rescuer logs in and views the incident
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
            sess['username'] = 'rescuer'
            sess['role'] = 'rescue_coordinator'

        list_resp = self.client.get('/api/incidents')
        self.assertEqual(list_resp.status_code, 200)
        incidents = list_resp.get_json()['incidents']
        matched = [i for i in incidents if i['incident_id'] == inc_id]
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]['status'], 'NEW')

        # Step C: Rescuer Acknowledges incident
        ack_resp = self.client.post(f'/api/incidents/{inc_id}/acknowledge')
        self.assertEqual(ack_resp.status_code, 200)
        self.assertEqual(ack_resp.get_json()['incident']['status'], 'ACKNOWLEDGED')

        # Step D: Rescuer Assigns Team
        assign_resp = self.client.post(
            f'/api/incidents/{inc_id}/assign',
            data=json.dumps({"team_id": "TEAM-004", "estimated_arrival_minutes": 15}),
            content_type='application/json'
        )
        self.assertEqual(assign_resp.status_code, 200)
        self.assertEqual(assign_resp.get_json()['incident']['status'], 'ASSIGNED')
        self.assertEqual(assign_resp.get_json()['incident']['assigned_team_name'], 'Medical Response Team')

        # Step E: Rescuer Starts Rescue Operation
        start_resp = self.client.post(f'/api/incidents/{inc_id}/start-rescue')
        self.assertEqual(start_resp.status_code, 200)
        final_inc = start_resp.get_json()['incident']
        self.assertEqual(final_inc['status'], 'RESCUE_IN_PROGRESS')
        self.assertEqual(final_inc['rescue_started_by'], 'rescuer')
        self.assertIsNotNone(final_inc['rescue_started_at'])

        # Step F: Verify final state in SQLite database
        persisted_final = self.db.get_incident(inc_id)
        self.assertIsNotNone(persisted_final)
        self.assertEqual(persisted_final['status'], 'RESCUE_IN_PROGRESS')
        self.assertEqual(persisted_final['assigned_team_name'], 'Medical Response Team')
        self.assertEqual(persisted_final['rescue_started_by'], 'rescuer')
        self.assertEqual(persisted_final['input_source'], 'uploaded_simulated_drone')
        self.assertEqual(persisted_final['source_filename'], 'person_and_fire.jpg')


if __name__ == '__main__':
    unittest.main()
