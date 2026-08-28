"""
ResQ-AI: SQLite Database & Persistence Repository Module (STEP 12)
------------------------------------------------------------------
Provides persistent SQLite storage for standardized incident data packets.
Bridges the live edge perception / triage pipeline with durable on-disk
storage, surviving server restarts and providing the foundation for future
rescue coordinator workflows and authentication layers.

KEY RESPONSIBILITIES:
1. Dynamic project-relative storage path (default: data/resq_ai.db).
2. Auto-creation of data/ directory and 'incidents' table schema.
3. High-performance, thread-safe SQLite operations with WAL journal mode.
4. Clean JSON serialization/deserialization for nested detection/telemetry data.
5. Idempotent upsert logic preserving stable incident IDs (INC-001, INC-002, etc.).
6. Next sequential ID calculation derived from durable persistent records.

PROTOTYPE NOTICE:
- Coordinates are an approximate drone GPS reference ("simulated_gps").
- Status starts as "NEW".
"""

import os
import sqlite3
import json
import time
from typing import List, Dict, Any, Optional


class DatabaseManager:
    """
    Manages SQLite database connections and CRUD operations for ResQ-AI incident packets.
    """

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize the database manager with a project-relative SQLite path.
        """
        if db_path is None:
            project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
            data_dir = os.path.join(project_root, "data")
            os.makedirs(data_dir, exist_ok=True)
            self.db_path = os.path.join(data_dir, "resq_ai.db")
        else:
            data_dir = os.path.dirname(os.path.abspath(db_path))
            if data_dir:
                os.makedirs(data_dir, exist_ok=True)
            self.db_path = os.path.abspath(db_path)

        self.initialize_database()

    def _get_connection(self) -> sqlite3.Connection:
        """
        Create and configure a thread-safe SQLite connection.
        """
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        # Enable WAL mode for high concurrency
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def initialize_database(self) -> None:
        """
        Create the 'incidents' table and necessary indices if they do not exist.
        """
        schema = """
        CREATE TABLE IF NOT EXISTS incidents (
            incident_id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'NEW',
            timestamp TEXT NOT NULL,
            first_seen TEXT NOT NULL,
            last_seen TEXT NOT NULL,
            observation_count INTEGER NOT NULL DEFAULT 1,
            
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            altitude REAL NOT NULL,
            location_source TEXT NOT NULL DEFAULT 'simulated_gps',
            
            speed REAL DEFAULT 0.0,
            heading REAL DEFAULT 0.0,
            roll REAL DEFAULT 0.0,
            pitch REAL DEFAULT 0.0,
            yaw REAL DEFAULT 0.0,
            
            risk_score INTEGER NOT NULL,
            risk_level TEXT NOT NULL,
            risk_reason TEXT NOT NULL,
            
            priority TEXT NOT NULL,
            priority_label TEXT NOT NULL,
            priority_score INTEGER NOT NULL,
            priority_reason TEXT NOT NULL,
            
            classes_json TEXT NOT NULL,
            detections_json TEXT NOT NULL,
            factors_json TEXT NOT NULL,
            raw_packet_json TEXT NOT NULL,
            
            acknowledged_at TEXT,
            acknowledged_by TEXT,
            
            assigned_team_id TEXT,
            assigned_team_name TEXT,
            assigned_team_type TEXT,
            assigned_by TEXT,
            assigned_at TEXT,
            estimated_arrival_minutes INTEGER,
            
            rescue_started_at TEXT,
            rescue_started_by TEXT,
            
            input_source TEXT DEFAULT 'live_camera',
            source_filename TEXT,
            
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_incidents_priority ON incidents(priority);
        CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
        CREATE INDEX IF NOT EXISTS idx_incidents_last_seen ON incidents(last_seen);

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            display_name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
        """
        with self._get_connection() as conn:
            conn.executescript(schema)
            # Migration check: Ensure new columns exist on existing databases
            cur = conn.execute("PRAGMA table_info(incidents);")
            columns = [row["name"] for row in cur.fetchall()]
            if "acknowledged_at" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN acknowledged_at TEXT;")
            if "acknowledged_by" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN acknowledged_by TEXT;")
            if "assigned_team_id" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN assigned_team_id TEXT;")
            if "assigned_team_name" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN assigned_team_name TEXT;")
            if "assigned_team_type" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN assigned_team_type TEXT;")
            if "assigned_by" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN assigned_by TEXT;")
            if "assigned_at" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN assigned_at TEXT;")
            if "estimated_arrival_minutes" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN estimated_arrival_minutes INTEGER;")
            if "rescue_started_at" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN rescue_started_at TEXT;")
            if "rescue_started_by" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN rescue_started_by TEXT;")
            if "input_source" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN input_source TEXT DEFAULT 'live_camera';")
            if "source_filename" not in columns:
                conn.execute("ALTER TABLE incidents ADD COLUMN source_filename TEXT;")
            conn.commit()

    def _row_to_packet(self, row: sqlite3.Row) -> Dict[str, Any]:
        """
        Convert a SQLite database row into a standardized incident packet dictionary.
        """
        try:
            # If raw_packet_json is intact, decode it and ensure updated status/observation_count
            packet = json.loads(row["raw_packet_json"])
            packet["incident_id"] = row["incident_id"]
            packet["status"] = row["status"]
            packet["first_seen"] = row["first_seen"]
            packet["last_seen"] = row["last_seen"]
            packet["observation_count"] = row["observation_count"]
            packet["location"]["latitude"] = float(row["latitude"])
            packet["location"]["longitude"] = float(row["longitude"])
            packet["location"]["altitude"] = float(row["altitude"])
            packet["risk"]["risk_score"] = int(row["risk_score"])
            packet["risk"]["risk_level"] = row["risk_level"]
            packet["risk"]["risk_reason"] = row["risk_reason"]
            packet["priority"]["priority"] = row["priority"]
            packet["priority"]["priority_label"] = row["priority_label"]
            packet["priority"]["priority_score"] = int(row["priority_score"])
            packet["priority"]["priority_reason"] = row["priority_reason"]
            packet["acknowledged_at"] = row["acknowledged_at"] if "acknowledged_at" in row.keys() else None
            packet["acknowledged_by"] = row["acknowledged_by"] if "acknowledged_by" in row.keys() else None
            packet["assigned_team_id"] = row["assigned_team_id"] if "assigned_team_id" in row.keys() else None
            packet["assigned_team_name"] = row["assigned_team_name"] if "assigned_team_name" in row.keys() else None
            packet["assigned_team_type"] = row["assigned_team_type"] if "assigned_team_type" in row.keys() else None
            packet["assigned_by"] = row["assigned_by"] if "assigned_by" in row.keys() else None
            packet["assigned_at"] = row["assigned_at"] if "assigned_at" in row.keys() else None
            packet["estimated_arrival_minutes"] = row["estimated_arrival_minutes"] if "estimated_arrival_minutes" in row.keys() else None
            packet["rescue_started_at"] = row["rescue_started_at"] if "rescue_started_at" in row.keys() else None
            packet["rescue_started_by"] = row["rescue_started_by"] if "rescue_started_by" in row.keys() else None
            packet["input_source"] = row["input_source"] if ("input_source" in row.keys() and row["input_source"]) else packet.get("input_source", "live_camera")
            packet["source_filename"] = row["source_filename"] if "source_filename" in row.keys() else packet.get("source_filename")
            return packet
        except Exception:
            # Fallback manual reconstruction if JSON parse fails
            classes = json.loads(row["classes_json"]) if row["classes_json"] else []
            detections = json.loads(row["detections_json"]) if row["detections_json"] else []
            factors = json.loads(row["factors_json"]) if row["factors_json"] else []

            return {
                "incident_id": row["incident_id"],
                "detection": {
                    "classes": classes,
                    "detections": detections,
                },
                "location": {
                    "latitude": float(row["latitude"]),
                    "longitude": float(row["longitude"]),
                    "altitude": float(row["altitude"]),
                },
                "location_source": row["location_source"],
                "telemetry": {
                    "speed": float(row["speed"]),
                    "heading": float(row["heading"]),
                    "altitude": float(row["altitude"]),
                    "roll": float(row["roll"]),
                    "pitch": float(row["pitch"]),
                    "yaw": float(row["yaw"]),
                },
                "risk": {
                    "risk_score": int(row["risk_score"]),
                    "risk_level": row["risk_level"],
                    "risk_reason": row["risk_reason"],
                    "factors": factors,
                },
                "priority": {
                    "priority": row["priority"],
                    "priority_label": row["priority_label"],
                    "priority_score": int(row["priority_score"]),
                    "priority_reason": row["priority_reason"],
                },
                "timestamp": row["timestamp"],
                "first_seen": row["first_seen"],
                "last_seen": row["last_seen"],
                "status": row["status"],
                "observation_count": int(row["observation_count"]),
                "acknowledged_at": row["acknowledged_at"] if "acknowledged_at" in row.keys() else None,
                "acknowledged_by": row["acknowledged_by"] if "acknowledged_by" in row.keys() else None,
                "assigned_team_id": row["assigned_team_id"] if "assigned_team_id" in row.keys() else None,
                "assigned_team_name": row["assigned_team_name"] if "assigned_team_name" in row.keys() else None,
                "assigned_team_type": row["assigned_team_type"] if "assigned_team_type" in row.keys() else None,
                "assigned_by": row["assigned_by"] if "assigned_by" in row.keys() else None,
                "assigned_at": row["assigned_at"] if "assigned_at" in row.keys() else None,
                "estimated_arrival_minutes": row["estimated_arrival_minutes"] if "estimated_arrival_minutes" in row.keys() else None,
                "rescue_started_at": row["rescue_started_at"] if "rescue_started_at" in row.keys() else None,
                "rescue_started_by": row["rescue_started_by"] if "rescue_started_by" in row.keys() else None,
                "input_source": row["input_source"] if ("input_source" in row.keys() and row["input_source"]) else "live_camera",
                "source_filename": row["source_filename"] if "source_filename" in row.keys() else None,
            }

    def insert_incident(self, packet: Dict[str, Any]) -> Dict[str, Any]:
        """
        Insert a new incident packet into the SQLite database.
        """
        inc_id = packet.get("incident_id")
        if not inc_id:
            raise ValueError("Incident packet missing required 'incident_id'")

        status = str(packet.get("status", "NEW")).upper()
        now_str = time.strftime("%H:%M:%S")
        timestamp = packet.get("timestamp", now_str)
        first_seen = packet.get("first_seen", timestamp)
        last_seen = packet.get("last_seen", timestamp)
        observation_count = int(packet.get("observation_count", 1))

        loc = packet.get("location", {})
        lat = float(loc.get("latitude", 13.0827))
        lon = float(loc.get("longitude", 80.2707))
        alt = float(loc.get("altitude", 120.0))
        loc_source = str(packet.get("location_source", "simulated_gps"))

        telem = packet.get("telemetry", {})
        speed = float(telem.get("speed", 12.0))
        heading = float(telem.get("heading", 87.0))
        roll = float(telem.get("roll", 2.0))
        pitch = float(telem.get("pitch", -1.0))
        yaw = float(telem.get("yaw", 87.0))

        risk = packet.get("risk", {})
        risk_score = int(risk.get("risk_score", 0))
        risk_level = str(risk.get("risk_level", "LOW")).upper()
        risk_reason = str(risk.get("risk_reason", ""))
        factors = risk.get("factors", [])

        priority = packet.get("priority", {})
        prio = str(priority.get("priority", "P4")).upper()
        prio_label = str(priority.get("priority_label", "LOW")).upper()
        prio_score = int(priority.get("priority_score", 0))
        prio_reason = str(priority.get("priority_reason", ""))

        det = packet.get("detection", {})
        classes = det.get("classes", [])
        raw_dets = det.get("detections", [])

        acknowledged_at = packet.get("acknowledged_at")
        acknowledged_by = packet.get("acknowledged_by")

        assigned_team_id = packet.get("assigned_team_id")
        assigned_team_name = packet.get("assigned_team_name")
        assigned_team_type = packet.get("assigned_team_type")
        assigned_by = packet.get("assigned_by")
        assigned_at = packet.get("assigned_at")
        estimated_arrival_minutes = packet.get("estimated_arrival_minutes")

        rescue_started_at = packet.get("rescue_started_at")
        rescue_started_by = packet.get("rescue_started_by")

        input_source = str(packet.get("input_source", "live_camera"))
        source_filename = packet.get("source_filename")

        classes_json = json.dumps(classes)
        detections_json = json.dumps(raw_dets)
        factors_json = json.dumps(factors)
        raw_packet_json = json.dumps(packet)

        query = """
        INSERT INTO incidents (
            incident_id, status, timestamp, first_seen, last_seen, observation_count,
            latitude, longitude, altitude, location_source,
            speed, heading, roll, pitch, yaw,
            risk_score, risk_level, risk_reason,
            priority, priority_label, priority_score, priority_reason,
            classes_json, detections_json, factors_json, raw_packet_json,
            acknowledged_at, acknowledged_by,
            assigned_team_id, assigned_team_name, assigned_team_type,
            assigned_by, assigned_at, estimated_arrival_minutes,
            rescue_started_at, rescue_started_by,
            input_source, source_filename
        ) VALUES (
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?, ?, ?,
            ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?,
            ?, ?, ?,
            ?, ?, ?,
            ?, ?,
            ?, ?
        );
        """
        params = (
            inc_id, status, timestamp, first_seen, last_seen, observation_count,
            lat, lon, alt, loc_source,
            speed, heading, roll, pitch, yaw,
            risk_score, risk_level, risk_reason,
            prio, prio_label, prio_score, prio_reason,
            classes_json, detections_json, factors_json, raw_packet_json,
            acknowledged_at, acknowledged_by,
            assigned_team_id, assigned_team_name, assigned_team_type,
            assigned_by, assigned_at, estimated_arrival_minutes,
            rescue_started_at, rescue_started_by,
            input_source, source_filename
        )

        with self._get_connection() as conn:
            conn.execute(query, params)
            conn.commit()

        return packet

    def update_incident(self, packet: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Update an existing incident packet in SQLite, strictly preserving incident_id.
        """
        inc_id = packet.get("incident_id")
        if not inc_id:
            return None

        status = str(packet.get("status", "NEW")).upper()
        last_seen = packet.get("last_seen", time.strftime("%H:%M:%S"))
        observation_count = int(packet.get("observation_count", 1))

        loc = packet.get("location", {})
        lat = float(loc.get("latitude", 13.0827))
        lon = float(loc.get("longitude", 80.2707))
        alt = float(loc.get("altitude", 120.0))

        risk = packet.get("risk", {})
        risk_score = int(risk.get("risk_score", 0))
        risk_level = str(risk.get("risk_level", "LOW")).upper()
        risk_reason = str(risk.get("risk_reason", ""))
        factors = risk.get("factors", [])

        priority = packet.get("priority", {})
        prio = str(priority.get("priority", "P4")).upper()
        prio_label = str(priority.get("priority_label", "LOW")).upper()
        prio_score = int(priority.get("priority_score", 0))
        prio_reason = str(priority.get("priority_reason", ""))

        det = packet.get("detection", {})
        classes = det.get("classes", [])
        raw_dets = det.get("detections", [])

        acknowledged_at = packet.get("acknowledged_at")
        acknowledged_by = packet.get("acknowledged_by")

        assigned_team_id = packet.get("assigned_team_id")
        assigned_team_name = packet.get("assigned_team_name")
        assigned_team_type = packet.get("assigned_team_type")
        assigned_by = packet.get("assigned_by")
        assigned_at = packet.get("assigned_at")
        estimated_arrival_minutes = packet.get("estimated_arrival_minutes")

        rescue_started_at = packet.get("rescue_started_at")
        rescue_started_by = packet.get("rescue_started_by")

        input_source = str(packet.get("input_source", "live_camera"))
        source_filename = packet.get("source_filename")

        classes_json = json.dumps(classes)
        detections_json = json.dumps(raw_dets)
        factors_json = json.dumps(factors)
        raw_packet_json = json.dumps(packet)

        query = """
        UPDATE incidents SET
            status = ?,
            last_seen = ?,
            observation_count = ?,
            latitude = ?,
            longitude = ?,
            altitude = ?,
            risk_score = ?,
            risk_level = ?,
            risk_reason = ?,
            priority = ?,
            priority_label = ?,
            priority_score = ?,
            priority_reason = ?,
            classes_json = ?,
            detections_json = ?,
            factors_json = ?,
            raw_packet_json = ?,
            acknowledged_at = ?,
            acknowledged_by = ?,
            assigned_team_id = ?,
            assigned_team_name = ?,
            assigned_team_type = ?,
            assigned_by = ?,
            assigned_at = ?,
            estimated_arrival_minutes = ?,
            rescue_started_at = ?,
            rescue_started_by = ?,
            input_source = ?,
            source_filename = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE incident_id = ?;
        """
        params = (
            status, last_seen, observation_count,
            lat, lon, alt,
            risk_score, risk_level, risk_reason,
            prio, prio_label, prio_score, prio_reason,
            classes_json, detections_json, factors_json, raw_packet_json,
            acknowledged_at, acknowledged_by,
            assigned_team_id, assigned_team_name, assigned_team_type,
            assigned_by, assigned_at, estimated_arrival_minutes,
            rescue_started_at, rescue_started_by,
            input_source, source_filename,
            inc_id
        )

        with self._get_connection() as conn:
            cur = conn.execute(query, params)
            conn.commit()
            if cur.rowcount == 0:
                return None

        return packet

    def acknowledge_incident(self, incident_id: str, username: str) -> Any:
        """
        Operational workflow: Acknowledge an incident (NEW -> ACKNOWLEDGED).
        Returns:
            dict: Updated incident dictionary on success.
            None: If incident_id does not exist.
            'ALREADY_ACKNOWLEDGED': If incident is not in NEW state.
        """
        inc = self.get_incident(incident_id)
        if not inc:
            return None

        current_status = str(inc.get("status", "NEW")).upper()
        if current_status != "NEW":
            return "ALREADY_ACKNOWLEDGED"

        now_time = time.strftime("%H:%M:%S")
        inc["status"] = "ACKNOWLEDGED"
        inc["acknowledged_at"] = now_time
        inc["acknowledged_by"] = str(username)

        # Update raw_packet_json with new status and acknowledgment
        raw_packet_json = json.dumps(inc)

        query = """
        UPDATE incidents SET
            status = 'ACKNOWLEDGED',
            acknowledged_at = ?,
            acknowledged_by = ?,
            raw_packet_json = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE incident_id = ?;
        """
        with self._get_connection() as conn:
            cur = conn.execute(query, (now_time, str(username), raw_packet_json, incident_id))
            conn.commit()

        return inc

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
        Operational workflow: Assign a rescue response team to an acknowledged incident (STEP 16).
        State transition: ACKNOWLEDGED -> ASSIGNED.
        Returns:
            dict: Updated incident dictionary on success.
            None: If incident_id does not exist.
            'MUST_BE_ACKNOWLEDGED': If incident is in NEW state.
            'ALREADY_ASSIGNED': If incident is already in ASSIGNED state.
            'INVALID_STATUS': If incident is in any other status.
        """
        inc = self.get_incident(incident_id)
        if not inc:
            return None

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

        raw_packet_json = json.dumps(inc)

        query = """
        UPDATE incidents SET
            status = 'ASSIGNED',
            assigned_team_id = ?,
            assigned_team_name = ?,
            assigned_team_type = ?,
            assigned_by = ?,
            assigned_at = ?,
            estimated_arrival_minutes = ?,
            raw_packet_json = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE incident_id = ?;
        """
        params = (
            str(team_id),
            str(team_name),
            str(team_type),
            str(username),
            now_time,
            int(estimated_arrival_minutes),
            raw_packet_json,
            incident_id,
        )
        with self._get_connection() as conn:
            conn.execute(query, params)
            conn.commit()

        return inc

    def start_rescue(self, incident_id: str, username: str) -> Any:
        """
        Operational workflow: Start rescue operation (ASSIGNED -> RESCUE_IN_PROGRESS) (STEP 17).
        State transition: ASSIGNED -> RESCUE_IN_PROGRESS.
        Returns:
            dict: Updated incident dictionary on success.
            None: If incident_id does not exist.
            'MUST_BE_ASSIGNED': If incident is in NEW or ACKNOWLEDGED status.
            'ALREADY_IN_PROGRESS': If incident is already in RESCUE_IN_PROGRESS status.
            'INVALID_STATUS': If incident is in any other status.
        """
        inc = self.get_incident(incident_id)
        if not inc:
            return None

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

        raw_packet_json = json.dumps(inc)

        query = """
        UPDATE incidents SET
            status = 'RESCUE_IN_PROGRESS',
            rescue_started_by = ?,
            rescue_started_at = ?,
            raw_packet_json = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE incident_id = ?;
        """
        params = (
            str(username),
            now_time,
            raw_packet_json,
            incident_id,
        )
        with self._get_connection() as conn:
            conn.execute(query, params)
            conn.commit()

        return inc

    def upsert_incident(self, packet: Dict[str, Any]) -> Dict[str, Any]:
        """
        Idempotent insert or update: If incident_id exists in SQLite -> update; else -> insert.
        """
        inc_id = packet.get("incident_id")
        if not inc_id:
            raise ValueError("Incident packet missing required 'incident_id'")

        existing = self.get_incident(inc_id)
        if existing:
            self.update_incident(packet)
        else:
            self.insert_incident(packet)
        return packet

    def get_incident(self, incident_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a single standardized incident packet by incident_id.
        """
        query = "SELECT * FROM incidents WHERE incident_id = ?;"
        with self._get_connection() as conn:
            cur = conn.execute(query, (incident_id,))
            row = cur.fetchone()
            if row:
                return self._row_to_packet(row)
        return None

    def get_all_incidents(self) -> List[Dict[str, Any]]:
        """
        Retrieve all persistent incident packets sorted by created timestamp.
        """
        query = "SELECT * FROM incidents ORDER BY incident_id ASC;"
        with self._get_connection() as conn:
            cur = conn.execute(query)
            rows = cur.fetchall()
            return [self._row_to_packet(r) for r in rows]

    def delete_incident(self, incident_id: str) -> bool:
        """
        Delete a single incident record by incident_id.
        """
        query = "DELETE FROM incidents WHERE incident_id = ?;"
        with self._get_connection() as conn:
            cur = conn.execute(query, (incident_id,))
            conn.commit()
            return cur.rowcount > 0

    def clear_incidents(self) -> None:
        """
        Clear all records from the incidents table.
        """
        query = "DELETE FROM incidents;"
        with self._get_connection() as conn:
            conn.execute(query)
            conn.commit()

    def get_next_incident_number(self) -> int:
        """
        Determine the next sequential incident number based on existing database records.
        Ensures restart safety so INC-001, INC-002 sequence continues seamlessly.
        """
        query = "SELECT incident_id FROM incidents;"
        max_num = 0
        with self._get_connection() as conn:
            cur = conn.execute(query)
            rows = cur.fetchall()
            for r in rows:
                inc_id = r["incident_id"]
                if inc_id.startswith("INC-"):
                    try:
                        num = int(inc_id.split("-")[1])
                        if num > max_num:
                            max_num = num
                    except (IndexError, ValueError):
                        pass
        return max_num + 1

    # =========================================================================
    # USER & AUTHENTICATION CRUD METHODS (STEP 13A)
    # =========================================================================

    def create_user(
        self,
        username: str,
        password_hash: str,
        role: str,
        display_name: str,
    ) -> Dict[str, Any]:
        """
        Insert a new user record into the users table.
        """
        query = """
        INSERT INTO users (username, password_hash, role, display_name)
        VALUES (?, ?, ?, ?);
        """
        with self._get_connection() as conn:
            cur = conn.execute(query, (username, password_hash, role, display_name))
            conn.commit()
            user_id = cur.lastrowid

        return {
            "id": user_id,
            "username": username,
            "password_hash": password_hash,
            "role": role,
            "display_name": display_name,
        }

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a single user dictionary by username.
        """
        query = "SELECT * FROM users WHERE username = ?;"
        with self._get_connection() as conn:
            cur = conn.execute(query, (username,))
            row = cur.fetchone()
            if row:
                return dict(row)
        return None

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve a single user dictionary by user ID.
        """
        query = "SELECT * FROM users WHERE id = ?;"
        with self._get_connection() as conn:
            cur = conn.execute(query, (user_id,))
            row = cur.fetchone()
            if row:
                return dict(row)
        return None

    def get_all_users(self) -> List[Dict[str, Any]]:
        """
        Retrieve all registered users (excluding raw passwords in presentation).
        """
        query = "SELECT id, username, role, display_name, created_at FROM users ORDER BY id ASC;"
        with self._get_connection() as conn:
            cur = conn.execute(query)
            rows = cur.fetchall()
            return [dict(r) for r in rows]

    def delete_user(self, username: str) -> bool:
        """
        Delete a user record by username.
        """
        query = "DELETE FROM users WHERE username = ?;"
        with self._get_connection() as conn:
            cur = conn.execute(query, (username,))
            conn.commit()
            return cur.rowcount > 0
