"""
ResQ-AI: Edge-AI Perception Module for Disaster-Response Drone
--------------------------------------------------------------
Flask Application running the Unified Detection Pipeline on CPU:
- Person Detection (Potential Survivor) via YOLOv8n
- Fire & Smoke Detection via custom YOLOv8m
- Centralized Confidence Filter (Threshold: 50%)

Hardware Target: CPU Only (Intel Core i5-1340P, No CUDA/GPU required)
"""

import os
import sys
import time
import datetime
import threading
import cv2
from flask import Flask, render_template, Response, jsonify, request, redirect, url_for, session

# Add app directory to sys.path if needed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from detector import UnifiedDetector
from confidence_filter import DEFAULT_CONFIDENCE_THRESHOLD
from telemetry import SimulatedTelemetry
from geotagging import GeoTagger
from risk_engine import RiskEngine
from priority_engine import PriorityEngine
from incident import IncidentManager, IncidentPacket
from database import DatabaseManager
from auth import (
    validate_role,
    create_demo_users,
    authenticate_user,
    login_required,
    role_required,
)
from rescue_teams import (
    get_all_teams,
    get_team_by_id,
    is_valid_team,
    is_valid_eta,
    ALLOWED_ETA_MINUTES,
)
from simulated_mission import get_mission_telemetry, SIMULATED_MISSION_SCENARIOS

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'resq_ai_dev_insecure_secret_key_change_in_production')

# Initialize unified detector once at startup (CPU inference)
detector = UnifiedDetector(
    conf_threshold=DEFAULT_CONFIDENCE_THRESHOLD,
    imgsz=416  # Optimized resolution for CPU throughput
)

# Initialize simulated drone telemetry sensor (STEP 7)
telemetry_sensor = SimulatedTelemetry(dynamic=True)

# Initialize GeoTagger with spatial clustering / deduplication (STEP 8)
geotagger = GeoTagger(cluster_distance_meters=35.0)

# Initialize Explainable Rule-Based Risk Engine (STEP 9)
risk_engine = RiskEngine()

# Initialize Explainable Rule-Based Priority Engine (STEP 10)
priority_engine = PriorityEngine()

# Initialize SQLite Database Persistence Repository (STEP 12)
db_manager = DatabaseManager()

# Populate default demo users in SQLite (STEP 13A)
create_demo_users(db_manager)

# Initialize Standardized Incident Packet Manager with SQLite Persistence (STEPS 11 & 12)
incident_manager = IncidentManager(cluster_distance_meters=35.0, db_manager=db_manager)

# Global operational state
state = {
    'detections': [],
    'incidents': [],
    'ranked_incidents': [],
    'incident_packets': db_manager.get_all_incidents(),
    'active_incident': None,
    'risk': risk_engine.assess([]),
    'priority': priority_engine.evaluate([], {}),
    'frame_count': 0,
    'survivor_count': 0,
    'fire_count': 0,
    'smoke_count': 0,
    'current_survivors': 0,
    'current_fire': 0,
    'current_smoke': 0,
    'confidence_threshold': DEFAULT_CONFIDENCE_THRESHOLD,
    'last_alert': None,
    'status': 'clear',
    'fps': 0.0,
    'active_source': 'camera',
    'telemetry': telemetry_sensor.get_telemetry(),
}
lock = threading.Lock()

# Camera management with graceful fallback
camera = None
camera_lock = threading.Lock()


def get_camera():
    global camera
    with camera_lock:
        if camera is None or not camera.isOpened():
            camera = cv2.VideoCapture(0)
            if camera.isOpened():
                camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        return camera


# Placeholder frame if camera is not available
def create_fallback_frame(msg="Connecting to Camera..."):
    import numpy as np
    img = np.zeros((720, 1280, 3), dtype=np.uint8)
    # Dark modern background with grid pattern
    img[:] = (24, 24, 28)
    for y in range(0, 720, 40):
        cv2.line(img, (0, y), (1280, y), (32, 32, 38), 1)
    for x in range(0, 1280, 40):
        cv2.line(img, (x, 0), (x, 720), (32, 32, 38), 1)

    cv2.putText(img, "RESQ-AI DISASTER PERCEPTION MODULE", (380, 320),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 204, 102), 2, cv2.LINE_AA)
    cv2.putText(img, msg, (450, 380),
                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (160, 160, 160), 1, cv2.LINE_AA)
    cv2.putText(img, "Use 'Test Image' below to verify perception pipeline without webcam", (320, 440),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (100, 100, 120), 1, cv2.LINE_AA)
    return img


