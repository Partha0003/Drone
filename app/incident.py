"""
ResQ-AI: Standardized Incident / Data Packet Module (STEPS 11 & 12)
-------------------------------------------------------------------
Constructs, validates, and manages standardized disaster incident data packets.
Integrates with SQLite DatabaseManager for persistent, durable on-disk records.

KEY RESPONSIBILITIES:
1. Standardizes Detection + Telemetry + Geo-Location + Risk + Priority into ONE packet.
2. Generates and preserves stable sequential incident IDs (INC-001, INC-002, etc.).
3. Respects spatial deduplication (35m radius) to prevent duplicate packets across frames.
4. Manages in-memory cache and synchronizes with SQLite persistent database.
5. Ensures 100% JSON-serializability and data contract validation.

PROTOTYPE NOTICE:
- Coordinates are an approximate drone GPS reference ("simulated_gps").
- Status starts as "NEW". No rescuer action workflow is applied in this step.
- Model confidence is strictly isolated from risk and priority scores.
"""

import math
import time
import json
from typing import List, Dict, Any, Optional

try:
    from database import DatabaseManager
except ImportError:
    try:
        from app.database import DatabaseManager
    except ImportError:
        DatabaseManager = None


class IncidentPacket:
    """
    Helper class to build and validate single standardized incident data packets.
    """

    REQUIRED_FIELDS = [
        "incident_id",
        "detection",
        "location",
        "location_source",
        "telemetry",
        "risk",
        "priority",
        "timestamp",
        "status",
    ]

    @staticmethod
    def build(
        incident_id: str,
        detections: List[Dict[str, Any]],
        location: Dict[str, Any],
        telemetry: Dict[str, Any],
        risk: Dict[str, Any],
        priority: Dict[str, Any],
        status: str = "NEW",
        first_seen: Optional[str] = None,
        last_seen: Optional[str] = None,
        observation_count: int = 1,
        location_source: str = "simulated_gps",
        acknowledged_at: Optional[str] = None,
        acknowledged_by: Optional[str] = None,
        assigned_team_id: Optional[str] = None,
        assigned_team_name: Optional[str] = None,
        assigned_team_type: Optional[str] = None,
        assigned_by: Optional[str] = None,
        assigned_at: Optional[str] = None,
        estimated_arrival_minutes: Optional[int] = None,
        rescue_started_at: Optional[str] = None,
        rescue_started_by: Optional[str] = None,
        input_source: str = "live_camera",
        source_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Build a standardized JSON-serializable incident data packet dictionary.
        """
        now_time = time.strftime("%H:%M:%S")
        first_seen_str = first_seen or now_time
        last_seen_str = last_seen or now_time

        # Extract unique classes
        raw_dets = []
        unique_classes = []
        for d in detections:
            if isinstance(d, dict):
                c_name = d.get("class", "unknown")
                if c_name not in unique_classes:
                    unique_classes.append(c_name)
                raw_dets.append({
                    "class": str(c_name),
                    "conf": round(float(d.get("conf", 0.0)), 3),
                    "bbox": [int(x) for x in d.get("bbox", [0, 0, 0, 0])],
                })

        # Sanitize location
        lat = round(float(location.get("latitude", 13.0827)), 6)
        lon = round(float(location.get("longitude", 80.2707)), 6)
        alt = round(float(location.get("altitude", 120.0)), 1)

        # Sanitize telemetry
        telem_motion = telemetry.get("motion", {}) if isinstance(telemetry, dict) else {}
        telem_imu = telemetry.get("imu", {}) if isinstance(telemetry, dict) else {}
        telem_gps = telemetry.get("gps", {}) if isinstance(telemetry, dict) else {}

        packet = {
            "incident_id": str(incident_id),
            "detection": {
                "classes": unique_classes,
                "detections": raw_dets,
            },
            "location": {
                "latitude": lat,
                "longitude": lon,
                "altitude": alt,
            },
            "location_source": str(location_source or "simulated_gps"),
            "telemetry": {
                "speed": round(float(telem_motion.get("speed", telemetry.get("speed", 12.0))), 1),
                "heading": round(float(telem_motion.get("heading", telemetry.get("heading", 87.0))), 1),
                "altitude": round(float(telem_gps.get("altitude", alt)), 1),
                "roll": round(float(telem_imu.get("roll", telemetry.get("roll", 2.0))), 1),
                "pitch": round(float(telem_imu.get("pitch", telemetry.get("pitch", -1.0))), 1),
                "yaw": round(float(telem_imu.get("yaw", telemetry.get("yaw", 87.0))), 1),
            },
            "risk": {
                "risk_score": int(risk.get("risk_score", 0)),
                "risk_level": str(risk.get("risk_level", "LOW")).upper(),
                "risk_reason": str(risk.get("risk_reason", "No active detections.")),
                "factors": list(risk.get("factors", unique_classes)),
            },
            "priority": {
                "priority": str(priority.get("priority", "P4")).upper(),
                "priority_label": str(priority.get("priority_label", "LOW")).upper(),
                "priority_score": int(priority.get("priority_score", 0)),
                "priority_reason": str(priority.get("priority_reason", "Routine monitoring.")),
            },
            "timestamp": now_time,
            "first_seen": first_seen_str,
            "last_seen": last_seen_str,
            "status": str(status).upper(),
            "observation_count": int(observation_count),
            "acknowledged_at": acknowledged_at,
            "acknowledged_by": acknowledged_by,
            "assigned_team_id": assigned_team_id,
            "assigned_team_name": assigned_team_name,
            "assigned_team_type": assigned_team_type,
            "assigned_by": assigned_by,
            "assigned_at": assigned_at,
            "estimated_arrival_minutes": estimated_arrival_minutes,
            "rescue_started_at": rescue_started_at,
            "rescue_started_by": rescue_started_by,
            "input_source": str(input_source or "live_camera"),
            "source_filename": source_filename,
        }

        return packet

    @classmethod
    def validate(cls, packet: Dict[str, Any]) -> bool:
        """
        Validate that an incident packet contains all required standard fields and non-null values.
        """
        if not isinstance(packet, dict):
            return False

        required_keys = [
            "incident_id", "detection", "location", "location_source",
            "telemetry", "risk", "priority", "timestamp",
            "first_seen", "last_seen", "status", "observation_count"
        ]
        for key in required_keys:
            if key not in packet or packet[key] is None:
                return False

        # Validate nested structures
        if not isinstance(packet["detection"], dict) or "classes" not in packet["detection"]:
            return False
        if not isinstance(packet["location"], dict) or "latitude" not in packet["location"]:
            return False
        if not isinstance(packet["risk"], dict) or "risk_level" not in packet["risk"]:
            return False
        if not isinstance(packet["priority"], dict) or "priority" not in packet["priority"]:
            return False

        return True


class IncidentManager:
    """
    Stateful Incident Packet Registry and Lifecycle Manager (STEP 11, 12, 15, 16 & 17).
    Maintains centralized sequential incident identifiers (INC-001, INC-002, ...)
    and synchronizes in-memory active incidents with persistent SQLite database storage.
    """

    def __init__(
        self,
        cluster_distance_meters: float = 35.0,
        max_incidents: int = 50,
        db_manager: Optional[Any] = None,
        db: Optional[Any] = None,
    ):
        self.cluster_distance_meters = float(cluster_distance_meters)
        self.max_incidents = int(max_incidents)
        self.db = db_manager if db_manager is not None else db
        self._incidents: List[Dict[str, Any]] = []
        self._next_id_counter: int = 1

        # Hydrate from SQLite if database is connected
        if self.db is not None:
            self._hydrate_from_db()

    def _hydrate_from_db(self) -> None:
        """
        Initialize in-memory registry from existing SQLite persisted records.
        Resumes next_id_counter strictly above highest existing ID.
        """
        try:
            persisted = self.db.get_all_incidents()
            self._incidents = list(persisted)
            max_num = 0
            for inc in self._incidents:
                inc_id = inc.get("incident_id", "")
                if inc_id.startswith("INC-"):
                    try:
                        num = int(inc_id.split("-")[1])
                        if num > max_num:
                            max_num = num
                    except (ValueError, IndexError):
                        pass
            self._next_id_counter = max_num + 1
        except Exception:
            self._incidents = []
            self._next_id_counter = 1

    def create_incident(
        self,
        detections: List[Dict[str, Any]],
        location: Dict[str, Any],
        telemetry: Dict[str, Any],
        risk: Dict[str, Any],
        priority: Dict[str, Any],
        status: str = "NEW",
        location_source: str = "simulated_gps",
        input_source: str = "live_camera",
        source_filename: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Explicitly create a new standardized incident packet with the next sequential ID and persist to DB.
        """
        inc_id = f"INC-{self._next_id_counter:03d}"
        self._next_id_counter += 1

        packet = IncidentPacket.build(
            incident_id=inc_id,
            detections=detections,
            location=location,
            telemetry=telemetry,
            risk=risk,
            priority=priority,
            status=status,
            location_source=location_source,
            input_source=input_source,
            source_filename=source_filename,
        )

        self._incidents.append(packet)
        if len(self._incidents) > self.max_incidents:
            self._incidents.pop(0)

        # Persist to SQLite
        if self.db is not None:
            self.db.upsert_incident(packet)

        return packet

    def update_incident(self, incident_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Update an existing incident packet in-memory and SQLite while strictly preserving its incident_id.
        """
        for inc in self._incidents:
            if inc["incident_id"] == incident_id:
                # Merge updates
                for k, v in updates.items():
                    if k == "incident_id":
                        continue  # Never overwrite incident_id
                    if k in inc and isinstance(inc[k], dict) and isinstance(v, dict):
                        inc[k].update(v)
                    else:
                        inc[k] = v
                inc["last_seen"] = time.strftime("%H:%M:%S")
                inc["status"] = updates.get("status", inc.get("status", "NEW"))

                if self.db is not None:
                    self.db.update_incident(inc)
                return inc

        # If not in cache, check DB directly
        if self.db is not None:
            db_inc = self.db.get_incident(incident_id)
            if db_inc:
                for k, v in updates.items():
                    if k == "incident_id":
                        continue
                    if k in db_inc and isinstance(db_inc[k], dict) and isinstance(v, dict):
                        db_inc[k].update(v)
                    else:
                        db_inc[k] = v
                db_inc["last_seen"] = time.strftime("%H:%M:%S")
                db_inc["status"] = updates.get("status", db_inc.get("status", "NEW"))
                self.db.update_incident(db_inc)
                self._incidents.append(db_inc)
                return db_inc

        return None

    def process_and_sync(
        self,
        detections: List[Dict[str, Any]],
        telemetry: Dict[str, Any],
        risk: Dict[str, Any],
        priority: Dict[str, Any],
        input_source: str = "live_camera",
        source_filename: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Main pipeline integration method:
        Takes current frame detections, telemetry, risk, and priority.
        If empty detections -> returns None.
        If detections exist -> spatially matches against existing registry incidents (35m radius).
        - If nearby incident found: updates detections, risk, priority, observation count, smoothly nudges GPS.
        - If no nearby incident found: creates a new incident with next sequential ID (INC-001, etc.).

        Returns:
            dict: The active/matched incident packet.
        """
        if not detections:
            return None

        # Extract primary location from first detection or telemetry GPS
        primary_det = detections[0]
        loc = primary_det.get("location", {})
        if not loc and isinstance(telemetry, dict):
            loc = telemetry.get("gps", {})

        lat = float(loc.get("latitude", 13.0827))
        lon = float(loc.get("longitude", 80.2707))
        alt = float(loc.get("altitude", 120.0))
        source = primary_det.get("location_source", telemetry.get("source", "simulated_gps"))
        if source == "simulated":
            source = "simulated_gps"

        # Check for spatial match in existing incident packets
        for inc in self._incidents:
            inc_lat = inc["location"]["latitude"]
            inc_lon = inc["location"]["longitude"]
            dist = self._haversine_distance(lat, lon, inc_lat, inc_lon)

            if dist <= self.cluster_distance_meters:
                # Spatial Match -> Update existing incident in-place
                inc["observation_count"] += 1
                inc["last_seen"] = time.strftime("%H:%M:%S")

                if input_source != "live_camera":
                    inc["input_source"] = input_source
                if source_filename:
                    inc["source_filename"] = source_filename

                # Update detection contents
                existing_classes = inc["detection"]["classes"]
                for d in detections:
                    c_name = d.get("class")
                    if c_name and c_name not in existing_classes:
                        existing_classes.append(c_name)

                # Append or replace latest raw detections
                inc["detection"]["detections"] = [
                    {
                        "class": str(d.get("class", "unknown")),
                        "conf": round(float(d.get("conf", 0.0)), 3),
                        "bbox": [int(x) for x in d.get("bbox", [0, 0, 0, 0])],
                    }
                    for d in detections
                ]

                # Update location with rolling average
                inc["location"]["latitude"] = round((inc_lat + lat) / 2.0, 6)
                inc["location"]["longitude"] = round((inc_lon + lon) / 2.0, 6)
                inc["location"]["altitude"] = round(alt, 1)

                # Update risk and priority with latest evaluations
                inc["risk"] = {
                    "risk_score": int(risk.get("risk_score", inc["risk"]["risk_score"])),
                    "risk_level": str(risk.get("risk_level", inc["risk"]["risk_level"])).upper(),
                    "risk_reason": str(risk.get("risk_reason", inc["risk"]["risk_reason"])),
                    "factors": list(risk.get("factors", inc["detection"]["classes"])),
                }

                inc["priority"] = {
                    "priority": str(priority.get("priority", inc["priority"]["priority"])).upper(),
                    "priority_label": str(priority.get("priority_label", inc["priority"]["priority_label"])).upper(),
                    "priority_score": int(priority.get("priority_score", inc["priority"]["priority_score"])),
                    "priority_reason": str(priority.get("priority_reason", inc["priority"]["priority_reason"])),
                }

                # Persist update to SQLite
                if self.db is not None:
                    self.db.update_incident(inc)

                return inc

        # No nearby incident -> Create new standardized packet
        return self.create_incident(
            detections=detections,
            location={"latitude": lat, "longitude": lon, "altitude": alt},
            telemetry=telemetry,
            risk=risk,
            priority=priority,
            status="NEW",
            location_source=source,
            input_source=input_source,
            source_filename=source_filename,
        )

    def get_incident(self, incident_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a single incident packet by ID (from memory or SQLite).
        """
        for inc in self._incidents:
            if inc.get("incident_id") == incident_id:
                return dict(inc)
        if self.db is not None:
            return self.db.get_incident(incident_id)
        return None

    def acknowledge_incident(self, incident_id: str, username: str) -> Any:
        """
        Operational state transition: Acknowledge an incident (NEW -> ACKNOWLEDGED).
        Updates in-memory registry and persists to SQLite.
        """
        for inc in self._incidents:
            if inc.get("incident_id") == incident_id:
                if str(inc.get("status", "NEW")).upper() != "NEW":
                    return "ALREADY_ACKNOWLEDGED"
                now_time = time.strftime("%H:%M:%S")
                inc["status"] = "ACKNOWLEDGED"
                inc["acknowledged_at"] = now_time
                inc["acknowledged_by"] = str(username)
                if self.db is not None:
                    self.db.acknowledge_incident(incident_id, username)
                return inc

        if self.db is not None:
            res = self.db.acknowledge_incident(incident_id, username)
            if isinstance(res, dict):
                self._incidents.append(res)
            return res

        return None

    def assign_team(
        self,
        incident_id: str,
        team_id: str,
        team_name: str,
        team_type: str,
        username: str,
        estimated_arrival_minutes: int,
    ) -> Any:
        """
        Operational state transition: Assign a rescue response team (ACKNOWLEDGED -> ASSIGNED).
        Updates in-memory registry and persists to SQLite.
        """
        for inc in self._incidents:
            if inc.get("incident_id") == incident_id:
                current_status = str(inc.get("status", "NEW")).upper()
                if current_status == "NEW":
                    return "MUST_BE_ACKNOWLEDGED"
                elif current_status == "ASSIGNED":
                    return "ALREADY_ASSIGNED"
                elif current_status != "ACKNOWLEDGED":
                    return "INVALID_STATUS"

                now_time = time.strftime("%H:%M:%S")
                inc["status"] = "ASSIGNED"
                inc["assigned_team_id"] = str(team_id)
                inc["assigned_team_name"] = str(team_name)
                inc["assigned_team_type"] = str(team_type)
                inc["assigned_by"] = str(username)
                inc["assigned_at"] = now_time
                inc["estimated_arrival_minutes"] = int(estimated_arrival_minutes)
                if self.db is not None:
                    self.db.assign_team(
                        incident_id=incident_id,
                        team_id=team_id,
                        team_name=team_name,
                        team_type=team_type,
                        username=username,
                        estimated_arrival_minutes=estimated_arrival_minutes,
                    )
                return inc

        if self.db is not None:
            res = self.db.assign_team(
                incident_id=incident_id,
                team_id=team_id,
                team_name=team_name,
                team_type=team_type,
                username=username,
                estimated_arrival_minutes=estimated_arrival_minutes,
            )
            if isinstance(res, dict):
                self._incidents.append(res)
            return res

        return None

    def start_rescue(self, incident_id: str, username: str) -> Any:
        """
        Operational state transition: Start rescue operation (ASSIGNED -> RESCUE_IN_PROGRESS) (STEP 17).
        Updates in-memory registry and persists to SQLite.
        """
        for inc in self._incidents:
            if inc.get("incident_id") == incident_id:
                current_status = str(inc.get("status", "NEW")).upper()
                if current_status in ("NEW", "ACKNOWLEDGED"):
                    return "MUST_BE_ASSIGNED"
                elif current_status == "RESCUE_IN_PROGRESS":
                    return "ALREADY_IN_PROGRESS"
                elif current_status != "ASSIGNED":
                    return "INVALID_STATUS"

                now_time = time.strftime("%H:%M:%S")
                inc["status"] = "RESCUE_IN_PROGRESS"
                inc["rescue_started_by"] = str(username)
                inc["rescue_started_at"] = now_time
                if self.db is not None:
                    self.db.start_rescue(incident_id, username)
                return inc

        if self.db is not None:
            res = self.db.start_rescue(incident_id, username)
            if isinstance(res, dict):
                self._incidents.append(res)
            return res

        return None

    def get_all_incidents(self) -> List[Dict[str, Any]]:
        """
        Return all stored standardized incident packets.
        """
        if self.db is not None:
            return self.db.get_all_incidents()
        return [dict(inc) for inc in self._incidents]

    def delete_incident(self, incident_id: str) -> bool:
        """
        Delete a single incident from memory and SQLite.
        """
        self._incidents = [i for i in self._incidents if i.get("incident_id") != incident_id]
        if self.db is not None:
            return self.db.delete_incident(incident_id)
        return True

    def clear_incidents(self) -> None:
        """
        Clear all in-memory incidents and reset SQLite registry.
        """
        self._incidents.clear()
        self._next_id_counter = 1
        if self.db is not None:
            self.db.clear_incidents()

    @staticmethod
    def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Calculate great-circle distance between two GPS coordinates in meters.
        """
        r = 6371000.0  # Earth radius in meters
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)

        a = (
            math.sin(delta_phi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return r * c
