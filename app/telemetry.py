"""
ResQ-AI: Simulated Telemetry Subsystem (STEP 7)
------------------------------------------------
Provides GPS and IMU telemetry for the ResQ-AI drone perception module.

PROTOTYPE NOTICE:
Prototype mode: GPS and IMU telemetry are simulated. In deployment, these
values will be supplied by the drone's GPS/IMU hardware (e.g., via MAVLink,
serial NMEA stream, or flight controller board).
"""

import time
import math


class SimulatedTelemetry:
    """
    Simulates onboard drone GPS and IMU telemetry data.
    Designed with a clean interface so it can be swapped for a real
    hardware telemetry reader in future deployment phases.
    """

    def __init__(
        self,
        base_lat: float = 13.0827,
        base_lon: float = 80.2707,
        base_alt: float = 120.0,
        base_speed: float = 12.0,
        base_heading: float = 87.0,
        base_roll: float = 2.0,
        base_pitch: float = -1.0,
        dynamic: bool = True
    ):
        """
        Initialize simulated drone telemetry.

        Args:
            base_lat: Reference latitude (e.g., disaster staging area).
            base_lon: Reference longitude.
            base_alt: Cruising altitude in meters above ground level (AGL).
            base_speed: Ground speed in m/s (~43 km/h).
            base_heading: Heading angle in degrees (0-359).
            base_roll: Tilt angle about longitudinal axis in degrees.
            base_pitch: Tilt angle about lateral axis in degrees.
            dynamic: If True, values change smoothly over time to simulate flight.
        """
        self.base_lat = base_lat
        self.base_lon = base_lon
        self.base_alt = base_alt
        self.base_speed = base_speed
        self.base_heading = base_heading
        self.base_roll = base_roll
        self.base_pitch = base_pitch
        self.dynamic = dynamic
        self.start_time = time.time()

    def get_telemetry(self) -> dict:
        """
        Retrieve current drone telemetry packet.

        Returns:
            dict: Standardized telemetry structure containing GPS, IMU, motion,
                  and metadata indicating simulation status.
        """
        if not self.dynamic:
            return {
                "gps": {
                    "latitude": round(self.base_lat, 6),
                    "longitude": round(self.base_lon, 6),
                    "altitude": round(self.base_alt, 1),
                },
                "imu": {
                    "roll": round(self.base_roll, 1),
                    "pitch": round(self.base_pitch, 1),
                    "yaw": round(self.base_heading, 1),
                },
                "motion": {
                    "speed": round(self.base_speed, 1),
                    "heading": round(self.base_heading, 1),
                },
                "source": "simulated"
            }

        elapsed = time.time() - self.start_time

        # Gentle deterministic flight trajectory
        # Latitude / Longitude advance slightly (~0.0001 deg every 10s)
        current_lat = self.base_lat + (0.000012 * elapsed)
        current_lon = self.base_lon + (0.000015 * elapsed)

        # Altitude slight fluctuation (+/- 0.8m atmospheric thermal/wind drift)
        current_alt = self.base_alt + (0.8 * math.sin(elapsed * 0.2))

        # Speed slight variance (+/- 0.5 m/s)
        current_speed = max(0.0, self.base_speed + (0.5 * math.cos(elapsed * 0.15)))

        # Heading and yaw slow compass drift (+/- 1.5 deg)
        current_heading = (self.base_heading + (1.5 * math.sin(elapsed * 0.1))) % 360.0
        current_yaw = current_heading

        # Small IMU oscillation from drone stabilization
        current_roll = self.base_roll + (0.5 * math.sin(elapsed * 0.4))
        current_pitch = self.base_pitch + (0.4 * math.cos(elapsed * 0.35))

        return {
            "gps": {
                "latitude": round(current_lat, 6),
                "longitude": round(current_lon, 6),
                "altitude": round(current_alt, 1),
            },
            "imu": {
                "roll": round(current_roll, 1),
                "pitch": round(current_pitch, 1),
                "yaw": round(current_yaw, 1),
            },
            "motion": {
                "speed": round(current_speed, 1),
                "heading": round(current_heading, 1),
            },
            "source": "simulated"
        }