def update_detection_state(dets, fps_val):
    now_str = datetime.datetime.now().strftime('%H:%M:%S')
    current_telem = telemetry_sensor.get_telemetry()
    geotagged_dets = geotagger.geotag_detections(dets, current_telem, update_incidents=True)
    risk_assessment = risk_engine.assess(geotagged_dets)
    priority_assessment = priority_engine.evaluate(geotagged_dets, risk_assessment)
    ranked_incidents = priority_engine.rank_incidents(geotagger.get_incidents())

    # Process and synchronize standardized incident packet (STEP 11)
    active_packet = incident_manager.process_and_sync(
        geotagged_dets, current_telem, risk_assessment, priority_assessment
    )
    all_packets = incident_manager.get_all_incidents()

    classes = [d['class'] for d in dets]
    n_survivors = classes.count('potential_survivor')
    n_fire = classes.count('fire')
    n_smoke = classes.count('smoke')

    with lock:
        state['detections'] = geotagged_dets
        state['incidents'] = geotagger.get_incidents()
        state['ranked_incidents'] = ranked_incidents
        state['incident_packets'] = all_packets
        state['active_incident'] = active_packet
        state['telemetry'] = current_telem
        state['risk'] = risk_assessment
        state['priority'] = priority_assessment
        state['frame_count'] += 1
        state['fps'] = round(fps_val, 1)
        state['current_survivors'] = n_survivors
        state['current_fire'] = n_fire
        state['current_smoke'] = n_smoke

        if n_survivors > 0:
            state['survivor_count'] += 1
        if n_fire > 0:
            state['fire_count'] += 1
        if n_smoke > 0:
            state['smoke_count'] += 1

        # Priority status resolution
        if n_survivors > 0 and (n_fire > 0 or n_smoke > 0):
            state['status'] = 'hazard_near_survivor'
            state['last_alert'] = now_str
        elif n_survivors > 0:
            state['status'] = 'survivor'
            state['last_alert'] = now_str
        elif n_fire > 0:
            state['status'] = 'fire'
            state['last_alert'] = now_str
        elif n_smoke > 0:
            state['status'] = 'smoke'
            state['last_alert'] = now_str
        else:
            state['status'] = 'clear'


