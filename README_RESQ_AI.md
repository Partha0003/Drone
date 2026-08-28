# ResQ-AI — Edge-AI Disaster Perception Module

> **Prototype Perception Subsystem for Autonomous Disaster-Response Drone**  
> Pair Programming & Edge-AI Prototype for Intel Core i5 CPU Execution

---

## 1. What the System Does
The **ResQ-AI Disaster Perception Module** is the real-time computer vision brain for an autonomous disaster-response drone. Operating entirely on an onboard CPU without requiring cloud connectivity or GPU acceleration, it continuously analyzes visual video feeds to identify:
- **Potential Survivors** (human figures on trails, debris, or disaster zones)
- **Active Wildfire Combustion** (open flames)
- **Atmospheric Smoke Plumes** (early fire indicators and flight hazards)

The module unifies these detections into a single pipeline, filters out low-confidence noise, and visualizes them on an intuitive dashboard for rescue teams and drone operators.

---

## 2. Architecture Diagram

```text
                  Input Video / Image
                         │
                         ▼
                   OpenCV Capture
                         │
              ┌──────────┴──────────┐
              ▼                     ▼
        Person YOLO            Fire/Smoke YOLO
        yolov8n.pt               best.pt
        (COCO Class 0)         (Classes 0 & 1)
              │                     │
              ▼                     ▼
      Potential Survivor        Fire / Smoke
              │                     │
              └──────────┬──────────┘
                         ▼
                 Confidence Filter
                 (Threshold ≥ 50%)
                         │
                         ▼
                  Unified Results
             [class, conf, bounding box]
                         │
                         ▼
             ResQ-AI Flask Dashboard
              (Real-Time Web Stream)
```

---

## 3. How Person Detection Works
- **Model:** Lightweight `yolov8n.pt` (YOLOv8 Nano, ~3.2M parameters).
- **Class Filtering:** Ultralytics YOLO is instructed to strictly detect COCO class `0` (`person`). All other 79 COCO classes (vehicles, animals, furniture) are discarded at inference time.
- **Safety Semantics:** A detection is designated as **"Potential Survivor"**.  
  *Crucial safety distinction:* Computer vision only confirms the presence of a human shape or body; it does **not** assert vital, medical, or conscious status.

---

## 4. How Fire and Smoke Detection Works
- **Model:** Custom-trained `weights/best.pt` (YOLOv8m architecture, ~25.9M parameters).
- **Classes:** 
  - Class `0`: Smoke
  - Class `1`: Fire
- Specially trained on wildfire and forest smoke datasets to detect flame boundaries and diffuse smoke plumes even in challenging outdoor terrain.

---

## 5. Why Two YOLO Models Are Used
1. **Separation of Concerns & Modularity:** Fire detection requires custom domain-specific datasets (wildfire flames and smoke), whereas person detection is already pre-trained to high precision on hundreds of thousands of diverse human poses in the COCO dataset.
2. **Speed & Efficiency:** By using a nano model (`yolov8n`) for human detection and running both models concurrently on single frames with optimized resolution (`416x416`), we avoid having to re-train a single massive monolithic model from scratch.
3. **Independent Upgradability:** Future iterations can upgrade or fine-tune the human detector (e.g. for thermal imagery or low-light) without retraining the fire model.

---

## 6. What Confidence Means
- The YOLO model outputs a confidence score between `0.0` (0%) and `1.0` (100%) for every detected bounding box.
- This number represents the model's certainty that a specific bounding box contains the declared object class.
- Higher values (e.g., 90%) indicate strong visual features matching the training data, while low values (e.g., 25%) often represent background noise, tree shadows, or ambiguous visual textures.

---

## 7. How the Confidence Filter Works
- Centralized in `app/confidence_filter.py` with `DEFAULT_CONFIDENCE_THRESHOLD = 0.50` (50%).
- **Rule:** Any detection with confidence `< 0.50` is **rejected** and never displayed or counted.
- **Example:**
  - Person (0.92) $\rightarrow$ **KEEP**
  - Person (0.81) $\rightarrow$ **KEEP**
  - Fire (0.87) $\rightarrow$ **KEEP**
  - Smoke (0.76) $\rightarrow$ **KEEP**
  - Person (0.34) $\rightarrow$ **REJECT**
  - Fire (0.42) $\rightarrow$ **REJECT**

---

## 8. Why CPU Mode Is Used & Benchmarking Results
Drones and field laptops often lack dedicated, power-hungry NVIDIA GPUs. Running reliably on CPU ensures:
- Lower power draw for longer drone battery life
- Zero proprietary CUDA driver dependencies
- Direct compatibility with standard onboard computers (such as x86 micro-PCs)

### Measured Benchmark on Intel Core i5-1340P (12 Threads):
| Pipeline Component | 640px Resolution | 416px Resolution | Measured Speedup |
| :--- | :--- | :--- | :--- |
| **FireDetector (YOLOv8m)** | 609.7 ms | 240.8 ms | **2.53x faster** |
| **PersonDetector (YOLOv8n)** | 107.6 ms | 62.6 ms | **1.72x faster** |
| **Unified Pipeline (Both Models)** | 623.7 ms (~1.6 FPS) | 302.3 ms (~3.3 FPS) | **2.06x faster** |

*Benchmarked directly on the host machine. Setting `imgsz=416` cut pipeline latency in half while preserving detection precision.*

---

## 8. GPS + IMU Telemetry — Prototype (STEP 7)

### Why GPS is Required
YOLO computer vision tells us **WHAT** was detected (e.g., a "Potential Survivor" or "Fire"), but GPS tells rescue teams **WHERE** the detection occurred on Earth. Without spatial coordinates, ground rescue teams cannot locate survivors in dense forests or disaster zones.

### Why IMU is Useful
An Inertial Measurement Unit (IMU) tracks the drone's orientation in 3D space:
- **Roll & Pitch:** The drone's tilt angles.
- **Yaw / Heading:** The compass direction the drone is facing.
When combining camera pixel coordinates with drone tilt and altitude, the IMU enables precise projection of where the camera was pointing on the ground (critical for future geo-tagging).

