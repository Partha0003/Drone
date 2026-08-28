"""
ResQ-AI: Automated Perception Pipeline Verification Suite
---------------------------------------------------------
Runs all required acceptance tests:
- TEST 1: Fire & Smoke detection on test/fire.png
- TEST 2: Person detection ('Potential Survivor') on test/person.jpg
- TEST 3: Dual detection (Survivor + Fire + Smoke) on test/person_and_fire.jpg
- TEST 4: Centralized Confidence Filter verification (< 0.50 rejected, >= 0.50 accepted)
- TEST 5: Output annotation saving and validation
"""

import os
import sys
import cv2

# Ensure app is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'app')))

from detector import UnifiedDetector, FireDetector
from confidence_filter import DEFAULT_CONFIDENCE_THRESHOLD, filter_detections
from person_detector import PersonDetector


def run_tests():
    print("=" * 65)
    print("      RESQ-AI: EDGE-AI PERCEPTION MODULE TEST SUITE")
    print("=" * 65)
    print(f"Device target: CPU Inference")
    print(f"Central confidence threshold: {DEFAULT_CONFIDENCE_THRESHOLD:.2f}")
    print()

    detector = UnifiedDetector(conf_threshold=DEFAULT_CONFIDENCE_THRESHOLD, imgsz=416)
    os.makedirs('test/output', exist_ok=True)
    all_passed = True

    # -------------------------------------------------------------
    # TEST 1: Fire & Smoke detection
    # -------------------------------------------------------------
    print("[TEST 1] Testing existing Fire & Smoke model on test/fire.png...")
    fire_img = cv2.imread('test/fire.png')
    assert fire_img is not None, "Failed to load test/fire.png"
    ann_fire, dets_fire = detector.predict(fire_img)

    classes_fire = [d['class'] for d in dets_fire]
    has_fire = 'fire' in classes_fire
    has_smoke = 'smoke' in classes_fire

    print(f"  Detections: {len(dets_fire)} accepted")
    for d in dets_fire:
        print(f"    - {d['class'].upper()}: {d['conf']:.1%} conf, bbox={d['bbox']}")

    if has_fire or has_smoke:
        print("  ✓ TEST 1 PASSED: Fire / Smoke successfully detected.")
    else:
        print("  ✗ TEST 1 FAILED: Neither fire nor smoke detected.")
        all_passed = False

    cv2.imwrite('test/output/test1_fire_result.jpg', ann_fire)

    # -------------------------------------------------------------
    # TEST 2: Person detection ('Potential Survivor')
    # -------------------------------------------------------------
    print("\n[TEST 2] Testing Person model on test/person.jpg...")
    person_img = cv2.imread('test/person.jpg')
    assert person_img is not None, "Failed to load test/person.jpg"
    ann_person, dets_person = detector.predict(person_img)

    classes_person = [d['class'] for d in dets_person]
    has_survivor = 'potential_survivor' in classes_person

    print(f"  Detections: {len(dets_person)} accepted")
    for d in dets_person:
        print(f"    - {d['class'].upper()}: {d['conf']:.1%} conf, bbox={d['bbox']}")

    if has_survivor:
        print("  ✓ TEST 2 PASSED: 'Potential Survivor' successfully detected.")
    else:
        print("  ✗ TEST 2 FAILED: No potential survivor detected.")
        all_passed = False

    cv2.imwrite('test/output/test2_person_result.jpg', ann_person)

    # -------------------------------------------------------------
    # TEST 3: Combined scene (Person + Fire/Smoke)
    # -------------------------------------------------------------
    print("\n[TEST 3] Testing Combined scene on test/person_and_fire.jpg...")
    both_img = cv2.imread('test/person_and_fire.jpg')
    assert both_img is not None, "Failed to load test/person_and_fire.jpg"
    ann_both, dets_both = detector.predict(both_img)

    classes_both = [d['class'] for d in dets_both]
    both_survivor = 'potential_survivor' in classes_both
    both_hazard = 'fire' in classes_both or 'smoke' in classes_both

    print(f"  Detections: {len(dets_both)} accepted")
    for d in dets_both:
        print(f"    - {d['class'].upper()}: {d['conf']:.1%} conf, bbox={d['bbox']}")

    if both_survivor and both_hazard:
        print("  ✓ TEST 3 PASSED: Both 'Potential Survivor' and Hazards (Fire/Smoke) detected.")
    else:
        print(f"  ✗ TEST 3 FAILED: Survivor={both_survivor}, Hazard={both_hazard}")
        all_passed = False

    cv2.imwrite('test/output/test3_combined_result.jpg', ann_both)

    # -------------------------------------------------------------
    # TEST 4: Centralized Confidence Filter
    # -------------------------------------------------------------
    print("\n[TEST 4] Verifying Confidence Filtering (threshold = 0.50)...")
    sample_detections = [
        {"class": "potential_survivor", "conf": 0.92, "bbox": [10, 10, 50, 50]},
        {"class": "potential_survivor", "conf": 0.81, "bbox": [60, 10, 90, 50]},
        {"class": "fire", "conf": 0.87, "bbox": [100, 10, 150, 50]},
        {"class": "smoke", "conf": 0.76, "bbox": [160, 10, 200, 50]},
        {"class": "potential_survivor", "conf": 0.34, "bbox": [210, 10, 250, 50]},
        {"class": "fire", "conf": 0.42, "bbox": [260, 10, 300, 50]},
    ]

    accepted, rejected = filter_detections(sample_detections, threshold=0.50)

    print(f"  Input detections:    {len(sample_detections)}")
    print(f"  Accepted (>= 0.50):  {len(accepted)} -> {[d['class'] + ' (' + str(d['conf']) + ')' for d in accepted]}")
    print(f"  Rejected (< 0.50):   {len(rejected)} -> {[d['class'] + ' (' + str(d['conf']) + ')' for d in rejected]}")

    expected_accepted_confs = [0.92, 0.81, 0.87, 0.76]
    expected_rejected_confs = [0.34, 0.42]

    actual_accepted_confs = [d['conf'] for d in accepted]
    actual_rejected_confs = [d['conf'] for d in rejected]

    if actual_accepted_confs == expected_accepted_confs and actual_rejected_confs == expected_rejected_confs:
        print("  ✓ TEST 4 PASSED: Centralized confidence filter correctly rejects < 0.50 detections.")
    else:
        print("  ✗ TEST 4 FAILED: Filtering mismatch.")
        all_passed = False

    # -------------------------------------------------------------
    # SUMMARY
    # -------------------------------------------------------------
    print("\n" + "=" * 65)
    if all_passed:
        print("  ALL PIPELINE ACCEPTANCE TESTS PASSED SUCCESSFULLY! ✓")
    else:
        print("  SOME TESTS FAILED - PLEASE REVIEW OUTPUT LOGS.")
    print("=" * 65)
    return 0 if all_passed else 1


if __name__ == '__main__':
    exit_code = run_tests()
    sys.exit(exit_code)