def process_uploaded_image(img_bgr, filename=None):
    """
    Process an uploaded / simulated drone capture image through the complete ResQ-AI pipeline (STEP 17A):
    1. Unified YOLO perception (person + fire + smoke)
    2. Central confidence filtering (>= 0.50)
    3. Deterministic simulated prototype mission telemetry
    4. Geo-tagging
    5. Rule-based Risk Engine
    6. Priority Engine triage
    7. Incident creation / synchronization via IncidentManager
    8. SQLite persistence via DatabaseManager
    """
    t0 = time.time()
    annotated_frame, dets = detector.predict(img_bgr)
    infer_time = time.time() - t0

    # Obtain deterministic simulated mission telemetry for this scenario
    mission_telem = get_mission_telemetry(filename)

    if not dets:
        risk_assessment = risk_engine.assess([])
        priority_assessment = priority_engine.evaluate([], risk_assessment)
        return {
            "success": True,
            "incident_created": False,
            "message": "No qualifying person or hazard detected meeting the 50% confidence threshold",
            "detections": [],
            "incident": None,
            "risk": risk_assessment,
            "priority": priority_assessment,
            "telemetry": mission_telem,
            "inference_time_ms": round(infer_time * 1000, 1),
            "annotated_frame": annotated_frame,
        }

    # Geo-tag detections with simulated drone reference coordinates
    geotagged_dets = geotagger.geotag_detections(dets, mission_telem, update_incidents=True)

    # Assess risk and priority
    risk_assessment = risk_engine.assess(geotagged_dets)
    priority_assessment = priority_engine.evaluate(geotagged_dets, risk_assessment)

    # Register/sync standardized incident packet with source metadata
    src_file = os.path.basename(filename) if filename else "uploaded_image.jpg"
    with lock:
        active_packet = incident_manager.process_and_sync(
            detections=geotagged_dets,
            telemetry=mission_telem,
            risk=risk_assessment,
            priority=priority_assessment,
            input_source="uploaded_simulated_drone",
            source_filename=src_file,
        )

        # Update shared dashboard state
        state['detections'] = geotagged_dets
        state['incidents'] = geotagger.get_incidents()
        state['ranked_incidents'] = priority_engine.rank_incidents(geotagger.get_incidents())
        state['incident_packets'] = incident_manager.get_all_incidents()
        state['active_incident'] = active_packet
        state['telemetry'] = mission_telem
        state['risk'] = risk_assessment
        state['priority'] = priority_assessment

        classes = [d['class'] for d in dets]
        n_survivors = classes.count('potential_survivor')
        n_fire = classes.count('fire')
        n_smoke = classes.count('smoke')
        state['current_survivors'] = n_survivors
        state['current_fire'] = n_fire
        state['current_smoke'] = n_smoke
        if n_survivors > 0:
            state['survivor_count'] += 1
        if n_fire > 0:
            state['fire_count'] += 1
        if n_smoke > 0:
            state['smoke_count'] += 1

        now_str = datetime.datetime.now().strftime('%H:%M:%S')
        if n_survivors > 0 and (n_fire > 0 or n_smoke > 0):
            state['status'] = 'hazard_near_survivor'
            state['last_alert'] = now_str
        elif n_survivors > 0:
            state['status'] = 'survivor'
            state['last_alert'] = now_str
        elif n_fire > 0:
            state['status'] = 'fire'
            state['last_alert'] = now_str
        elif n_smoke > 0:
            state['status'] = 'smoke'
            state['last_alert'] = now_str

    return {
        "success": True,
        "incident_created": True,
        "message": "Simulated drone image processed and incident created",
        "incident": active_packet,
        "detections": geotagged_dets,
        "risk": risk_assessment,
        "priority": priority_assessment,
        "telemetry": mission_telem,
        "inference_time_ms": round(infer_time * 1000, 1),
        "annotated_frame": annotated_frame,
    }


def generate_frames():
    cam = get_camera()
    prev_time = time.time()

    while True:
        frame = None
        if cam is not None and cam.isOpened():
            success, read_frame = cam.read()
            if success:
                frame = read_frame

        if frame is None:
            # Camera unavailable or read failed; yield placeholder frame at ~2 fps without clearing state
            frame = create_fallback_frame("Live Camera Offline (Demo Mode Active)")
            annotated_frame = frame
            time.sleep(0.5)
        else:
            # Run unified inference on CPU
            annotated_frame, dets = detector.predict(frame)
            now = time.time()
            fps = 1.0 / max(now - prev_time, 1e-6)
            prev_time = now
            update_detection_state(dets, fps)

        _, buffer = cv2.imencode('.jpg', annotated_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
               + buffer.tobytes() + b'\r\n')


# ---------------- Authentication & Portal Routes (STEP 13A) ---------------- #

@app.route('/login', methods=['GET', 'POST'])
def login():
    """
    User login view supporting session-based authentication for Mission Operator & Rescue Coordinator.
    """
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        next_url = request.form.get('next', '')

        user = authenticate_user(username, password, db_manager)
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['display_name'] = user['display_name']

            if next_url and next_url.startswith('/'):
                return redirect(next_url)

            if user['role'] == 'mission_operator':
                return redirect(url_for('operator_portal'))
            elif user['role'] == 'rescue_coordinator':
                return redirect(url_for('rescuer_portal'))
            return redirect(url_for('monitoring_dashboard'))
        else:
            return render_template('login.html', error='Invalid username or password.', next_url=next_url), 401

    # GET request: If already logged in, redirect to respective role portal
    if session.get('user_id'):
        role = session.get('role')
        if role == 'mission_operator':
            return redirect(url_for('operator_portal'))
        elif role == 'rescue_coordinator':
            return redirect(url_for('rescuer_portal'))

    return render_template('login.html', next_url=request.args.get('next', ''))


@app.route('/logout')
def logout():
    """
    Clear session and redirect to login page.
    """
    session.clear()
    return redirect(url_for('login'))


@app.route('/operator')
@role_required('mission_operator')
def operator_portal():
    """
    Mission Operator role portal landing page.
    """
    return render_template('operator_landing.html')