### Why the Current Prototype Uses Simulated Telemetry
There is currently no physical drone, flight controller, or GPS/IMU hardware attached to the development laptop. Rather than blocking software development, we implemented a modular `SimulatedTelemetry` subsystem (`app/telemetry.py`).

> **Prototype Notice:** Prototype mode: GPS and IMU telemetry are simulated. In deployment, these values will be supplied by the drone's GPS/IMU hardware.

### What Values Are Currently Simulated
- **GPS:** Latitude (`13.0827° N`), Longitude (`80.2707° E`), Altitude (`120.0 m` AGL).
- **Motion:** Speed (`12.0 m/s` ≈ 43 km/h), Heading (`87.0°` East-Northeast).
- **IMU:** Roll (`2.0°`), Pitch (`-1.0°`), Yaw (`87.0°`).
- **Dynamic Progression:** In dynamic mode, coordinates and heading drift smoothly over time to simulate a drone executing an active disaster search grid.

---

## 8.1 Step 8 — Geo-Tagging + Interactive Map

### 1. Why Location Information is Required
When a disaster-response drone flies over a wildfire or flood zone, detecting a person or a fire cluster is only half the mission. Ground rescue teams cannot navigate to pixel coordinate `(x: 423, y: 348)`. They need geographic coordinates (latitude and longitude) to deploy emergency ground vehicles, paramedics, and firefighters directly to the scene.

### 2. What GPS Provides
The Global Positioning System (GPS) receiver on the drone provides:
- **Latitude:** North/South spatial position on Earth.
- **Longitude:** East/West spatial position on Earth.
- **Altitude:** Height above ground level (AGL) in meters.

### 3. How a Detection is Associated with the Drone GPS Position
The `GeoTagger` module (`app/geotagging.py`) takes accepted YOLO detections and attaches the drone's current telemetry reading at the instant of detection:

```text
YOLO Perception:
Potential Survivor (91% confidence, bbox [423, 348, 612, 844])

+

Drone Telemetry:
GPS: 13.0827° N, 80.2707° E, 120.0 m AGL

↓

Geo-Tagged Incident:
{
    "class": "potential_survivor",
    "conf": 0.91,
    "bbox": [423, 348, 612, 844],
    "location": {
        "latitude": 13.0827,
        "longitude": 80.2707,
        "altitude": 120.0
    },
    "location_source": "simulated_gps"
}
```

### 4. Why the Current Prototype Uses Simulated GPS
There is currently no physical drone or hardware GPS module attached to this development machine. Therefore, coordinates are generated by `SimulatedTelemetry` and clearly tagged with `"location_source": "simulated_gps"`.

### 5. Why This is an Approximate Reference Location
> **Important Technical Note:** YOLO detects objects in 2D camera image coordinates. In this prototype, the detection is geo-tagged with the drone's own GPS location as an **"Approximate Detection Location (Drone GPS Reference)"**. The drone location is not necessarily the exact physical point where the person is standing on the ground.

### 6. How Leaflet + OpenStreetMap Display the Location
The dashboard integrates **Leaflet.js** with free, open-source **OpenStreetMap** raster tiles:
- **🔵 Drone:** A pulsing blue radar pin shows the drone's real-time position and flight path.
- **🟢 Potential Survivor:** An emerald green pin placed at the approximate incident coordinates.
- **🔴 Fire:** A vibrant red pin highlighting fire combustion areas.
- **⚪ Smoke:** A smoke-gray pin identifying smoke plumes.
- **Deduplication Engine:** Detections occurring across consecutive video frames (e.g. at 3 FPS) are spatially clustered within 35 meters so the map displays clean, consolidated incident points rather than hundreds of duplicate markers.

### 7. Limitations of the Current Prototype
1. **Reference Approximation:** The marker represents the drone's location above the hazard, not the exact ray-ground intersection point.
2. **Flat Terrain Assumption:** No digital elevation models (DEM) are factored in yet.
3. **In-Memory Storage:** Detections and map incidents are currently held in runtime memory (database to be added in later steps).

### 8. How Real Deployment Could Improve Localization
In a production drone deployment, centimeter-accurate target geolocation can be calculated using:
- **Camera Intrinsics:** Focal length, optical center, and sensor pixel size.
- **Camera Extrinsics & Gimbal Angles:** Real-time gimbal pitch, yaw, and roll relative to the drone body.
- **Ray-Casting Ground Intersection:** Projecting the 2D bounding box center ray downward to intersect terrain using LiDAR or DEM elevation data.

---

## 8.2 Step 9 — Risk Analysis

> **Disclaimer:** The current risk engine is a prototype decision-support mechanism and is not a medically or operationally validated danger probability.

### 1. Why Risk Analysis is Needed
A perception system answers **WHAT** was detected, and GPS answers **WHERE** it was detected. However, search-and-rescue coordinators need to know **HOW RISKY** the situation is to triage limited emergency assets (helicopters, paramedics, smokejumpers).

### 2. Difference Between Detection Confidence and Risk
It is critical to distinguish AI confidence from operational danger:
- **Detection Confidence (e.g. 91%):** The neural network's statistical certainty that pixels represent a specific visual class (e.g. "We are 91% certain this object is a human").
- **Risk Level (e.g. CRITICAL):** The operational threat posed by the situation (e.g. a human trapped next to active flames). A high confidence does not equal high danger, nor does lower confidence mean safety.

### 3. How Survivor + Fire Creates Higher Risk (CRITICAL: 80–100)
When a `Potential Survivor` is detected alongside an active `Fire` combustion area, the situation is classified as **CRITICAL** (score: 88–100). The person is in immediate life-threatening danger from burns, extreme radiant heat, and rapid oxygen depletion.

### 4. How Survivor + Smoke is Handled (HIGH: 60–79)
When a `Potential Survivor` is detected in a `Smoke`-affected area without visible flames, the risk is classified as **HIGH** (score: 68–79). Dense smoke causes carbon monoxide poisoning, asphyxiation, and disorientation well before active flames arrive.

