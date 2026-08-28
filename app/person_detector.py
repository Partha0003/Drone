"""
ResQ-AI: Person Detection Module (Edge-AI Perception)
------------------------------------------------------
Uses a lightweight pretrained YOLO model (yolov8n.pt) running on CPU.
Only the COCO 'person' class (ID 0) is detected; all other classes are ignored.

IMPORTANT SEMANTIC DISTINCTION:
A positive detection indicates human presence detected by on-device AI.
It is labeled "potential_survivor" (NOT confirmed survivor), as AI computer
vision does not assert vital or medical status.
"""

import os
from ultralytics import YOLO

# Resolve default weights path relative to this file
DEFAULT_WEIGHTS = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "weights", "yolov8n.pt")
)


class PersonDetector:
    """
    Lightweight person detector configured for CPU inference.
    Maps COCO class 0 ('person') to 'potential_survivor'.
    """

    def __init__(self, weights=None, conf=0.25, imgsz=416):
        """
        Initialize the person detector.
        
        Args:
            weights: Path to yolov8n.pt weights file.
            conf: Internal pre-filter confidence for YOLO before centralized filtering.
            imgsz: Inference input image size (416 optimized for CPU, or 640).
        """
        if weights is None:
            weights = DEFAULT_WEIGHTS
            # Fallback to local yolov8n.pt in root if not in weights/
            if not os.path.exists(weights):
                root_weights = os.path.abspath(
                    os.path.join(os.path.dirname(__file__), "..", "yolov8n.pt")
                )
                if os.path.exists(root_weights):
                    weights = root_weights

        self.model = YOLO(weights)
        self.conf = conf
        self.imgsz = imgsz

    def detect(self, frame):
        """
        Run inference on a single frame (BGR numpy array from OpenCV).
        
        Returns:
            list of dicts in standardized format:
            [
                {
                    "class": "potential_survivor",
                    "conf": float (0.0 - 1.0),
                    "bbox": [x1, y1, x2, y2]
                },
                ...
            ]
        """
        # Strictly infer COCO class 0 (person) on CPU
        results = self.model(
            frame,
            classes=[0],       # ONLY person class, ignore all other COCO classes
            conf=self.conf,
            device='cpu',      # Explicit CPU inference
            imgsz=self.imgsz,  # Configurable size for CPU speed
            verbose=False
        )[0]

        detections = []
        for box in results.boxes:
            conf = float(box.conf[0])
            x1, y1, x2, y2 = map(int, box.xyxy[0])

            detections.append({
                "class": "potential_survivor",
                "conf": round(conf, 3),
                "bbox": [x1, y1, x2, y2]
            })

        return detections