@app.route('/rescuer')
@role_required('rescue_coordinator')
def rescuer_portal():
    """
    Rescue Coordinator Operational Incident Dashboard (STEP 14).
    """
    return render_template('rescuer_dashboard.html')


@app.route('/')
@app.route('/monitoring')
@role_required('mission_operator')
def monitoring_dashboard():
    """
    Live AI Perception Monitoring Dashboard for authenticated Mission Operators.
    """
    return render_template('index.html')


# ---------------- Video Stream & Data Endpoints ---------------- #

@app.route('/video_feed')
def video_feed():
    return Response(
        generate_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )


@app.route('/api/state')
def get_state():
    with lock:
        current_state = state.copy()
        current_state['telemetry'] = telemetry_sensor.get_telemetry()
        current_state['incidents'] = geotagger.get_incidents()
        current_state['ranked_incidents'] = state.get('ranked_incidents', [])
        current_state['incident_packets'] = incident_manager.get_all_incidents()
        current_state['active_incident'] = state.get('active_incident')
        current_state['risk'] = state.get('risk', risk_engine.assess([]))
        current_state['priority'] = state.get('priority', priority_engine.evaluate([], {}))
        return jsonify(current_state)


@app.route('/api/telemetry')
def get_telemetry_endpoint():
    """
    Dedicated endpoint returning the current drone GPS, IMU, and motion telemetry.
    """
    return jsonify(telemetry_sensor.get_telemetry())


@app.route('/api/detections')
def get_detections_endpoint():
    """
    Dedicated endpoint returning current active geo-tagged detections,
    cumulative deduplicated incidents, triage prioritization, and standardized packets (STEP 8-11).
    """
    with lock:
        return jsonify({
            'detections': state['detections'],
            'incidents': geotagger.get_incidents(),
            'ranked_incidents': state.get('ranked_incidents', []),
            'incident_packets': incident_manager.get_all_incidents(),
            'active_incident': state.get('active_incident'),
            'telemetry': telemetry_sensor.get_telemetry(),
            'risk': state.get('risk', risk_engine.assess([])),
            'priority': state.get('priority', priority_engine.evaluate([], {})),
        })


@app.route('/api/risk')
def get_risk_endpoint():
    """
    Dedicated endpoint returning the current explainable rule-based risk assessment (STEP 9).
    """
    with lock:
        return jsonify(state.get('risk', risk_engine.assess([])))


@app.route('/api/priority')
def get_priority_endpoint():
    """
    Dedicated endpoint returning the current explainable rule-based operational priority (STEP 10).
    """
    with lock:
        return jsonify(state.get('priority', priority_engine.evaluate([], {})))


@app.route('/api/health')
def health_endpoint():
    """
    Dedicated health check endpoint returning system status and SQLite database connectivity (STEP 12).
    """
    try:
        inc_count = len(db_manager.get_all_incidents())
        return jsonify({
            'status': 'ok',
            'database': 'connected',
            'storage': 'sqlite',
            'db_path': os.path.relpath(db_manager.db_path),
            'incident_count': inc_count
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'database': 'disconnected',
            'error': str(e)
        }), 500


@app.route('/api/incidents', methods=['GET', 'DELETE'])
def incidents_endpoint():
    """
    GET: Return all standardized disaster incident data packets (STEP 11).
    DELETE: Clear prototype in-memory incident registry.
    """
    if request.method == 'DELETE':
        with lock:
            incident_manager.clear_incidents()
            geotagger.clear_incidents()
            state['incidents'] = []
            state['ranked_incidents'] = []
            state['incident_packets'] = []
            state['active_incident'] = None
        return jsonify({"message": "Incident registry cleared", "status": "ok"})

    with lock:
        return jsonify({"incidents": incident_manager.get_all_incidents()})


@app.route('/api/incidents/<incident_id>')
def get_single_incident_endpoint(incident_id):
    """
    Return a single standardized incident data packet by ID (e.g. INC-001).
    """
    with lock:
        packet = incident_manager.get_incident(incident_id)
    if packet:
        return jsonify(packet)
    return jsonify({"error": f"Incident {incident_id} not found"}), 404