### 5. How Fire-Only Situations are Handled (HIGH: 60–79)
An active `Fire` without detected survivors is classified as **HIGH** (score: 65–79). While human life is not confirmed at risk in that frame, wildfires spread exponentially and threaten nearby sectors.

### 6. Why a Rule-Based Approach is Used in the Prototype
In life-or-death disaster response, AI decisions must be **transparent, deterministic, and explainable**. Rule-based classification ensures rescue commanders know exactly *why* a situation was flagged as CRITICAL without unpredictable black-box anomalies.

### 7. Risk Score Ranges
| Score Range | Risk Level | Description | Example Scenario |
| :--- | :--- | :--- | :--- |
| **0 – 29** | **LOW** | Routine monitoring, no active threats | Clear observation area |
| **30 – 59** | **MEDIUM** | Incident requiring attention | Survivor only, or smoke plume |
| **60 – 79** | **HIGH** | Hazardous environment | Fire only, or survivor in smoke |
| **80 – 100** | **CRITICAL** | Immediate life-safety emergency | Survivor in active fire zone |

### 8. Limitations of the Prototype
- **No Physiological Sensing:** Cannot assess vital signs, consciousness, or medical triage category (START/SALT).
- **Spatial Proximity Approximation:** Evaluates co-occurrence within the drone's current field of view / GPS reference.
- **Rule Simplicity:** Does not yet model wind speed, fire propagation direction, or terrain slope.

### 9. Future Possibility of Replacing Rules with a Trained Risk Model
Future iterations can fuse multi-modal inputs into an advanced spatial-temporal risk network:
- Thermal camera heat signatures (body temperature vs. ambient background).
- Fire rate-of-spread (ROS) simulation models.
- Survivor movement and posture classification (standing, walking, prone).

---

## 8.3 Step 10 — Priority Engine

> **Disclaimer:** The current priority engine is an explainable rule-based decision-support mechanism for prototype demonstration. It is not an automated medical dispatch guarantee.

### Architecture Data Flow
```text
Detection (YOLOv8 + Custom Fire/Smoke)
   ↓
Geo-tagging (Simulated GPS + Deduplication)
   ↓
Risk Analysis (Rule-Based Hazard Evaluation)
   ↓
Priority Engine (Operational Action Triage)
   ↓
P1 / P2 / P3 / P4 Dispatch Queue
```

### 1. Why Risk and Priority are Different
- **Risk Analysis (Step 9):** Answers *"How serious/hazardous is the detected incident?"* (evaluates physical hazard co-occurrence, e.g. radiant heat, asphyxiation).
- **Priority Engine (Step 10):** Answers *"Which incident should emergency responders handle first?"* (translates hazard severity into actionable operational triage queue order).

### 2. Why Responders Need Prioritization
In widespread natural disasters (wildfires, earthquakes), hundreds of detections and incidents can emerge simultaneously across miles of disaster zones. Emergency rescue personnel, ambulances, and water-drop aircraft are scarce. A priority queue ensures that life-threatening emergencies receive immediate dispatch while monitoring tasks do not monopolize critical units.

### 3. What P1 / P2 / P3 / P4 Mean
| Priority Tier | Label | Operational Meaning | Typical Scenario |
| :--- | :--- | :--- | :--- |
| **P1** | **IMMEDIATE** | Immediate responder attention required. Life-safety emergency. | Survivor trapped near active fire |
| **P2** | **HIGH** | High-priority incident requiring prompt response. | Active fire hazard (no human), or survivor in smoke |
| **P3** | **NORMAL** | Normal response priority. Routine rescue or containment. | Survivor in safe area, or smoke plume |
| **P4** | **LOW** | Low-priority / routine monitoring incident. | Clear surveillance sector / no active hazards |

### 4. How Survivor + Fire Becomes P1 (IMMEDIATE)
When a `Potential Survivor` is detected in an area with active `Fire` (or fire + smoke), flames and extreme radiant heat represent immediate, mortal danger. Regardless of minor confidence variations, the engine deterministically assigns **P1 — IMMEDIATE** (priority score: 94–100) to ensure zero triage delay.

### 5. How Multiple Incidents are Ranked
The `rank_incidents()` algorithm evaluates each spatially deduplicated incident in the mission registry, assigns tier weights (`P1`: 4000, `P2`: 3000, `P3`: 2000, `P4`: 1000), and adds the bounded priority score. The result is a sorted queue:
1. **Incident A:** Survivor + Fire -> **P1 (Score 98)**
2. **Incident C:** Fire only -> **P2 (Score 72)**
3. **Incident B:** Survivor only -> **P3 (Score 50)**

Original incident IDs (`INC-001`, `INC-002`) and GPS coordinates are strictly preserved across video frames.

### 6. Why the Current Engine is Rule-Based
In emergency disaster management, responders must have 100% transparency into *why* a particular incident was prioritized over another. A deterministic rule-based engine provides explainable, reproducible, and verifiable logic without neural hallucinations or unpredictability.

### 7. Why Detection Confidence is Not the Same as Danger
- **Model Confidence (e.g. 95%):** Statistical probability that the bounding box contains human pixels.
- **Risk Score (e.g. 95):** Quantitative severity of physical danger.
- **Priority (e.g. P1):** Urgency of dispatch action required.
A 99% confident smoke detection does not escalate to P1, whereas even a 52% survivor + fire detection remains P1 to preserve life safety.

### 8. How This Could Later be Replaced by a Trained Prioritization Model
Future iterations can train learned triage ranking models (e.g., reinforcement learning or gradient-boosted decision trees) incorporating:
- Live travel distance and estimated time of arrival (ETA) for responder units.
- Weather forecasts (wind vector, temperature, relative humidity).
- Available responder equipment (smokejumpers vs. structure engines vs. medevac).

### 9. Prototype Limitations
- **Simulated Dispatch:** Does not communicate with 911/CAD systems or dispatch real units.
- **No Resource Tracking:** Does not yet track rescuer positions, fleet availability, or hospital capacity.

---

## 8.4 Step 11 — Incident / Data Packet

