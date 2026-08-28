"""
ResQ-AI: Geo-Tagging & Spatial Reference Module (STEP 8)
---------------------------------------------------------
Associates perception detections (Potential Survivor, Fire, Smoke) with the
drone's spatial telemetry (GPS latitude, longitude, altitude).

PROTOTYPE NOTICE:
Coordinates are approximate detection locations derived from the drone's GPS
reference position. In this prototype, GPS telemetry is simulated ("simulated_gps").
True pixel-to-ground coordinates in production will incorporate camera intrinsics,
gimbal tilt/pitch, drone attitude, and digital elevation models (DEM).
"""

import math
import time
from typing import List, Dict, Any, Optional


class GeoTagger:
    """
    Associates 2D vision detections with 3D geographic coordinates
    and manages deduplicated incidents for mapping.
    """

    def __init__(self, cluster_distance_meters: float = 40.0, max_incidents: int = 50):
        """
        Initialize the GeoTagger.

        Args:
            cluster_distance_meters: Radius in meters within which detections of the
                                     same class are clustered as the same incident.
            max_incidents: Maximum number of incidents to track in memory.
        """
        self.cluster_distance_meters = cluster_distance_meters
        self.max_incidents = max_incidents
        self.incidents: List[Dict[str, Any]] = []
        self._next_id = 1

    def geotag(self, detection: Dict[str, Any], telemetry: Dict[str, Any]) -> Dict[str, Any]:
        """
        Attach geographic location information to a single detection dictionary.

        Args:
            detection: Detection dict with 'class', 'conf', 'bbox'.
            telemetry: Telemetry dict containing 'gps' and optional 'source'.

        Returns:
            dict: New detection dict preserving all original keys plus
                  'location' and 'location_source'.
        """
        gps_data = telemetry.get('gps', {}) if isinstance(telemetry, dict) else {}
        
        latitude = float(gps_data.get('latitude', 13.0827))
        longitude = float(gps_data.get('longitude', 80.2707))
        altitude = float(gps_data.get('altitude', 120.0))
        location_source = telemetry.get('source', 'simulated_gps') if isinstance(telemetry, dict) else 'simulated_gps'

        # Ensure location_source explicitly notes simulated_gps
        if location_source == 'simulated':
            location_source = 'simulated_gps'

        # Create shallow copy preserving original keys (class, conf, bbox, etc.)
        geotagged = dict(detection)
        geotagged['location'] = {
            'latitude': round(latitude, 6),
            'longitude': round(longitude, 6),
            'altitude': round(altitude, 1),
        }
        geotagged['location_source'] = location_source
        geotagged['timestamp'] = time.strftime('%H:%M:%S')

        return geotagged

    def geotag_detections(
        self,
        detections: List[Dict[str, Any]],
        telemetry: Dict[str, Any],
        update_incidents: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Attach geographic coordinates to multiple detections.

        Args:
            detections: List of detection dicts.
            telemetry: Current telemetry dict.
            update_incidents: If True, adds or updates incidents in the map incident history.

        Returns:
            list: List of geo-tagged detection dicts.
        """
        geotagged_list = []
        for det in detections:
            gt = self.geotag(det, telemetry)
            geotagged_list.append(gt)
            if update_incidents:
                self.record_incident(gt)

        return geotagged_list

    def record_incident(self, geotagged_det: Dict[str, Any]) -> Dict[str, Any]:
        """
        Record a geo-tagged detection into the incident list with spatial deduplication.
        If an existing incident of the same class is located within cluster_distance_meters,
        its confidence, location, and timestamp are updated instead of creating a duplicate.

        Returns:
            dict: The created or updated incident object.
        """
        cls_name = geotagged_det.get('class', 'unknown')
        conf = geotagged_det.get('conf', 0.0)
        loc = geotagged_det.get('location', {})
        lat = loc.get('latitude', 13.0827)
        lon = loc.get('longitude', 80.2707)
        alt = loc.get('altitude', 120.0)
        source = geotagged_det.get('location_source', 'simulated_gps')

        # Check for nearby existing incident of same class
        for inc in self.incidents:
            if inc['class'] == cls_name:
                dist = self._haversine_distance(
                    lat, lon,
                    inc['location']['latitude'], inc['location']['longitude']
                )
                if dist <= self.cluster_distance_meters:
                    # Update existing incident
                    inc['count'] += 1
                    inc['last_seen'] = time.strftime('%H:%M:%S')
                    # Update with higher confidence if seen better
                    if conf > inc['conf']:
                        inc['conf'] = conf
                    # Smoothly nudge position to latest
                    inc['location']['latitude'] = round((inc['location']['latitude'] + lat) / 2.0, 6)
                    inc['location']['longitude'] = round((inc['location']['longitude'] + lon) / 2.0, 6)
                    inc['location']['altitude'] = round(alt, 1)
                    return inc

        # No nearby incident found -> create new incident
        new_inc = {
            'id': f"INC-{self._next_id:03d}",
            'class': cls_name,
            'conf': conf,
            'location': {
                'latitude': lat,
                'longitude': lon,
                'altitude': alt
            },
            'location_source': source,
            'first_seen': time.strftime('%H:%M:%S'),
            'last_seen': time.strftime('%H:%M:%S'),
            'count': 1
        }
        self._next_id += 1

        self.incidents.append(new_inc)
        if len(self.incidents) > self.max_incidents:
            self.incidents.pop(0)

        return new_inc

    def get_incidents(self) -> List[Dict[str, Any]]:
        """Return the current list of deduplicated incidents for map markers."""
        return list(self.incidents)

    def clear_incidents(self):
        """Clear the incident history."""
        self.incidents.clear()
        self._next_id = 1

    @staticmethod
    def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        Calculate the great-circle distance between two points on Earth in meters.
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
