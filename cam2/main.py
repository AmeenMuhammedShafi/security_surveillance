from ultralytics import YOLO
import cv2

from logic.stability_filter import StabilityFilter
from logic.rule_engine import RuleEngine

# -------------------------
# CONFIG
# -------------------------
CONF_THRESHOLD = 0.5
STABLE_TIME = 2.0
LOST_TIME = 1.0

# -------------------------
# INIT MODELS
# -------------------------
model = YOLO("yolov8n.pt")
cap = cv2.VideoCapture(0)

tracker = StabilityFilter(
    stable_time_threshold=STABLE_TIME,
    lost_time_threshold=LOST_TIME
)

rule_engine = RuleEngine(
    violation_threshold=3.0,
    cooldown_time=10.0
)

# -------------------------
# LOOP
# -------------------------
while True:
    ret, frame = cap.read()
    if not ret:
        break

    results = model.track(
        frame,
        persist=True,
        tracker="bytetrack.yaml",
        conf=CONF_THRESHOLD,
        verbose=False
    )

    track_ids = []
    people_boxes = []

    for r in results:
        boxes = r.boxes
        if boxes is None:
            continue

        for box in boxes:
            cls_id = int(box.cls[0])

            if cls_id != 0:
                continue

            x1, y1, x2, y2 = map(int, box.xyxy[0])

            track_id = -1
            if box.id is not None:
                track_id = int(box.id[0])
                track_ids.append(track_id)

            people_boxes.append((x1, y1, x2, y2, track_id))

    # -------------------------
    # STABILITY FILTER
    # -------------------------
    tracker.update(track_ids)
    stable_count = tracker.get_count()

    # -------------------------
    # RULE ENGINE
    # -------------------------
    state = rule_engine.update(stable_count)

    # -------------------------
    # VISUAL STATE COLOR
    # -------------------------
    if state == "OK":
        color = (0, 255, 0)

    elif state == "VIOLATION_PENDING":
        color = (0, 255, 255)

    elif state == "VIOLATION_ALERT":
        color = (0, 0, 255)

    elif state == "COOLDOWN":
        color = (255, 0, 0)

    # -------------------------
    # DRAW
    # -------------------------
    for x1, y1, x2, y2, tid in people_boxes:
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(
            frame,
            f"ID:{tid}",
            (x1, y1 - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            color,
            2
        )

    cv2.putText(
        frame,
        f"Stable: {stable_count}",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        color,
        2
    )

    cv2.putText(
        frame,
        f"STATE: {state}",
        (20, 80),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        color,
        2
    )

    cv2.imshow("CAM2 - Surveillance System", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()