The **Incident / Data Packet** layer standardizes disparate detection, spatial reference, telemetry, risk analysis, and operational priority outputs into ONE structured, validated, JSON-serializable incident record. It serves as the official data contract bridging the edge-AI drone subsystem with future rescue coordinator backends and dispatch dashboards.

### Architecture Data Flow:
```text
YOLO Perception (yolov8n + best.pt on CPU)
   ↓
Confidence Filtering (Threshold ≥ 0.50)
   ↓
Drone Telemetry (Simulated GPS Lat/Lon/Alt + IMU)
   ↓
Geo-Tagging & Spatial Clustering (35m Radius)
   ↓
Risk Engine (Explainable Hazard Co-occurrence 0–100)
   ↓
Priority Engine (Explainable Triage Tiers P1–P4)
   ↓
INCIDENT / DATA PACKET (app/incident.py)
   ↓
Flask REST API (/api/incidents, /api/incidents/<id>)
   ↓
Future Backend Database & Rescuer Dashboard
```

### Key Concepts & Design Details:
1. **Why an Incident Packet is Needed:** Drone perception produces separate telemetry, detection arrays, risk scores, and priority tiers across every frame. Rescue coordinators need a single, unified incident record containing all context.
2. **Why Detection Data Alone is Insufficient:** Knowing that a "Potential Survivor" was detected does not inform responders *where* they are located, *how severe* the surrounding hazards are, or *how urgently* rescue teams must be dispatched.
3. **How It Combines Components:** An incident packet fuses `detection` (bounding boxes and confidences), `location` (approximate GPS reference), `telemetry` (drone speed, heading, IMU), `risk` (hazard severity), `priority` (dispatch queue tier), and lifecycle `status` into a single object.
4. **Why Stable Incident IDs are Critical:** Generating random or frame-by-frame IDs would cause chaos. Stable sequential IDs (`INC-001`, `INC-002`, `INC-003`) give coordinators reliable references across communications.
5. **Duplicate Prevention:** Leverages 35-meter spatial clustering so continuous video streaming over the same incident updates `INC-001` with observation counts and latest coordinates rather than spawning hundreds of duplicate incidents.
6. **Meaning of `status = "NEW"`:** Marks that the incident has been detected and registered by the drone, but has not yet been processed by future rescue team workflows (e.g. ACKNOWLEDGED, ASSIGNED, IN_PROGRESS, RESOLVED).
7. **In-Memory Registry:** Stored safely in memory for this prototype phase without requiring external database dependencies.
8. **Future Backend Consumption:** Future backend services will ingest this JSON packet over WebSocket/REST to persist history in SQL/NoSQL databases.
9. **Future Rescuer Dashboard Usage:** Coordinator dashboards will parse the packet to plot pins on tactical maps, display live hazard badges, and dispatch response teams.
10. **Prototype Limitations:** Geolocation represents the drone's approximate GPS reference (`"location_source": "simulated_gps"`), and storage is currently in-memory.

---

## 8.5 Step 12 — Backend + Database Persistence

The **Backend + Database Persistence** layer replaces transient in-memory incident caching with a robust, lightweight, on-disk SQLite repository (`data/resq_ai.db`). It ensures that disaster incident packets, coordinates, risk assessments, operational priorities, and observation histories permanently survive application and server restarts.

### Architecture Data Flow:
```text
YOLO Perception (yolov8n + best.pt on CPU)
   ↓
Confidence Filtering (Threshold ≥ 0.50)
   ↓
Drone Telemetry (Simulated GPS Lat/Lon/Alt + IMU)
   ↓
Geo-Tagging & Spatial Clustering (35m Radius)
   ↓
Risk Engine (Explainable Hazard Co-occurrence 0–100)
   ↓
Priority Engine (Explainable Triage Tiers P1–P4)
   ↓
Incident Packet Builder (app/incident.py)
   ↓
Database Repository Manager (app/database.py)
   ↓
SQLite On-Disk Storage (data/resq_ai.db)
   ↓
Flask REST API (/api/incidents, /api/health)
   ↓
Future Rescue Coordinator Dashboard & Auth Layer
```

### Key Concepts & Design Details:
1. **Why In-Memory Storage is Insufficient:** If the drone stream or ground station server restarts or suffers a power loss, all accumulated incident logs, survivor coordinates, and triage statuses in memory would be permanently lost.
2. **Why Persistence is Needed:** Rescue operations span hours or days. Coordinators need a durable historical audit trail of where survivors were observed and how incident priorities evolved over time.
3. **Why SQLite was Selected:** SQLite requires zero server installation, runs serverlessly with ultra-low CPU overhead on edge devices, supports WAL (Write-Ahead Logging) for high-concurrency reading, and stores data in a single clean project file.
4. **Database Location:** Automatically created relative to the project root at `data/resq_ai.db`.
5. **Schema & Hybrid JSON Storage:** Core queryable fields (`incident_id`, `status`, `latitude`, `longitude`, `risk_score`, `priority`, `speed`, `heading`, `observation_count`) are stored in indexed relational columns, while dynamic bounding box arrays and factor lists are serialized into JSON columns for 100% loss-free reconstruction.
6. **Stable Sequential IDs Across Restarts:** The `DatabaseManager.get_next_incident_number()` inspects existing persistent records on startup so new incidents seamlessly continue the sequence (`INC-001`, `INC-002`, `INC-003`).
7. **Duplicate Prevention:** Spatial deduplication (35m radius) triggers an `UPDATE` on existing records rather than inserting duplicate rows.
8. **Flask API Integration:** `GET /api/incidents` and `GET /api/health` read directly from the persistent database, ensuring external consumers receive persistent data.
9. **Future Authentication Support:** The clean repository pattern in `app/database.py` isolates data access from HTTP routing, allowing future JWT/OAuth authentication layers to sit on top without rewriting database schemas.
10. **Cloud / PostgreSQL Migration Path:** The SQL repository structure easily adapts to PostgreSQL or cloud backends (AWS RDS / Supabase) by simply changing the database connection driver.

