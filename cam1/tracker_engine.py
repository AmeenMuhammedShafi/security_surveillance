"""
cam1_client/tracker_engine.py

Wraps YOLO + ByteTrack and normalises output into simple dicts.
Cam1 only cares about person bounding boxes with stable track IDs
so it can crop person regions for face recognition.
"""

from ultralytics import YOLO


CONF_THRESHOLD = 0.45
PERSON_CLASS   = 0        # COCO class 0 = person


class PersonTracker:
    def __init__(self, model_path: str = "yolov8n.pt", camera_index: int = 0):
        self.model = YOLO(model_path)

    def track(self, frame) -> list[dict]:
        """
        Run tracking on a single frame.

        Returns a list of dicts:
            {
                "track_id": int,
                "bbox":     [x1, y1, x2, y2],   # ints, pixel coords
                "conf":     float,
            }
        Only person detections with a valid track ID are returned.
        """
        results = self.model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            conf=CONF_THRESHOLD,
            classes=[PERSON_CLASS],
            verbose=False,
        )

        tracks = []
        for r in results:
            if r.boxes is None:
                continue
            for box in r.boxes:
                if box.id is None:
                    continue
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                tracks.append({
                    "track_id": int(box.id[0]),
                    "bbox":     [x1, y1, x2, y2],
                    "conf":     float(box.conf[0]),
                })
        return tracks
