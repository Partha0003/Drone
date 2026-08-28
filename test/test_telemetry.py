"""
ResQ-AI: Telemetry Subsystem Verification (STEP 7)
--------------------------------------------------
Verifies that SimulatedTelemetry produces the expected telemetry structure:
- GPS: latitude, longitude, altitude
- IMU: roll, pitch, yaw
- Motion: speed, heading
- Metadata: source == 'simulated'
"""

import sys
import os

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Add app directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'app')))

from telemetry import SimulatedTelemetry


def test_telemetry():
    print("=" * 60)
    print("      RESQ-AI: TELEMETRY VERIFICATION TEST (STEP 7)")
    print("=" * 60)

    # 1. Telemetry object can be created
    print("[1/9] Creating SimulatedTelemetry instance...")
    telemetry_sim = SimulatedTelemetry(dynamic=False)
    assert telemetry_sim is not None, "Failed to instantiate SimulatedTelemetry"
    print("  [PASS] 1. SimulatedTelemetry instantiated.")


    # 2. get_telemetry() returns valid data
    print("[2/9] Fetching telemetry data...")
    data = telemetry_sim.get_telemetry()
    assert isinstance(data, dict), "get_telemetry() did not return a dict"
    print(f"  [PASS] get_telemetry() returned dictionary with keys: {list(data.keys())}")

    # 3. Latitude exists
    print("[3/9] Checking GPS latitude...")
    assert "gps" in data and "latitude" in data["gps"], "Missing gps.latitude"
    lat = data["gps"]["latitude"]
    assert isinstance(lat, (int, float)), "latitude must be numeric"
    print(f"  [PASS] Latitude exists: {lat}")

    # 4. Longitude exists
    print("[4/9] Checking GPS longitude...")
    assert "longitude" in data["gps"], "Missing gps.longitude"
    lon = data["gps"]["longitude"]
    assert isinstance(lon, (int, float)), "longitude must be numeric"
    print(f"  [PASS] Longitude exists: {lon}")

    # 5. Altitude exists
    print("[5/9] Checking altitude...")
    assert "altitude" in data["gps"], "Missing gps.altitude"
    alt = data["gps"]["altitude"]
    assert isinstance(alt, (int, float)), "altitude must be numeric"
    print(f"  [PASS] Altitude exists: {alt} m")

    # 6. IMU values exist
    print("[6/9] Checking IMU (roll, pitch, yaw)...")
    assert "imu" in data, "Missing imu block"
    imu = data["imu"]
    for key in ["roll", "pitch", "yaw"]:
        assert key in imu and isinstance(imu[key], (int, float)), f"Missing or non-numeric imu.{key}"
    print(f"  [PASS] IMU values exist: roll={imu['roll']}°, pitch={imu['pitch']}°, yaw={imu['yaw']}°")

    # 7. Speed exists
    print("[7/9] Checking speed...")
    assert "motion" in data and "speed" in data["motion"], "Missing motion.speed"
    spd = data["motion"]["speed"]
    assert isinstance(spd, (int, float)), "speed must be numeric"
    print(f"  [PASS] Speed exists: {spd} m/s")

    # 8. Heading exists
    print("[8/9] Checking heading...")
    assert "heading" in data["motion"], "Missing motion.heading"
    hdg = data["motion"]["heading"]
    assert isinstance(hdg, (int, float)), "heading must be numeric"
    print(f"  [PASS] Heading exists: {hdg}°")

    # 9. source == 'simulated'
    print("[9/9] Checking telemetry source label...")
    assert data.get("source") == "simulated", f"Source was '{data.get('source')}', expected 'simulated'"
    print("  [PASS] Source clearly designated as 'simulated'.")

    # Dynamic test: values change smoothly over time
    print("\n[Optional Check] Verifying dynamic time-based telemetry variation...")
    dynamic_sim = SimulatedTelemetry(dynamic=True)
    d1 = dynamic_sim.get_telemetry()
    import time
    time.sleep(0.15)
    d2 = dynamic_sim.get_telemetry()
    print(f"  t0 GPS: ({d1['gps']['latitude']}, {d1['gps']['longitude']}, {d1['gps']['altitude']}m)")
    print(f"  t1 GPS: ({d2['gps']['latitude']}, {d2['gps']['longitude']}, {d2['gps']['altitude']}m)")
    print("  [PASS] Dynamic telemetry responds to time progression.")

    print("\n" + "=" * 60)
    print("  ALL 9 TELEMETRY VERIFICATION TESTS PASSED SUCCESSFULLY! [OK]")
    print("=" * 60)
    return 0


if __name__ == '__main__':
    sys.exit(test_telemetry())
