"""
ResQ-AI: Explainable Rule-Based Priority Engine (STEP 10)
---------------------------------------------------------
Translates vision detections, geographic telemetry, and risk analysis into
actionable operational triage priority for search-and-rescue (SAR) dispatchers.

PURPOSE:
- Risk Engine answers: "How serious/hazardous is this incident?"
- Priority Engine answers: "Which incident should responders handle first?"

OPERATIONAL TIERS:
- P1 — IMMEDIATE: Immediate responder attention required (e.g. survivor in active fire).
- P2 — HIGH: High-priority incident requiring prompt response (e.g. fire hazard or survivor in smoke).
- P3 — NORMAL: Normal response priority (e.g. survivor without active fire/smoke, or smoke plume).
- P4 — LOW: Low-priority / routine monitoring incident (no active survivor or hazard).

PROTOTYPE NOTICE:
This is an explainable, deterministic rule-based priority engine for prototype decision
support. It is NOT a learned AI model and does NOT replace professional incident command judgment.
"""

from typing import List, Dict, Any, Optional


class PriorityEngine:
    """
    Deterministic rule-based operational prioritization and incident ranking engine.
    """

    # Priority score ranges:
    # 85 - 100: P1 — IMMEDIATE
    # 65 - 84:  P2 — HIGH
    # 35 - 64:  P3 — NORMAL
    # 0 - 34:   P4 — LOW

    def __init__(self):
        pass

    def evaluate(
        self,
        detections: Optional[List[Dict[str, Any]]] = None,
        risk_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Evaluate operational priority for a set of detections and risk assessment.

        Args:
            detections: List of detection dictionaries (with 'class', 'conf', optional 'location').
            risk_data: Optional risk assessment dictionary from RiskEngine.

        Returns:
            dict: Structured priority object containing:
                  - priority: 'P1', 'P2', 'P3', 'P4'
                  - priority_label: 'IMMEDIATE', 'HIGH', 'NORMAL', 'LOW'
                  - priority_score: int (0 - 100)
                  - priority_reason: str
                  - factors: List[str]
                  - triage_type: 'prototype_rule_based'
        """
        detections = detections or []
        risk_data = risk_data or {}

        if not detections:
            return {
                "priority": "P4",
                "priority_label": "LOW",
                "priority_score": 0,
                "priority_reason": "No active survivor or hazard detections requiring response dispatch.",
                "factors": [],
                "triage_type": "prototype_rule_based",
                "disclaimer": "Prototype rule-based priority triage. Not an automated medical dispatch guarantee."
            }

        classes = [d.get('class') for d in detections if 'class' in d]
        has_survivor = 'potential_survivor' in classes
        has_fire = 'fire' in classes
        has_smoke = 'smoke' in classes

        confidences = [float(d.get('conf', 0.0)) for d in detections if 'conf' in d]
        avg_conf = sum(confidences) / len(confidences) if confidences else 0.0
        conf_mod = int(round(avg_conf * 4))  # minor bounded refinement (0-4 pts)

        factors = []
        if has_survivor:
            factors.append("potential_survivor")
        if has_fire:
            factors.append("fire")
        if has_smoke:
            factors.append("smoke")

        risk_level = risk_data.get("risk_level", "").upper()

        # Deterministic Priority Logic:
        # 1. Potential Survivor + Fire (+ optional Smoke) -> P1 IMMEDIATE
        if has_survivor and has_fire and has_smoke:
            priority = "P1"
            label = "IMMEDIATE"
            base_score = 96
            score = min(100, max(85, base_score + conf_mod))
            reason = "Potential survivor detected with combined active fire and smoke hazards. Immediate response required."
            factors.append("critical_risk")

        elif has_survivor and has_fire:
            priority = "P1"
            label = "IMMEDIATE"
            base_score = 94
            score = min(100, max(85, base_score + conf_mod))
            reason = "Potential survivor detected with active fire hazard. Immediate response required."
            factors.append("critical_risk")

        # 2. Potential Survivor + Smoke (no fire) -> P2 HIGH
        elif has_survivor and has_smoke:
            priority = "P2"
            label = "HIGH"
            base_score = 78
            score = min(84, max(65, base_score + conf_mod))
            reason = "Potential survivor detected in smoke-affected area. Prompt response required."
            factors.append("high_risk")

        # 3. Fire only (no survivor) -> P2 HIGH
        elif has_fire:
            priority = "P2"
            label = "HIGH"
            base_score = 70
            score = min(84, max(65, base_score + conf_mod))
            reason = "Active fire hazard detected without a potential survivor."
            factors.append("high_risk")

        # 4. Potential Survivor without detected hazard -> P3 NORMAL
        elif has_survivor:
            priority = "P3"
            label = "NORMAL"
            base_score = 50
            score = min(64, max(35, base_score + conf_mod))
            reason = "Potential survivor detected without an identified active hazard."
            factors.append("medium_risk")

        # 5. Smoke only (no survivor, no fire) -> P3 NORMAL
        elif has_smoke:
            priority = "P3"
            label = "NORMAL"
            base_score = 40
            score = min(64, max(35, base_score + conf_mod))
            reason = "Smoke plume detected without confirmed combustion or survivor."
            factors.append("medium_risk")

        else:
            priority = "P4"
            label = "LOW"
            score = 10
            reason = "Detections present but no recognized disaster hazards or survivors."

        return {
            "priority": priority,
            "priority_label": label,
            "priority_score": int(score),
            "priority_reason": reason,
            "factors": factors,
            "triage_type": "prototype_rule_based",
            "disclaimer": "Prototype rule-based priority triage. Not an automated medical dispatch guarantee."
        }

    def prioritize_incident(self, incident: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate and attach priority to a single incident dictionary.
        Preserves original incident keys (id, class, conf, location, etc.).
        """
        inc = dict(incident)
        cls_name = inc.get('class', 'unknown')
        conf = float(inc.get('conf', 0.0))
        
        # Build synthetic detection representation for single incident
        dets = [{"class": cls_name, "conf": conf}]
        
        # Approximate single-incident priority evaluation
        p_eval = self.evaluate(dets)
        inc['priority'] = p_eval['priority']
        inc['priority_label'] = p_eval['priority_label']
        inc['priority_score'] = p_eval['priority_score']
        inc['priority_reason'] = p_eval['priority_reason']
        return inc

    def rank_incidents(self, incidents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Prioritize and rank a list of spatial incidents.
        Sorts descending by priority_score (and priority tier P1 > P2 > P3 > P4).
        Preserves original incident IDs and metadata.

        Args:
            incidents: List of incident dicts (e.g. from GeoTagger registry).

        Returns:
            list: Sorted list of prioritized incident dicts.
        """
        ranked = []
        for inc in incidents:
            if 'priority_score' not in inc or 'priority' not in inc:
                ranked.append(self.prioritize_incident(inc))
            else:
                ranked.append(dict(inc))

        tier_weights = {'P1': 4000, 'P2': 3000, 'P3': 2000, 'P4': 1000}

        def sort_key(item):
            t_weight = tier_weights.get(item.get('priority', 'P4'), 0)
            score = item.get('priority_score', 0)
            conf = item.get('conf', 0.0)
            return t_weight + score + conf

        ranked.sort(key=sort_key, reverse=True)
        return ranked