---

## 8.6 Step 13A — Authentication Foundation + Two User Roles

The **Authentication Foundation** layer introduces secure session-based authentication, role separation, and access control over the disaster command system. It provides two distinct operational roles while keeping sensitive passwords securely hashed in SQLite.

### Authentication & Role Architecture:
```text
                    ┌──────────────────┐
                    │   ResQ-AI Login  │
                    └────────┬─────────┘
                             │
                    Authenticate User
                             │
                 ┌───────────┴───────────┐
                 ↓                       ↓
        ┌─────────────────┐     ┌──────────────────┐
        │ Mission Operator│     │Rescue Coordinator│
        └────────┬────────┘     └────────┬─────────┘
                 ↓                       ↓
        AI Monitoring              Incident Console
                 ↓                       ↓
        Detection/Risk/Priority    Future Rescue Flow
                 │                       │
                 └──────────┬────────────┘
                            ↓
                      SQLite Backend
```

### Key Highlights & Design Details:
1. **Two System Roles:**
   - **Mission Operator (`mission_operator`):** Controls drone telemetry, monitors edge AI feeds, views live bounding boxes, risk engine outputs, and real-time mission maps (`/operator`, `/monitoring`, `/`).
   - **Rescue Coordinator (`rescue_coordinator`):** Field response dispatcher managing disaster incidents, team triage, and ground unit coordination (`/rescuer`).
2. **DEMO CREDENTIALS — PROTOTYPE ONLY:**
   - **Mission Operator:** `username: operator` | `password: operator123`
   - **Rescue Coordinator:** `username: rescuer` | `password: rescuer123`
3. **Password Security (No Plaintext):** Passwords are strictly hashed with `werkzeug.security.generate_password_hash` (`scrypt`/`pbkdf2:sha256`) before database insertion. Plaintext passwords are never saved or logged.
4. **Session-Based Access:** Minimal session data (`user_id`, `username`, `role`, `display_name`) is stored in Flask's client-side encrypted cookie. Passwords are never placed in the session.
5. **Route Protection & Role Whitelisting:** Decorators `@login_required` and `@role_required("mission_operator" | "rescue_coordinator")` protect endpoints. Unauthorized role attempts receive a clean HTTP 403 Forbidden page.
6. **Zero Disruption to Perception Pipeline:** The existing dual YOLO inference pipeline (`yolov8n.pt` + `best.pt`), simulated telemetry, GeoTagger, Risk Engine, and Priority Engine continue running unchanged.

---

## 8.7 Step 14 — Rescue Coordinator Incident Dashboard

The **Rescue Coordinator Incident Dashboard** provides a dedicated, operational command center for search-and-rescue response coordinators at `/rescuer`. Unlike the Mission Operator view (which focuses on edge perception, camera feeds, and drone telemetry), the Rescue Coordinator view focuses on consuming, triaging, filtering, and locating persistent disaster incidents generated by the AI system.

### Operational Separation:
- **Mission Operator:** *Generates intelligence* — monitors live YOLO bounding boxes, drone camera feeds, telemetry sensor status, and spatial clustering.
- **Rescue Coordinator:** *Consumes actionable incident packets* — triages prioritized incidents (`P1`–`P4`), tracks geolocation coordinates, inspects explainable risk assessments, and prepares response dispatches.

### Architecture Data Flow:
```text
AI Detection (YOLOv8n + YOLOv8m on CPU)
   ↓
Confidence Filter (≥ 0.50)
   ↓
Simulated GPS + IMU Telemetry
   ↓
Geo-Tagging & Deduplication (35m radius)
   ↓
Risk Engine (Explainable 0–100)
   ↓
Priority Engine (Triage Tiers P1–P4)
   ↓
Incident Packet Builder (app/incident.py)
   ↓
SQLite On-Disk Database (data/resq_ai.db)
   ↓
Flask REST API (/api/incidents)
   ↓
Rescue Coordinator Dashboard (/rescuer)
   ↓
[Future Steps 15–18]
Acknowledge → Assign Team → Rescue In Progress → Resolved
```

### Key Features & Design Details:
1. **Dynamic Top Summary Metrics:** Four live-updating cards displaying `Total Incidents`, `Critical Incidents` (`risk_level == "CRITICAL"`), `P1 — Immediate` (`priority == "P1"`), and `New Incidents` (`status == "NEW"`).
2. **Dynamic Critical Incident Alert Banner:** Highlights when one or more P1 incidents require urgent dispatch (`🚨 CRITICAL INCIDENTS REQUIRE ATTENTION`).
3. **Operational Urgency Sorting:** Incidents are strictly sorted by triage tier (`P1` → `P2` → `P3` → `P4`), then by risk level (`CRITICAL` → `HIGH` → `MEDIUM` → `LOW`), then by newest timestamp first.
4. **Interactive Filters & Search:** Filter incidents dynamically by Priority (`ALL`, `P1`, `P2`, `P3`, `P4`), Risk Level (`ALL`, `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`), Status (`ALL`, `NEW`), or Incident ID keyword search.
5. **Operational Leaflet Map:** Displays all geolocated incidents with color-coded markers (Survivor = Green, Fire = Red, Smoke = Gray) and glowing pulsing indicators for `P1` immediate incidents.
6. **Detailed Incident Modal:** Clicking `View Details` displays the full incident packet: priority scores and justifications, risk factors, raw detection confidence breakdown, approximate GPS coordinates, drone speed/heading/IMU telemetry, and observation timelines.
7. **Semantic Safety Notice:** Explicit disclaimer: *"Potential Survivor indicates human presence detected by on-device AI; vital status is unconfirmed. Coordinates reflect simulated GPS reference."*
8. **Auto-Refresh:** Periodically queries `GET /api/incidents` every 3 seconds to keep the incident queue, summary cards, and map synchronized without requiring full browser page reloads.

---

## 8.8 Step 15 — Incident Acknowledgement

The **Incident Acknowledgement Workflow** establishes an auditable operational handoff from automated AI triage to human-in-the-loop disaster response coordinators.

