"""
ResQ-AI: Risk Engine Verification Test Suite (STEP 9)
-----------------------------------------------------
Verifies the 10 core acceptance criteria for the explainable rule-based RiskEngine:
1. No detections -> LOW
2. Potential survivor only -> MEDIUM
3. Smoke only -> MEDIUM
4. Fire only -> HIGH
5. Potential survivor + smoke -> HIGH
6. Potential survivor + fire -> CRITICAL
7. Potential survivor + fire + smoke -> CRITICAL
8. Risk score is bounded between 0 and 100
9. Risk reason is generated for all scenarios
10. Detection confidence is distinct from risk probability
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

from risk_engine import RiskEngine


def test_risk_engine():
    print("=" * 65)
    print("       RESQ-AI: RISK ENGINE VERIFICATION TEST (STEP 9)")
    print("=" * 65)

    engine = RiskEngine()

    # TEST 1: No detections
    print("\n[TEST 1] Testing empty detections (No detections)...")
    res1 = engine.assess([])
    assert res1["risk_level"] == "LOW", f"Expected LOW, got {res1['risk_level']}"
    assert 0 <= res1["risk_score"] <= 29, f"Score {res1['risk_score']} out of LOW range [0, 29]"
    print(f"  [PASS] Risk Level: {res1['risk_level']} | Score: {res1['risk_score']} | Reason: {res1['risk_reason']}")

    # TEST 2: Potential survivor only
    print("\n[TEST 2] Testing Potential Survivor only...")
    res2 = engine.assess([{"class": "potential_survivor", "conf": 0.91}])
    assert res2["risk_level"] == "MEDIUM", f"Expected MEDIUM, got {res2['risk_level']}"
    assert 30 <= res2["risk_score"] <= 59, f"Score {res2['risk_score']} out of MEDIUM range [30, 59]"
    print(f"  [PASS] Risk Level: {res2['risk_level']} | Score: {res2['risk_score']} | Reason: {res2['risk_reason']}")

    # TEST 3: Smoke only
    print("\n[TEST 3] Testing Smoke only...")
    res3 = engine.assess([{"class": "smoke", "conf": 0.72}])
    assert res3["risk_level"] == "MEDIUM", f"Expected MEDIUM, got {res3['risk_level']}"
    assert 30 <= res3["risk_score"] <= 59, f"Score {res3['risk_score']} out of MEDIUM range [30, 59]"
    print(f"  [PASS] Risk Level: {res3['risk_level']} | Score: {res3['risk_score']} | Reason: {res3['risk_reason']}")

    # TEST 4: Fire only
    print("\n[TEST 4] Testing Fire only...")
    res4 = engine.assess([{"class": "fire", "conf": 0.85}])
    assert res4["risk_level"] == "HIGH", f"Expected HIGH, got {res4['risk_level']}"
    assert 60 <= res4["risk_score"] <= 79, f"Score {res4['risk_score']} out of HIGH range [60, 79]"
    print(f"  [PASS] Risk Level: {res4['risk_level']} | Score: {res4['risk_score']} | Reason: {res4['risk_reason']}")

    # TEST 5: Potential survivor + smoke
    print("\n[TEST 5] Testing Potential Survivor + Smoke...")
    res5 = engine.assess([
        {"class": "potential_survivor", "conf": 0.89},
        {"class": "smoke", "conf": 0.74}
    ])
    assert res5["risk_level"] == "HIGH", f"Expected HIGH, got {res5['risk_level']}"
    assert 60 <= res5["risk_score"] <= 79, f"Score {res5['risk_score']} out of HIGH range [60, 79]"
    print(f"  [PASS] Risk Level: {res5['risk_level']} | Score: {res5['risk_score']} | Reason: {res5['risk_reason']}")

    # TEST 6: Potential survivor + fire
    print("\n[TEST 6] Testing Potential Survivor + Fire...")
    res6 = engine.assess([
        {"class": "potential_survivor", "conf": 0.91},
        {"class": "fire", "conf": 0.87}
    ])
    assert res6["risk_level"] == "CRITICAL", f"Expected CRITICAL, got {res6['risk_level']}"
    assert 80 <= res6["risk_score"] <= 100, f"Score {res6['risk_score']} out of CRITICAL range [80, 100]"
    print(f"  [PASS] Risk Level: {res6['risk_level']} | Score: {res6['risk_score']} | Reason: {res6['risk_reason']}")

    # TEST 7: Potential survivor + fire + smoke
    print("\n[TEST 7] Testing Potential Survivor + Fire + Smoke...")
    res7 = engine.assess([
        {"class": "potential_survivor", "conf": 0.90},
        {"class": "fire", "conf": 0.88},
        {"class": "smoke", "conf": 0.76}
    ])
    assert res7["risk_level"] == "CRITICAL", f"Expected CRITICAL, got {res7['risk_level']}"
    assert 80 <= res7["risk_score"] <= 100, f"Score {res7['risk_score']} out of CRITICAL range [80, 100]"
    print(f"  [PASS] Risk Level: {res7['risk_level']} | Score: {res7['risk_score']} | Reason: {res7['risk_reason']}")

    # TEST 8: Verify risk score is bounded between 0 and 100
    print("\n[TEST 8] Testing Risk Score bounds across multiple conditions...")
    test_suite = [res1, res2, res3, res4, res5, res6, res7]
    for idx, r in enumerate(test_suite, start=1):
        assert 0 <= r["risk_score"] <= 100, f"Score {r['risk_score']} out of bounds [0, 100]"
        assert isinstance(r["risk_score"], int), f"Score {r['risk_score']} is not an integer"
    print("  [PASS] All evaluated scores strictly bounded between [0, 100] as integers.")

    # TEST 9: Verify risk reason is generated
    print("\n[TEST 9] Testing risk reason generation and quality...")
    for idx, r in enumerate(test_suite, start=1):
        assert "risk_reason" in r and len(r["risk_reason"]) > 10, f"Empty or short reason in test {idx}"
    print("  [PASS] Human-readable explanation produced for all scenarios.")

    # TEST 10: Verify detection confidence is not incorrectly presented as risk probability
    print("\n[TEST 10] Testing distinction between model confidence and risk score...")
    # Example: low-confidence person (0.52) vs high-confidence smoke (0.95)
    # The person still presents a survivor situation (MEDIUM), whereas smoke is environmental hazard
    low_conf_survivor = engine.assess([{"class": "potential_survivor", "conf": 0.52}])
    assert low_conf_survivor["risk_level"] == "MEDIUM"
    assert low_conf_survivor["highest_confidence"] == 0.52
    assert "disclaimer" in low_conf_survivor
    print("  [PASS] 'highest_confidence' explicitly tracks neural network detection confidence.")
    print("  [PASS] Disclaimer present: model confidence strictly isolated from physiological/medical risk probability.")

    print("\n" + "=" * 65)
    print("  ALL 10 RISK ENGINE VERIFICATION TESTS PASSED! [OK]")
    print("=" * 65)
    return 0


if __name__ == '__main__':
    sys.exit(test_risk_engine())
