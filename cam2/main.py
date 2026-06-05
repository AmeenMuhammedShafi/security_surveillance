import cv2
import threading
import time

from ultralytics import YOLO

from cam2.logic.rule_engine import RuleEngine
from cam2.logic.stability_filter import StabilityFilter

from shared_state import (
    get_authorized_count,
    set_room_count,
    write_security_log,
    decrement_authorized_count_by
)

# -----------------------------
# INIT
# -----------------------------

print("[CAM2] Booting system...")

CONF_THRESHOLD = 0.5

class AppState:
    def __init__(self):
        self.last_room_count = 0
        self.drop_timer = None
        self.pending_drop = 0

DROP_THRESHOLD_SECONDS = 2.0

state_manager = AppState()

print("[CAM2] Loading YOLO model...")
model = YOLO("yolov8n.pt")
print("[CAM2] YOLO model loaded.")

print("[CAM2] Initializing Stability Filter...")
stability_filter = StabilityFilter(
    stable_time_threshold=2.0,
    lost_time_threshold=1.0,
    buffer_size=10
)

print("[CAM2] Initializing Rule Engine...")
rule_engine = RuleEngine(
    violation_threshold=3.0,
    cooldown_time=10.0
)

frame = None
latest_results = None
lock = threading.Lock()

last_state = "NORMAL"

print("[CAM2] Initialization complete. Starting threads...")

# -----------------------------
# CAMERA THREAD
# -----------------------------

def inference_worker():
    global frame, latest_results

    print("[CAM2][THREAD] Starting camera thread...")

    cap = cv2.VideoCapture(0)

    if not cap.isOpened():
        print("[CAM2][ERROR] Camera not accessible!")
        return

    print("[CAM2][THREAD] Camera opened successfully.")

    frame_count = 0

    while True:
        ret, current_frame = cap.read()

        if not ret:
            print("[CAM2][WARN] Frame read failed.")
            continue

        frame_count += 1

        if frame_count % 30 == 0:
            print(f"[CAM2][THREAD] Frames processed: {frame_count}")

        results = model.track(
            current_frame,
            persist=True,
            tracker="bytetrack.yaml",
            conf=CONF_THRESHOLD,
            verbose=False
        )

        with lock:
            frame = current_frame
            latest_results = results

        print(f"[CAM2][INFER] Frame updated | Detections batches: {len(results) if results else 0}")


threading.Thread(target=inference_worker, daemon=True).start()

# -----------------------------
# MAIN LOOP
# -----------------------------

print("[CAM2] Entering main loop...")

while True:

    if frame is None or latest_results is None:
        print("[CAM2][MAIN] Waiting for frames...")
        time.sleep(0.5)
        continue

    with lock:
        curr_frame = frame.copy()
        results = latest_results

    frame_height, frame_width = curr_frame.shape[:2]

    active_track_ids = set()

    # -----------------------------
    # DETECTIONS
    # -----------------------------
    for r in results:
        if r.boxes is None:
            continue

        for box in r.boxes:

            if int(box.cls[0]) != 0 or box.id is None:
                continue

            track_id = int(box.id[0])
            active_track_ids.add(track_id)

            x1, y1, x2, y2 = map(int, box.xyxy[0])

            cv2.rectangle(curr_frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

            cv2.putText(
                curr_frame,
                f"ID:{track_id}",
                (x1, y1 - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2
            )

    print(f"[CAM2][TRACK] Active IDs: {active_track_ids}")

    # -----------------------------
    # STABILITY FILTER
    # -----------------------------
    stability_filter.update(active_track_ids)
    room_count = stability_filter.get_count()
    auth_count = get_authorized_count()

    print(f"[CAM2][STATE] RoomCount={room_count} | AuthCount={auth_count}")

    # -----------------------------
    # DROP LOGIC
    # -----------------------------
    diff = state_manager.last_room_count - room_count

    print(f"[CAM2][DROP] Diff={diff} | Last={state_manager.last_room_count}")

    if diff > 0:
        if state_manager.drop_timer is None:
            state_manager.drop_timer = time.time()
            state_manager.pending_drop = diff
            print(f"[CAM2][DROP] Drop detected. Starting timer. Pending={diff}")

        elif time.time() - state_manager.drop_timer >= DROP_THRESHOLD_SECONDS:
            print("[CAM2][DROP] Drop stabilized. Applying update.")

            set_room_count(room_count)
            decrement_authorized_count_by(state_manager.pending_drop)

            print(f"[CAM2][DROP] Applied room_count={room_count}, decremented={state_manager.pending_drop}")

            state_manager.pending_drop = 0
            state_manager.last_room_count = room_count
            state_manager.drop_timer = None

    else:
        set_room_count(room_count)
        state_manager.drop_timer = None
        state_manager.pending_drop = 0
        state_manager.last_room_count = room_count

    # -----------------------------
    # STATE ENGINE
    # -----------------------------
    if room_count > auth_count:
        state = "TAILGATING_ALERT"
    else:
        state = rule_engine.update(room_count)

    if state != last_state:

        print(f"[CAM2][STATE CHANGE] {last_state} -> {state}")

        write_security_log(
            f"CAM2 | STATE_CHANGE | "
            f"{last_state} -> {state} | "
            f"RoomCount:{room_count} | "
            f"Authorized:{auth_count}"
        )

        if state == "TAILGATING_ALERT":
            print("[CAM2][SECURITY] Tailgating detected!")
            write_security_log(
                f"CAM2 | SECURITY_VIOLATION | "
                f"Tailgating detected | "
                f"RoomCount:{room_count} | "
                f"Authorized:{auth_count}"
            )

        last_state = state

    # -----------------------------
    # UI OVERLAY
    # -----------------------------
    cv2.putText(curr_frame, f"ROOM: {room_count}", (20, 100),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)

    cv2.putText(curr_frame, f"AUTH: {auth_count}", (20, 150),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)

    cv2.putText(curr_frame, f"STATE: {state}", (20, 200),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)

    cv2.imshow("CAM2 - Stability Occupancy System", curr_frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("[CAM2] Shutdown signal received.")
        break

cv2.destroyAllWindows()
print("[CAM2] System stopped cleanly.")