### Operational Lifecycle:
```text
                    AI PERCEPTION (Dual YOLO CPU)
                                 ↓
                     RISK ENGINE (Score 0–100)
                                 ↓
                     PRIORITY ENGINE (P1–P4)
                                 ↓
                      INCIDENT PACKET (NEW)
                                 ↓
                     SQLITE PERSISTENCE
                                 ↓
                    RESCUE COORDINATOR
                                 ↓
                    REVIEW INCIDENT PACKET
                                 ↓
                   [ ACKNOWLEDGE INCIDENT ]
                                 ↓
                           ACKNOWLEDGED
                                 ↓
                     [ STEP 16: ASSIGN TEAM ]
                                 ↓
                              ASSIGNED
```

### Operational Meaning:
- **`ACKNOWLEDGED` Definition:** The Rescue Coordinator has reviewed and accepted the incident for operational handling and response planning.
- **Explicit Boundary:** Acknowledgement does **NOT** mean:
  - Survivor has been rescued.
  - A rescue team has been dispatched (Step 16).
  - The incident is resolved (Step 18).

### Security & Role Authorization:
- **`rescue_coordinator` (`rescuer` / `rescuer123`):** Authorized to acknowledge incidents via `POST /api/incidents/<id>/acknowledge`.
- **`mission_operator` (`operator` / `operator123`):** Forbidden with HTTP 403 Access Denied.
- **Unauthenticated Users:** Rejected with HTTP 401 Unauthorized.

### Key Capabilities & Data Persistence:
1. **State Machine (`NEW` → `ACKNOWLEDGED`):** An incident can only be acknowledged when in `NEW` status. Repeated attempts return HTTP 409 Conflict.
2. **Audit Tracking:** Stores `acknowledged_by` (authenticated username) and `acknowledged_at` (timestamp) in SQLite (`data/resq_ai.db`).
3. **Data Integrity:** Detection confidence, bounding boxes, GPS coordinates, drone IMU telemetry, risk level, and triage priority remain completely unaltered.
4. **Dynamic UI Update:** Clicking `⚡ ACKNOWLEDGE INCIDENT` updates the card immediately to `🟢 Coordinator acknowledged` and displays audit details without a full page refresh.
5. **Real-time Metric Sync:** Summary counters update immediately: `New Incidents` decreases and `Acknowledged` increases.
6. **Perception Stability:** Ongoing real-time video frames detecting the same incident (spatial clustering within 35m) update observation counts while preserving the `ACKNOWLEDGED` status.

---

### 8.9 Step 16 — Rescue Team Assignment (`ACKNOWLEDGED` → `ASSIGNED`)

Step 16 establishes an interactive team assignment workflow in the Rescue Coordinator Incident Command Dashboard. Acknowledged incidents can now be formally assigned to a specialized rescue response team with a planned estimated arrival time.

```
AI Perception → Incident → NEW → [Acknowledge] → ACKNOWLEDGED → [Assign Team] → ASSIGNED
```

#### Predefined Static Response Teams Catalog (`app/rescue_teams.py`):
| Team ID | Team Name | Team Type | Primary Capabilities |
| :--- | :--- | :--- | :--- |
| `TEAM-001` | Ground Team Alpha | `GROUND_RESPONSE` | Survivor Extraction, Ground Navigation, First Aid |
| `TEAM-002` | Ground Team Bravo | `GROUND_RESPONSE` | Wildfire Containment, Search Perimeter, Heavy Rescue |
| `TEAM-003` | UAV Squad Beta | `UAV_RESPONSE` | Aerial Thermal Scanning, Live Video Feed, Drop Kits |
| `TEAM-004` | Medical Response Team | `MEDICAL_RESPONSE` | Emergency Triage, Critical Stabilization, Patient Transport |

#### Predefined Estimated Arrival Options:
- Supported values: `5, 10, 15, 20, 30` minutes.
- *Notice:* Labeled as prototype estimated arrival time for mission planning. Vital signs and physical arrival are not guaranteed.

#### Security & Role Authorization:
- **`rescue_coordinator` (`rescuer` / `rescuer123`):** Authorized to assign rescue teams via `POST /api/incidents/<id>/assign`.
- **`mission_operator` (`operator` / `operator123`):** Forbidden with HTTP 403 Access Denied.
- **Unauthenticated Users:** Rejected with HTTP 401 Unauthorized.
- **Audit Tamper Protection:** `assigned_by` is extracted strictly from server session (`session['username']`), ignoring any client-provided payload values.

#### Database Persistence Schema Migration:
The `incidents` table in `data/resq_ai.db` stores:
- `assigned_team_id TEXT NULL`
- `assigned_team_name TEXT NULL`
- `assigned_team_type TEXT NULL`
- `assigned_by TEXT NULL`
- `assigned_at TEXT NULL`
- `estimated_arrival_minutes INTEGER NULL`

#### State Machine & Validation Rules:
1. **Strict Lifecycle Sequence:** Only incidents in `ACKNOWLEDGED` status can be assigned to a team.
   - Attempting assignment on a `NEW` incident returns HTTP 409 Conflict (`Incident must be acknowledged before team assignment`).
   - Attempting assignment on an already `ASSIGNED` incident returns HTTP 409 Conflict (`Incident is already assigned to a team`).
2. **Payload Validation:** `team_id` must match a valid team from the server registry; `estimated_arrival_minutes` must be one of `[5, 10, 15, 20, 30]`. Invalid values return HTTP 400 Bad Request.
3. **Perception Loop Stability:** Spatial deduplication matching in `IncidentManager.process_and_sync` preserves `ASSIGNED` status and assignment metadata across video frames.

---

### 8.10 Step 17 — Rescue In Progress (`ASSIGNED` → `RESCUE_IN_PROGRESS`)

Step 17 represents the critical operational milestone when the designated emergency response team formally initiates the active search-and-rescue phase for an assigned incident.