@app.route('/api/incidents/<incident_id>/acknowledge', methods=['POST'])
def acknowledge_incident_endpoint(incident_id):
    """
    Operational workflow: Acknowledge an incident (NEW -> ACKNOWLEDGED) (STEP 15).
    Authorized for rescue_coordinator only.
    """
    # 1. Authentication check
    if not session.get('user_id'):
        return jsonify({"success": False, "error": "Authentication required"}), 401

    # 2. Role authorization check
    user_role = session.get('role')
    if user_role != 'rescue_coordinator':
        return jsonify({"success": False, "error": "Unauthorized: Rescue Coordinator role required"}), 403

    username = session.get('username', 'rescuer')

    with lock:
        res = incident_manager.acknowledge_incident(incident_id, username)

    if res is None:
        return jsonify({"success": False, "error": f"Incident {incident_id} not found"}), 404
    elif res == "ALREADY_ACKNOWLEDGED":
        return jsonify({"success": False, "error": f"Incident {incident_id} is already acknowledged"}), 409

    return jsonify({
        "success": True,
        "message": f"Incident {incident_id} acknowledged",
        "incident": res
    }), 200


@app.route('/api/teams')
def get_teams_endpoint():
    """
    Return catalog of available rescue response teams and allowed ETA choices (STEP 16).
    """
    return jsonify({
        "teams": get_all_teams(),
        "allowed_etas": ALLOWED_ETA_MINUTES
    })


@app.route('/api/incidents/<incident_id>/assign', methods=['POST'])
def assign_team_endpoint(incident_id):
    """
    Operational workflow: Assign a rescue response team (ACKNOWLEDGED -> ASSIGNED) (STEP 16).
    Authorized for rescue_coordinator only.
    """
    # 1. Authentication check
    if not session.get('user_id'):
        return jsonify({"success": False, "error": "Authentication required"}), 401

    # 2. Role authorization check
    user_role = session.get('role')
    if user_role != 'rescue_coordinator':
        return jsonify({"success": False, "error": "Unauthorized: Rescue Coordinator role required"}), 403

    username = session.get('username', 'rescuer')

    # 3. Payload validation
    data = request.get_json(silent=True) or {}
    team_id = data.get('team_id')
    eta_minutes = data.get('estimated_arrival_minutes')

    if not team_id or not is_valid_team(team_id):
        return jsonify({"success": False, "error": "Invalid or missing team_id"}), 400

    if eta_minutes is None or not is_valid_eta(eta_minutes):
        return jsonify({"success": False, "error": f"Invalid estimated_arrival_minutes. Must be one of {ALLOWED_ETA_MINUTES}"}), 400

    team_info = get_team_by_id(team_id)
    team_name = team_info["name"]
    team_type = team_info["type"]

    with lock:
        res = incident_manager.assign_team(
            incident_id=incident_id,
            team_id=team_id,
            team_name=team_name,
            team_type=team_type,
            username=username,
            estimated_arrival_minutes=int(eta_minutes)
        )

    if res is None:
        return jsonify({"success": False, "error": f"Incident {incident_id} not found"}), 404
    elif res == "MUST_BE_ACKNOWLEDGED":
        return jsonify({"success": False, "error": "Incident must be acknowledged before team assignment."}), 409
    elif res == "ALREADY_ASSIGNED":
        return jsonify({"success": False, "error": f"Incident {incident_id} is already assigned to a team."}), 409
    elif res == "INVALID_STATUS":
        return jsonify({"success": False, "error": f"Incident {incident_id} cannot be assigned in current status."}), 409

    return jsonify({
        "success": True,
        "message": f"Incident {incident_id} assigned to {team_name}",
        "incident": res
    }), 200


@app.route('/api/incidents/<incident_id>/start-rescue', methods=['POST'])
def start_rescue_endpoint(incident_id):
    """
    Operational workflow: Start rescue operation (ASSIGNED -> RESCUE_IN_PROGRESS) (STEP 17).
    Authorized for rescue_coordinator only.
    """
    # 1. Authentication check
    if not session.get('user_id'):
        return jsonify({"success": False, "error": "Authentication required"}), 401

    # 2. Role authorization check
    user_role = session.get('role')
    if user_role != 'rescue_coordinator':
        return jsonify({"success": False, "error": "Unauthorized: Rescue Coordinator role required"}), 403

    username = session.get('username', 'rescuer')

    with lock:
        res = incident_manager.start_rescue(incident_id, username)

    if res is None:
        return jsonify({"success": False, "error": f"Incident {incident_id} not found"}), 404
    elif res == "MUST_BE_ASSIGNED":
        return jsonify({"success": False, "error": "Incident must have an assigned rescue team before rescue can start."}), 409
    elif res == "ALREADY_IN_PROGRESS":
        return jsonify({"success": False, "error": f"Rescue operation for {incident_id} is already in progress."}), 409
    elif res == "INVALID_STATUS":
        return jsonify({"success": False, "error": f"Cannot start rescue for incident in current status."}), 409

    return jsonify({
        "success": True,
        "message": f"Rescue started for {incident_id}",
        "incident": res
    }), 200


