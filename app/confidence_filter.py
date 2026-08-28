"""
ResQ-AI: Centralized Confidence Filter Module
---------------------------------------------
Provides a single source of truth for confidence filtering across all detection
streams (Person / Fire / Smoke).

Any detection with confidence below CONFIDENCE_THRESHOLD is rejected.
"""

# Centralized default confidence threshold (50%)
DEFAULT_CONFIDENCE_THRESHOLD = 0.50


def filter_detections(detections, threshold=DEFAULT_CONFIDENCE_THRESHOLD):
    """
    Filter a list of detections based on a confidence threshold.

    Args:
        detections (list): List of detection dictionaries, each containing at least
                           'conf' (float) and 'class' (str).
        threshold (float): Minimum confidence required (default: 0.50).

    Returns:
        tuple: (accepted_detections, rejected_detections)
            - accepted_detections: list of dicts with conf >= threshold
            - rejected_detections: list of dicts with conf < threshold
    """
    accepted = []
    rejected = []

    for d in detections:
        conf = d.get('conf', 0.0)
        if conf >= threshold:
            accepted.append(d)
        else:
            rejected.append(d)

    return accepted, rejected
