"""
ResQ-AI: Geo-Tagging Subsystem Verification (STEP 8)
----------------------------------------------------
Verifies that GeoTagger associates perception detections with drone GPS telemetry:
1. GeoTagger can be created
2. A detection can be geo-tagged
3. Latitude is attached
4. Longitude is attached
5. Altitude is attached
6. Original class is preserved
7. Original confidence is preserved
8. Original bbox is preserved
9. location_source is "simulated_gps"
Tested with: potential_survivor, fire, smoke
"""

import sys
import os

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

# Add app directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'app')))

from geotagging import GeoTagger


def test_geotagging():
    print("=" * 65)
    print("      RESQ-AI: GEO-TAGGING VERIFICATION TEST (STEP 8)")
    print("=" * 65)

    # 1. GeoTagger can be created
    print("[1/9] Creating GeoTagger instance...")
    geotagger = GeoTagger(cluster_distance_meters=30.0)
    assert geotagger is not None, "Failed to instantiate GeoTagger"
    print("  [PASS] 1. GeoTagger instantiated successfully.")

    # Telemetry sample
    sample_telemetry = {
        "gps": {
            "latitude": 13.0827,
            "longitude": 80.2707,
            "altitude": 120.0
        },
        "imu": {
            "roll": 2.0,
            "pitch": -1.0,
            "yaw": 87.0
        },
        "motion": {
            "speed": 12.0,
            "heading": 87.0
        },
        "source": "simulated"
    }

    # Test cases for all 3 detection classes
    test_cases = [
        {
            "class": "potential_survivor",
            "conf": 0.91,
            "bbox": [423, 348, 612, 844]
        },
        {
            "class": "fire",
            "conf": 0.87,
            "bbox": [102, 179, 1536, 893]
        },
        {
            "class": "smoke",
            "conf": 0.76,
            "bbox": [4, 9, 1042, 672]
        }
    ]

    for idx, raw_det in enumerate(test_cases, start=1):
        cls_name = raw_det["class"]
        print(f"\n--- Testing Class: {cls_name} ({idx}/{len(test_cases)}) ---")

        # 2. A detection can be geo-tagged
        geotagged = geotagger.geotag(raw_det, sample_telemetry)
        assert isinstance(geotagged, dict), f"geotag did not return dict for {cls_name}"
        print(f"  [PASS] 2. Detection geo-tagged.")

        # 3. Latitude attached
        assert "location" in geotagged and "latitude" in geotagged["location"], "Missing location.latitude"
        assert geotagged["location"]["latitude"] == 13.0827, f"Unexpected latitude: {geotagged['location']['latitude']}"
        print(f"  [PASS] 3. Latitude attached: {geotagged['location']['latitude']}")

        # 4. Longitude attached
        assert "longitude" in geotagged["location"], "Missing location.longitude"
        assert geotagged["location"]["longitude"] == 80.2707, f"Unexpected longitude: {geotagged['location']['longitude']}"
        print(f"  [PASS] 4. Longitude attached: {geotagged['location']['longitude']}")

        # 5. Altitude attached
        assert "altitude" in geotagged["location"], "Missing location.altitude"
        assert geotagged["location"]["altitude"] == 120.0, f"Unexpected altitude: {geotagged['location']['altitude']}"
        print(f"  [PASS] 5. Altitude attached: {geotagged['location']['altitude']} m")

        # 6. Original class preserved
        assert geotagged["class"] == raw_det["class"], f"Class corrupted: {geotagged['class']}"
        print(f"  [PASS] 6. Original class preserved: {geotagged['class']}")

        # 7. Original confidence preserved
        assert geotagged["conf"] == raw_det["conf"], f"Conf corrupted: {geotagged['conf']}"
        print(f"  [PASS] 7. Original confidence preserved: {geotagged['conf']}")

        # 8. Original bbox preserved
        assert geotagged["bbox"] == raw_det["bbox"], f"Bbox corrupted: {geotagged['bbox']}"
        print(f"  [PASS] 8. Original bbox preserved: {geotagged['bbox']}")

        # 9. location_source is simulated_gps
        source = geotagged.get("location_source")
        assert source == "simulated_gps", f"Source was '{source}', expected 'simulated_gps'"
        print(f"  [PASS] 9. location_source is: '{source}'")

    # Multi-detection batch test & deduplication check
    print("\n--- Testing Batch Geo-Tagging & Spatial Deduplication ---")
    batch_results = geotagger.geotag_detections(test_cases, sample_telemetry, update_incidents=True)
    assert len(batch_results) == 3, f"Expected 3 batch results, got {len(batch_results)}"
    print(f"  [PASS] Batch geo-tagging produced {len(batch_results)} items.")

    incidents = geotagger.get_incidents()
    assert len(incidents) == 3, f"Expected 3 incidents (one per class), got {len(incidents)}"
    print(f"  [PASS] Initial incident count: {len(incidents)}.")

    # Re-running same batch should update, NOT duplicate markers
    geotagger.geotag_detections(test_cases, sample_telemetry, update_incidents=True)
    incidents_after = geotagger.get_incidents()
    assert len(incidents_after) == 3, f"Deduplication failed: got {len(incidents_after)} incidents"
    print(f"  [PASS] Deduplication verified: consecutive frames did NOT create duplicate markers (count still 3).")

    print("\n" + "=" * 65)
    print("  ALL 9 GEO-TAGGING VERIFICATION TESTS PASSED! [OK]")
    print("=" * 65)
    return 0


if __name__ == '__main__':
    sys.exit(test_geotagging())