@app.route('/api/test_sample/<sample_name>')
def test_sample(sample_name):
    """
    Run detection on one of the pre-loaded test images:
    - fire: test/fire.png
    - person: test/person.jpg
    - both: test/person_and_fire.jpg
    """
    sample_files = {
        'fire': 'fire.png',
        'person': 'person.jpg',
        'both': 'person_and_fire.jpg',
        'person_fire': 'person_and_fire.jpg',
        'person-fire': 'person_and_fire.jpg'
    }

    filename = sample_files.get(sample_name)
    if not filename:
        return jsonify({'error': f'Sample {sample_name} not found'}), 404

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'test'))
    filepath = os.path.join(base_dir, filename)

    if not os.path.exists(filepath):
        return jsonify({'error': f'File {filepath} does not exist'}), 404

    img = cv2.imread(filepath)
    if img is None:
        return jsonify({'error': 'Failed to decode image'}), 500

    result = process_uploaded_image(img, filename=filename)

    # Encode annotated image as base64 for direct browser display
    import base64
    _, buf = cv2.imencode('.jpg', result["annotated_frame"], [cv2.IMWRITE_JPEG_QUALITY, 85])
    b64_img = base64.b64encode(buf).decode('utf-8')

    with lock:
        current_incidents = state['incidents']
        current_ranked = state['ranked_incidents']
        current_packets = state['incident_packets']

    return jsonify({
        'success': result['success'],
        'incident_created': result['incident_created'],
        'message': result['message'],
        'incident': result['incident'],
        'sample': sample_name,
        'detections': result['detections'],
        'incidents': current_incidents,
        'ranked_incidents': current_ranked,
        'incident_packets': current_packets,
        'active_incident': result['incident'],
        'risk': result['risk'],
        'priority': result['priority'],
        'telemetry': result['telemetry'],
        'inference_time_ms': result['inference_time_ms'],
        'image_b64': f'data:image/jpeg;base64,{b64_img}'
    })


@app.route('/api/upload_image', methods=['POST'])
def upload_image():
    """
    Operator can upload an arbitrary disaster image to test inference on CPU.
    Processes the image through Unified YOLO, attaches simulated drone telemetry,
    creates/synchronizes a persistent incident, and persists to SQLite.
    """
    if 'image' not in request.files:
        return jsonify({'error': 'No image file uploaded'}), 400

    file = request.files['image']
    filename = file.filename or 'uploaded_image.jpg'
    import numpy as np
    in_memory = file.read()
    np_arr = np.frombuffer(in_memory, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    if img is None:
        return jsonify({'error': 'Invalid image format'}), 400

    result = process_uploaded_image(img, filename=filename)

    import base64
    _, buf = cv2.imencode('.jpg', result["annotated_frame"], [cv2.IMWRITE_JPEG_QUALITY, 85])
    b64_img = base64.b64encode(buf).decode('utf-8')

    with lock:
        current_incidents = state['incidents']
        current_ranked = state['ranked_incidents']
        current_packets = state['incident_packets']

    return jsonify({
        'success': result['success'],
        'incident_created': result['incident_created'],
        'message': result['message'],
        'incident': result['incident'],
        'detections': result['detections'],
        'incidents': current_incidents,
        'ranked_incidents': current_ranked,
        'incident_packets': current_packets,
        'active_incident': result['incident'],
        'risk': result['risk'],
        'priority': result['priority'],
        'telemetry': result['telemetry'],
        'inference_time_ms': result['inference_time_ms'],
        'image_b64': f'data:image/jpeg;base64,{b64_img}'
    })



if __name__ == '__main__':
    # Run simple, reliable Flask development server
    port = int(os.environ.get('PORT', 5000))
    print(f"ResQ-AI Perception Module running on http://127.0.0.1:{port}")
    app.run(debug=False, threaded=True, host='0.0.0.0', port=port)
