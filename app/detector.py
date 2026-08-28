"""
ResQ-AI: Unified Disaster Perception Pipeline
---------------------------------------------
Combines two specialized YOLO models for Edge-AI disaster response:
1. Fire/Smoke Detector (weights/best.pt)
2. Person Detector / Potential Survivor (weights/yolov8n.pt)

All detections are passed through a centralized confidence filter before
being visualized with distinct bounding boxes and output to the dashboard.
"""

import os
import cv2
from ultralytics import YOLO

try:
    from .confidence_filter import DEFAULT_CONFIDENCE_THRESHOLD, filter_detections
    from .person_detector import PersonDetector
except ImportError:
    from confidence_filter import DEFAULT_CONFIDENCE_THRESHOLD, filter_detections
    from person_detector import PersonDetector


# Default fire weights path resolved relative to this module
DEFAULT_FIRE_WEIGHTS = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "weights", "best.pt")
)

# Class mappings & display configurations
FIRE_CLASS_NAMES = {0: 'smoke', 1: 'fire'}

DISPLAY_NAMES = {
    'potential_survivor': 'POTENTIAL SURVIVOR',
    'fire': 'FIRE',
    'smoke': 'SMOKE'
}

# Colors in BGR format for OpenCV
BOX_COLORS = {
    'potential_survivor': (0, 204, 102),   # Vibrant Emerald Green (Rescue)
    'fire':               (30, 80, 255),   # Red / Bright Orange (Hazard)
    'smoke':              (160, 160, 160), # Smoke Gray (Atmospheric Hazard)
}


class FireDetector:
    """
    Dedicated Fire & Smoke perception module using custom-trained YOLOv8.
    Enforces CPU execution and standardizes detection outputs.
    """

    def __init__(self, weights=None, conf=0.25, imgsz=416):
        if weights is None:
            weights = DEFAULT_FIRE_WEIGHTS
            if not os.path.exists(weights):
                # Fallback to current working directory weights
                alt = os.path.join("weights", "best.pt")
                if os.path.exists(alt):
                    weights = alt

        self.model = YOLO(weights)
        self.conf = conf
        self.imgsz = imgsz

    def detect(self, frame):
        """
        Run inference on frame using CPU, returning standardized raw detections.
        """
        results = self.model(
            frame,
            conf=self.conf,
            device='cpu',
            imgsz=self.imgsz,
            verbose=False
        )[0]

        detections = []
        for box in results.boxes:
            cls_id = int(box.cls[0])
            conf = float(box.conf[0])
            name = FIRE_CLASS_NAMES.get(cls_id, 'unknown')
            x1, y1, x2, y2 = map(int, box.xyxy[0])

            detections.append({
                'class': name,
                'conf': round(conf, 3),
                'bbox': [x1, y1, x2, y2]
            })

        return detections

    def predict(self, frame):
        """
        Legacy compatibility method: runs fire detection and annotates frame.
        """
        raw_dets = self.detect(frame)
        for d in raw_dets:
            x1, y1, x2, y2 = d['bbox']
            name = d['class']
            conf = d['conf']
            color = BOX_COLORS.get(name, (255, 255, 255))

            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            label = f"{name.upper()}  {conf:.0%}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
            y_label = max(0, y1 - th - 10)
            cv2.rectangle(frame, (x1, y_label), (x1 + tw + 10, y1), color, -1)
            cv2.putText(frame, label, (x1 + 5, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

        return frame, raw_dets


class UnifiedDetector:
    """
    Unified disaster perception pipeline combining:
    - Person Detection (Potential Survivor)
    - Fire & Smoke Detection
    - Centralized Confidence Filtering
    """

    def __init__(
        self,
        fire_weights=None,
        person_weights=None,
        conf_threshold=DEFAULT_CONFIDENCE_THRESHOLD,
        imgsz=416
    ):
        """
        Initialize both models once to avoid repeated loading overhead on CPU.
        """
        self.conf_threshold = conf_threshold
        self.imgsz = imgsz

        # Initialize both single-instance models
        self.fire_detector = FireDetector(
            weights=fire_weights,
            conf=0.20,  # low pre-filter to allow centralized filter full control
            imgsz=imgsz
        )
        self.person_detector = PersonDetector(
            weights=person_weights,
            conf=0.20,
            imgsz=imgsz
        )

    def predict(self, frame, threshold=None):
        """
        Run both models on the input frame, combine detections, apply centralized
        confidence filtering, and draw bounding boxes for accepted detections.

        Args:
            frame: OpenCV BGR image numpy array.
            threshold: Optional override for confidence filter threshold.

        Returns:
            tuple: (annotated_frame, accepted_detections)
        """
        if threshold is None:
            threshold = self.conf_threshold

        # Step 1: Run inference on both models
        fire_smoke_dets = self.fire_detector.detect(frame)
        person_dets = self.person_detector.detect(frame)

        # Step 2: Combine raw detections
        combined_raw = fire_smoke_dets + person_dets

        # Step 3: Centralized Confidence Filter (reject < threshold)
        accepted_dets, _ = filter_detections(combined_raw, threshold=threshold)

        # Step 4: Draw bounding boxes ONLY for accepted detections
        annotated_frame = frame.copy()
        for det in accepted_dets:
            x1, y1, x2, y2 = det['bbox']
            cls_name = det['class']
            conf = det['conf']
            color = BOX_COLORS.get(cls_name, (255, 255, 255))
            disp_name = DISPLAY_NAMES.get(cls_name, cls_name.upper())

            # Draw outer bounding box
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)

            # Label text & background box
            label = f"{disp_name}  {conf:.0%}"
            (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)

            y_top = max(0, y1 - th - 10)
            cv2.rectangle(annotated_frame, (x1, y_top), (x1 + tw + 10, y1), color, -1)
            cv2.putText(
                annotated_frame,
                label,
                (x1 + 5, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
                cv2.LINE_AA
            )

        return annotated_frame, accepted_dets