```
                 INCIDENT
                    ↓
                   NEW
                    ↓
             ACKNOWLEDGED
                    ↓
                ASSIGNED
                    ↓
          ┌───────────────────┐
          │ START RESCUE      │
          │ Human Coordinator │
          └─────────┬─────────┘
                    ↓
          RESCUE IN PROGRESS
                    ↓
              FUTURE STEP 18
                 RESOLVED
```

#### Operational Meaning & Semantic Boundaries:
- **`RESCUE_IN_PROGRESS` Definition:** The human Rescue Coordinator has authorized and officially marked the operational rescue operation as active for the assigned team.
- **Audit Tracking:** The system records `rescue_started_by` (authenticated coordinator username) and `rescue_started_at` (server timestamp) to provide an immutable operational audit log.
- **Explicit Boundary:** `RESCUE_IN_PROGRESS` does **NOT** mean:
  - Survivor physically reached or extracted.
  - Survivor vital signs confirmed alive.
  - Medical outcome completed.
  - Incident resolved (reserved for Future Step 18).
- **Physical Tracking Notice:** This prototype records coordination state transitions and does **not** track real-time physical GPS coordinates of ground teams.

#### Security & Role Authorization:
- **`rescue_coordinator` (`rescuer` / `rescuer123`):** Authorized to start rescue operations via `POST /api/incidents/<id>/start-rescue`.
- **`mission_operator` (`operator` / `operator123`):** Strictly forbidden with HTTP 403 Access Denied.
- **Unauthenticated Requests:** Rejected with HTTP 401 Unauthorized.
- **Server Session Audit:** `rescue_started_by` is derived solely from `session['username']` to prevent client tampering.

#### Database Persistence Schema Migration:
The `incidents` table in `data/resq_ai.db` stores:
- `rescue_started_at TEXT NULL`
- `rescue_started_by TEXT NULL`

#### State Machine & Validation Guards:
1. **Strict Lifecycle Sequence:** Only incidents in `ASSIGNED` status can transition to `RESCUE_IN_PROGRESS`.
   - Attempting to start rescue on `NEW` or `ACKNOWLEDGED` incidents returns HTTP 409 Conflict (`Incident must have an assigned rescue team before rescue can start`).
   - Attempting to start rescue on already `RESCUE_IN_PROGRESS` incidents returns HTTP 409 Conflict (`Rescue operation is already in progress`).
2. **Data Integrity Preservation:** All prior audit data (`acknowledged_by`, `acknowledged_at`, `assigned_team_id`, `assigned_team_name`, `assigned_team_type`, `assigned_by`, `assigned_at`, `estimated_arrival_minutes`), AI detection coordinates, confidence values, GPS telemetry, risk levels, and triage priority scores remain completely intact.
3. **Perception Stability:** Real-time YOLO perception frames matching the incident within 35m spatial radius increment observation counts without resetting `RESCUE_IN_PROGRESS` to earlier states.

---

### 8.11 Prototype Mode — Simulated Drone Image → Incident (Step 17A)

In this prototype, uploaded disaster images are **NOT** treated as mere visual tests. Instead, every uploaded image represents **a simulated image captured by the disaster-response drone**.

Every successfully processed disaster image containing qualifying detections ($\ge 0.50$ confidence) enters the **exact same end-to-end incident generation and triage pipeline** used by the live perception stream:

```
Uploaded Test / Disaster Image
             ↓
    Unified YOLO Perception (CPU Inference)
             ↓
    Central Confidence Filter (Threshold ≥ 0.50)
             ↓
    Simulated Drone Telemetry (Deterministic Scenario Generator)
             ↓
    Geo-Tagging Engine (Approximate Simulated Drone Reference)
             ↓
    Explainable Risk Engine (Rule-based: Low / Medium / High / Critical)
             ↓
    Priority Triage Engine (Operational Tier: P1 / P2 / P3 / P4)
             ↓
    Standardized Incident Packet (Status: NEW)
             ↓
    Persistent SQLite Database (data/resq_ai.db)
             ↓
    Rescue Coordinator Dashboard (Active Prioritized Queue)
             ↓
            NEW
             ↓
        ACKNOWLEDGED (Human Coordinator Review)
             ↓
          ASSIGNED (Dispatched Rescue Team)
             ↓
     RESCUE IN PROGRESS (Active Field Operation)
```

#### Deterministic Prototype Scenario Registry (`app/simulated_mission.py`):
To prevent uploaded test images from merging into a single cluster or overlapping geographically, ResQ-AI utilizes a deterministic mission scenario registry:

| Image Filename | Scenario Name | Simulated GPS | Altitude | Speed / Heading | IMU (Roll / Pitch / Yaw) | Target Triage Tier |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `person.jpg` | Potential Survivor Search | `13.0827° N, 80.2707° E` | `120.0 m` | `12.0 m/s` • `87.0°` | `(2.0°, -1.0°, 87.0°)` | **P3 — Normal** (Medium Risk) |
| `fire.png` | Fire / Smoke Hazard | `13.0831° N, 80.2712° E` | `118.0 m` | `11.5 m/s` • `91.0°` | `(1.5°, -0.5°, 91.0°)` | **P2 — High** (High Risk) |
| `person_and_fire.jpg` | Critical Combined Incident | `13.0835° N, 80.2718° E` | `115.0 m` | `12.2 m/s` • `95.0°` | `(2.3°, -0.8°, 95.0°)` | **P1 — Immediate** (Critical Risk) |
| *Custom Upload* | Custom Disaster Capture | `13.0840° N, 80.2725° E` | `120.0 m` | `12.0 m/s` • `90.0°` | `(0.0°, 0.0°, 90.0°)` | *Evaluated dynamically* |

#### Key Technical Properties:
1. **Source Metadata:** Incidents created from test/uploaded images are tagged with `input_source = "uploaded_simulated_drone"`, `source_filename = "<filename>"`, and `location_source = "simulated_gps"`.
2. **Persistence & Availability:** Generated incidents are assigned sequential IDs (e.g. `INC-001`, `INC-002`), written immediately to SQLite, and populated on the Rescue Coordinator Dashboard.
3. **Strict Initial State:** All newly generated incidents start in status `NEW`. They are not auto-acknowledged, auto-assigned, or auto-started.
4. **Blank Image Handling:** If an uploaded image contains no detections $\ge 0.50$ confidence, no incident is created (`"incident_created": false`).
5. **No Geolocation Privacy Access:** The system never accesses laptop GPS, browser geolocation, or external location APIs.

