import cv2
import threading

from ultralytics import YOLO

from logic.rule_engine import RuleEngine

from shared_state import (
    get_authorized_count,
    get_room_count,
    increment_room_count,
    decrement_room_count,
    decrement_authorized_count,
    write_security_log
)

CONF_THRESHOLD = 0.5

model = YOLO("yolov8n.pt")

rule_engine = RuleEngine(
    violation_threshold=3.0,
    cooldown_time=10.0
)

frame = None
latest_results = None

lock = threading.Lock()

last_state = "NORMAL"

# ----------------------------------
# Gate Tracking
# ----------------------------------

track_sides = {}
counted_tracks = set()


def inference_worker():

    global frame
    global latest_results

    cap = cv2.VideoCapture(2)

    while True:

        ret, current_frame = cap.read()

        if not ret:
            continue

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


threading.Thread(
    target=inference_worker,
    daemon=True
).start()


while True:

    if frame is None or latest_results is None:
        continue

    with lock:
        curr_frame = frame.copy()
        results = latest_results

    frame_height, frame_width = curr_frame.shape[:2]

    # Vertical gate line
    gate_x = frame_width // 2

    # ------------------------------
    # Entry / Exit Detection
    # ------------------------------

    for r in results:

        if r.boxes is None:
            continue

        for box in r.boxes:

            if (
                int(box.cls[0]) != 0
                or box.id is None
            ):
                continue

            track_id = int(box.id[0])

            x1, y1, x2, y2 = map(
                int,
                box.xyxy[0]
            )

            cx = (x1 + x2) // 2

            current_side = (
                "LEFT"
                if cx < gate_x
                else "RIGHT"
            )

            previous_side = track_sides.get(
                track_id,
                current_side
            )

            # -------------------
            # ENTRY
            # LEFT -> RIGHT
            # -------------------

            if (
                previous_side == "LEFT"
                and current_side == "RIGHT"
                and track_id not in counted_tracks
            ):

                increment_room_count()

                counted_tracks.add(
                    track_id
                )

                write_security_log(
                    f"CAM2 | ENTRY_DETECTED | "
                    f"TrackID:{track_id}"
                )

            # -------------------
            # EXIT
            # RIGHT -> LEFT
            # -------------------

            elif (
                previous_side == "RIGHT"
                and current_side == "LEFT"
                and track_id in counted_tracks
            ):

                decrement_room_count()

                decrement_authorized_count()

                counted_tracks.remove(
                    track_id
                )

                write_security_log(
                    f"CAM2 | EXIT_DETECTED | "
                    f"TrackID:{track_id}"
                )

            track_sides[track_id] = (
                current_side
            )

            cv2.rectangle(
                curr_frame,
                (x1, y1),
                (x2, y2),
                (0, 255, 0),
                2
            )

            cv2.putText(
                curr_frame,
                f"ID:{track_id}",
                (x1, y1 - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (0, 255, 0),
                2
            )

    # ------------------------------
    # Cleanup stale tracks
    # ------------------------------

    active_track_ids = set()

    for r in results:

        if r.boxes is None:
            continue

        for box in r.boxes:

            if (
                int(box.cls[0]) == 0
                and box.id is not None
            ):
                active_track_ids.add(
                    int(box.id[0])
                )

    stale_tracks = (
        set(track_sides.keys())
        - active_track_ids
    )

    for tid in stale_tracks:
        track_sides.pop(
            tid,
            None
        )

    # ------------------------------
    # Counts
    # ------------------------------

    room_count = get_room_count()

    auth_count = get_authorized_count()

    # ------------------------------
    # Tailgating Rule
    # ------------------------------

    if room_count > auth_count:

        state = "TAILGATING_ALERT"

    else:

        state = rule_engine.update(
            room_count
        )

    if state != last_state:

        write_security_log(
            f"CAM2 | STATE_CHANGE | "
            f"{last_state} -> {state} | "
            f"RoomCount:{room_count} | "
            f"Authorized:{auth_count}"
        )

        if state == "TAILGATING_ALERT":

            write_security_log(
                f"CAM2 | SECURITY_VIOLATION | "
                f"Tailgating detected | "
                f"RoomCount:{room_count} | "
                f"Authorized:{auth_count}"
            )

        last_state = state

    # ------------------------------
    # UI
    # ------------------------------

    cv2.line(
        curr_frame,
        (gate_x, 0),
        (gate_x, frame_height),
        (0, 255, 255),
        2
    )

    cv2.putText(
        curr_frame,
        "OUTSIDE",
        (50, 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (255, 255, 0),
        2
    )

    cv2.putText(
        curr_frame,
        "INSIDE",
        (gate_x + 50, 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (255, 255, 0),
        2
    )

    cv2.putText(
        curr_frame,
        f"AUTH: {auth_count}",
        (20, 100),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (255, 255, 0),
        2
    )

    cv2.putText(
        curr_frame,
        f"ROOM: {room_count}",
        (20, 150),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (255, 255, 0),
        2
    )

    cv2.putText(
        curr_frame,
        f"STATE: {state}",
        (20, 200),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (0, 0, 255),
        2
    )

    cv2.imshow(
        "CAM2 - Surveillance System",
        curr_frame
    )

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()