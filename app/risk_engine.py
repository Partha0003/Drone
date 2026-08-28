"""
ResQ-AI: Explainable Rule-Based Risk Engine (STEP 9)
---------------------------------------------------
Evaluates the operational hazard severity of accepted and geo-tagged detections
to provide automated decision-support for disaster response teams.

PROTOTYPE NOTICE:
This module implements a deterministic, rule-based prototype risk classification
for demonstration and situational prioritization. It DOES NOT medically assess victims,
nor does the risk score represent a scientifically validated probability of death,
injury, or physiological danger.

CRITICAL DISTINCTION:
- Model Confidence: How statistically confident the neural network is that a pixel
  cluster belongs to a visual class (e.g., 91% confident it is a person).
- Risk Level: How operationally severe the detected environmental combination is
  (e.g., a person in the presence of active fire is classified as CRITICAL).
"""

from typing import List, Dict, Any, Optional


class RiskEngine:
    """
    Deterministic rule-based risk evaluation engine for multi-hazard aerial perception.
    """

    # Defined Score Ranges
    # 0 - 29:   LOW
    # 30 - 59:  MEDIUM
    # 60 - 79:  HIGH
    # 80 - 100: CRITICAL

    def __init__(self):
        pass

    def assess(self, detections: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """
        Evaluate risk level, numeric score, and human-readable explanation
        based on active detections.

        Args:
            detections: List of detection dicts (raw or geo-tagged) containing 'class' and 'conf'.

        Returns:
            dict: Structured risk assessment containing:
                  - risk_score (int, 0-100)
                  - risk_level (str: 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')
                  - risk_reason (str)
                  - factors (List[str])
                  - highest_confidence (float)
                  - assessment_type (str: 'prototype_rule_based')
        """
        if not detections:
            return {
                "risk_score": 0,
                "risk_level": "LOW",
                "risk_reason": "No active survivor or hazard detections in current observation window.",
                "factors": [],
                "highest_confidence": 0.0,
                "assessment_type": "prototype_rule_based",
                "disclaimer": "Prototype rule-based risk assessment. Not a medical or operational danger probability."
            }

        classes = [d.get('class') for d in detections if 'class' in d]
        has_survivor = 'potential_survivor' in classes
        has_fire = 'fire' in classes
        has_smoke = 'smoke' in classes

        confidences = [float(d.get('conf', 0.0)) for d in detections if 'conf' in d]
        highest_conf = max(confidences) if confidences else 0.0
        avg_conf = sum(confidences) / len(confidences) if confidences else 0.0

        factors = []
        if has_survivor:
            factors.append("potential_survivor")
        if has_fire:
            factors.append("fire")
        if has_smoke:
            factors.append("smoke")

        # Confidence modifier (bounded between 0 and 8 points)
        # Allows model certainty to slightly refine score without shifting categories
        conf_mod = int(round(avg_conf * 8))

        # Rule-based classification hierarchy:
        # 1. Potential Survivor + Fire (+ optional Smoke) -> CRITICAL
        if has_survivor and has_fire and has_smoke:
            base_score = 92
            risk_score = min(100, max(80, base_score + conf_mod))
            risk_level = "CRITICAL"
            risk_reason = "Potential survivor detected in an area with combined active fire and smoke hazards."

        elif has_survivor and has_fire:
            base_score = 88
            risk_score = min(100, max(80, base_score + conf_mod))
            risk_level = "CRITICAL"
            risk_reason = "Potential survivor detected in an area with active fire hazard."

        # 2. Potential Survivor + Smoke (no fire) -> HIGH
        elif has_survivor and has_smoke:
            base_score = 68
            risk_score = min(79, max(60, base_score + conf_mod))
            risk_level = "HIGH"
            risk_reason = "Potential survivor detected in a smoke-affected area."

        # 3. Fire + Smoke (no survivor) -> HIGH
        elif has_fire and has_smoke:
            base_score = 68
            risk_score = min(79, max(60, base_score + conf_mod))
            risk_level = "HIGH"
            risk_reason = "Fire and smoke hazards detected."

        # 4. Fire only -> HIGH
        elif has_fire:
            base_score = 65
            risk_score = min(79, max(60, base_score + conf_mod))
            risk_level = "HIGH"
            risk_reason = "Fire hazard detected."

        # 5. Potential Survivor only -> MEDIUM
        elif has_survivor:
            base_score = 40
            risk_score = min(59, max(30, base_score + conf_mod))
            risk_level = "MEDIUM"
            risk_reason = "Potential survivor detected without an identified fire or smoke hazard."

        # 6. Smoke only -> MEDIUM
        elif has_smoke:
            base_score = 35
            risk_score = min(59, max(30, base_score + conf_mod))
            risk_level = "MEDIUM"
            risk_reason = "Smoke plume detected; indicates hazardous air quality or emerging fire."

        else:
            risk_score = 10
            risk_level = "LOW"
            risk_reason = "Detections present but no recognized disaster hazards or survivors."

        return {
            "risk_score": int(risk_score),
            "risk_level": risk_level,
            "risk_reason": risk_reason,
            "factors": factors,
            "highest_confidence": round(highest_conf, 2),
            "assessment_type": "prototype_rule_based",
            "disclaimer": "Prototype rule-based risk assessment. Not a medical or operational danger probability."
        }