---

## 9. How to Start the Application

### 1. Activate Environment
In PowerShell:
```powershell
cd D:\yolo\wildfire-detection
.\venv\Scripts\Activate.ps1
```

### 2. Launch the Flask Dashboard
```powershell
python app\app.py
```

### 3. Open in Browser
Visit:
```
http://localhost:5000/login
```

---

## 10. How to Test Images & Authentication

### Option A: Automated CLI Test Suite
Run the automated Rescue In Progress test suite (STEP 17):
```powershell
python test/test_rescue_progress.py
```
Verifies all 24 acceptance criteria: state transition (`ASSIGNED` → `RESCUE_IN_PROGRESS`), audit persistence (`rescue_started_by`, `rescue_started_at`), invalid transition guards (409), role isolation (operator 403, rescuer 200), session audit protection, spatial perception stability, restart persistence, and UI components.

Run the automated Rescue Team Assignment test suite (STEP 16):
```powershell
python test/test_team_assignment.py
```
Verifies all 24 acceptance criteria: static team registry, lookup/validation helpers, ETA options, SQLite schema migration, state transition (`ACKNOWLEDGED` → `ASSIGNED`), invalid status rejection (409), invalid payload rejection (400), role isolation (operator 403, rescuer 200), server session audit protection, spatial detection stability, and UI components.

Run the automated Incident Acknowledgement test suite (STEP 15):
```powershell
python test/test_acknowledgement.py
```
Verifies SQLite schema migration, state transition (`NEW` → `ACKNOWLEDGED`), audit persistence, restart recovery, repeat conflict protection (409), role authorization (operator 403, rescuer 200), perceptual update stability, and UI metrics.

Run the automated Rescue Coordinator dashboard test suite (STEP 14):
```powershell
python test/test_rescuer_dashboard.py
```
Verifies unauthenticated redirect, role-based 403 Forbidden protection, HTTP 200 dashboard loading, branding elements, incident queue, persistent incident retrieval, priority/risk/location structures, and Potential Survivor semantics.

Run the automated authentication test suite (STEP 13A):
```powershell
python test/test_auth.py
```
Verifies user database table creation, demo account generation, password hash verification (no plaintext), role whitelist enforcement, Flask `test_client()` login/logout, route protection, and 403 Forbidden role isolation.

Run the complete acceptance test suite verifying perception pipeline criteria:
```powershell
python test_pipeline.py
```
Output images are saved to `test/output/`:
- `test1_fire_result.jpg` (Fire/smoke detection)
- `test2_person_result.jpg` (Potential survivor detection)
- `test3_combined_result.jpg` (Both survivor and fire detected)

Run the automated telemetry test suite (STEP 7):
```powershell
python test/test_telemetry.py
```
Verifies GPS (latitude, longitude, altitude), IMU (roll, pitch, yaw), motion (speed, heading), and `"source": "simulated"`.

Run the automated geo-tagging test suite (STEP 8):
```powershell
python test/test_geotagging.py
```
Verifies GeoTagger creates geo-tagged detections, preserves class/confidence/bbox, attaches GPS coordinates, sets `location_source="simulated_gps"`, and prevents duplicate map markers.

Run the automated risk analysis test suite (STEP 9):
```powershell
python test/test_risk_engine.py
```
Verifies RiskEngine rule evaluation, score ranges (0–100), level classification (LOW, MEDIUM, HIGH, CRITICAL), human-readable explanation generation, and isolation of model confidence from risk probability.

Run the automated operational priority test suite (STEP 10):
```powershell
python test/test_priority_engine.py
```
Verifies PriorityEngine rule evaluation, triage tier classification (P1 IMMEDIATE, P2 HIGH, P3 NORMAL, P4 LOW), multiple incident ranking, and strict separation of detection confidence from dispatch urgency.

Run the automated incident data packet test suite (STEP 11):
```powershell
python test/test_incident.py
```
Verifies standardized incident packet creation, JSON serializability, sequential ID generation (`INC-001`, `INC-002`), in-place updating preserving ID, field validation, and spatial duplicate prevention.

Run the automated SQLite database persistence test suite (STEP 12):
```powershell
python test/test_database.py
```
Verifies SQLite schema creation, CRUD operations, nested JSON preservation, duplicate prevention, and cross-instance restart persistence.

### Option B: Interactive Dashboard Quick Test
On `http://localhost:5000`:
1. Click **👤 Test Person** to test `test/person.jpg`.
2. Click **🔥 Test Fire** to test `test/fire.png`.
3. Click **🚨 Test Person & Fire** to test `test/person_and_fire.jpg` and observe geolocated pins appear on the Leaflet Mission Map.
4. Click **📁 Upload Image** to drag and drop any image from your computer and view the annotated inference instantly.

---

## 11. Current Limitations
1. **Sequential CPU Inference:** Both models currently run sequentially on the CPU thread pool.
2. **RGB Lighting Sensitivity:** Under dense night conditions or blinding smoke, standard RGB cameras cannot penetrate obscurants without thermal imaging.
3. **Approximate Geolocation (Prototype):** Detections are geo-tagged with the drone's own GPS reference rather than a full ray-ground intersection.

---

## 12. Suggested Next Steps for the ResQ-AI Project
1. **Thermal Camera Integration (Long-Wave Infrared / LWIR):** Fuse RGB with FLIR thermal video to detect human body heat signatures through thick smoke and darkness.
2. **MAVLink / GPS Telemetry Integration:** Pair each bounding box with drone altitude, heading, and gimbal angles to calculate exact GPS coordinates (Geo-tagging) for search-and-rescue (SAR) ground teams.
3. **Model Quantization (OpenVINO / INT8):** Convert YOLO models to OpenVINO INT8 format for a further 2x–3x CPU inference speed boost on Intel processors.
