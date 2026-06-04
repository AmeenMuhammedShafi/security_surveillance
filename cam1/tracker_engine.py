from ultralytics import YOLO


class PersonTracker:
    def __init__(self):
        self.model = YOLO("yolov8n.pt")

    def track(self, frame):
        results = self.model.track(
            frame,
            persist=True,
            tracker="bytetrack.yaml",
            verbose=False
        )

        tracks = []

        for r in results:
            if r.boxes is None:
                continue

            for box in r.boxes:
                cls = int(box.cls[0])

                # only person class
                if cls != 0:
                    continue

                track_id = int(box.id[0]) if box.id is not None else -1
                x1, y1, x2, y2 = map(int, box.xyxy[0])

                tracks.append({
                    "track_id": track_id,
                    "bbox": (x1, y1, x2, y2)
                })

        return tracks