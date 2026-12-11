"""Module A: Visual Perception Engine (YOLO + OpenCV with graceful fallback)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional, Sequence, Tuple

from app.models.schemas import DetectedEntity

EntityLabel = Literal["enemy", "teammate", "loot", "objective", "obstacle", "cover"]

# Default mapping from COCO / custom simulator YOLO class names to APEX labels
DEFAULT_CLASS_MAP: Dict[str, EntityLabel] = {
    "person": "enemy",
    "enemy": "enemy",
    "teammate": "teammate",
    "ally": "teammate",
    "medkit": "loot",
    "ammo": "loot",
    "backpack": "loot",
    "loot": "loot",
    "flag": "objective",
    "objective": "objective",
    "crate": "cover",
    "wall": "obstacle",
    "obstacle": "obstacle",
    "cover": "cover",
}

DEFAULT_OBJECT_HEIGHTS_M: Dict[EntityLabel, float] = {
    "enemy": 1.75,
    "teammate": 1.75,
    "loot": 0.45,
    "objective": 2.0,
    "obstacle": 2.0,
    "cover": 1.2,
}


@dataclass(frozen=True)
class BoundingBoxDetection:
    """Normalized or pixel-space bounding box prior to distance estimation."""

    class_name: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float
    entity_id: Optional[str] = None


@dataclass(frozen=True)
class PerceptionOutput:
    """Structured output from Visual Perception for Game State & Navigation."""

    entities: List[DetectedEntity] = field(default_factory=list)
    left_clear: bool = True
    center_clear: bool = True
    right_clear: bool = True
    backend_used: str = "heuristic"


class VisualPerceptionEngine:
    """Recognizes characters, objects, and obstacles using YOLO + OpenCV when available."""

    def __init__(
        self,
        model_path: Optional[str] = None,
        conf_threshold: float = 0.45,
        focal_length_px: float = 520.0,
        frame_width: int = 640,
        frame_height: int = 480,
    ) -> None:
        self.conf_threshold = conf_threshold
        self.focal_length_px = focal_length_px
        self.frame_width = frame_width
        self.frame_height = frame_height
        self._yolo_model: Any = None
        self._cv2: Any = None
        self._np: Any = None
        self._load_backends(model_path)

    def _load_backends(self, model_path: Optional[str]) -> None:
        try:
            import cv2  # type: ignore
            import numpy as np  # type: ignore

            self._cv2 = cv2
            self._np = np.ndarray
        except ImportError:
            self._cv2 = None
            self._np = None

        if model_path:
            try:
                from ultralytics import YOLO  # type: ignore

                self._yolo_model = YOLO(model_path)
            except ImportError:
                self._yolo_model = None

    @property
    def has_opencv(self) -> bool:
        return self._cv2 is not None

    @property
    def has_yolo(self) -> bool:
        return self._yolo_model is not None

    def map_label(self, raw_class_name: str) -> EntityLabel:
        return DEFAULT_CLASS_MAP.get(raw_class_name.strip().lower(), "obstacle")

    def estimate_distance_m(self, label: EntityLabel, box_height_px: float) -> float:
        if box_height_px <= 1.0:
            return 100.0
        ref_height = DEFAULT_OBJECT_HEIGHTS_M.get(label, 1.5)
        dist = (ref_height * self.focal_length_px) / box_height_px
        return round(max(0.5, min(250.0, dist)), 2)

    def process_detections(
        self,
        boxes: Sequence[BoundingBoxDetection],
        frame_width: Optional[int] = None,
    ) -> PerceptionOutput:
        """Convert raw bounding boxes into APEX DetectedEntity objects + sector clearance."""
        width = float(frame_width or self.frame_width)
        entities: List[DetectedEntity] = []
        left_blocked = False
        center_blocked = False
        right_blocked = False

        for idx, box in enumerate(boxes):
            if box.confidence < self.conf_threshold:
                continue
            label = self.map_label(box.class_name)
            box_h = max(1.0, box.y2 - box.y1)
            dist = self.estimate_distance_m(label, box_h)
            eid = box.entity_id or f"{label}-{idx}"

            entities.append(
                DetectedEntity(
                    entity_id=eid,
                    label=label,
                    confidence=round(min(1.0, max(0.0, box.confidence)), 3),
                    distance_m=dist,
                )
            )

            # Check close-range obstacle/cover blockage across left / center / right thirds
            if label in ("obstacle", "cover") and dist <= 6.0:
                cx = (box.x1 + box.x2) / 2.0
                if cx < width / 3.0:
                    left_blocked = True
                elif cx < (2.0 * width) / 3.0:
                    center_blocked = True
                else:
                    right_blocked = True

        return PerceptionOutput(
            entities=entities,
            left_clear=not left_blocked,
            center_clear=not center_blocked,
            right_clear=not right_blocked,
            backend_used="yolo+opencv" if self.has_yolo else ("opencv" if self.has_opencv else "heuristic"),
        )

    def process_encoded_frame(self, image_bytes: bytes) -> PerceptionOutput:
        """Decode an encoded image frame (JPEG/PNG) and run YOLO/OpenCV inference if available."""
        if not self.has_opencv or not image_bytes:
            return PerceptionOutput(backend_used="heuristic")

        import numpy as np  # type: ignore

        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        frame = self._cv2.imdecode(arr, self._cv2.IMREAD_COLOR)
        if frame is None:
            return PerceptionOutput(backend_used="opencv-decode-failed")

        h, w = frame.shape[:2]
        if self.has_yolo:
            results = self._yolo_model.predict(frame, verbose=False)
            boxes: List[BoundingBoxDetection] = []
            for res in results:
                names = getattr(res, "names", {})
                for b in getattr(res, "boxes", []):
                    cls_id = int(b.cls[0])
                    conf = float(b.conf[0])
                    x1, y1, x2, y2 = [float(v) for v in b.xyxy[0].tolist()]
                    boxes.append(
                        BoundingBoxDetection(
                            class_name=names.get(cls_id, "obstacle"),
                            confidence=conf,
                            x1=x1,
                            y1=y1,
                            x2=x2,
                            y2=y2,
                        )
                    )
            return self.process_detections(boxes, frame_width=w)

        return PerceptionOutput(backend_used="opencv")
