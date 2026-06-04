import cv2
import threading
from ultralytics import YOLO
from logic.stability_filter import StabilityFilter
from logic.rule_engine import RuleEngine
from shared_state import get_authorized_count

CONF_THRESHOLD = 0.5
model = YOLO("yolov8n.pt")
tracker = StabilityFilter(stable_time_threshold=2.0, lost_time_threshold=1.0)
rule_engine = RuleEngine(violation_threshold=3.0, cooldown_time=10.0)

frame = None
latest_results = None
lock = threading.Lock()

def inference_worker():
    global frame, latest_results
    cap = cv2.VideoCapture(0)
    while True:
        ret, current_frame = cap.read()
        if not ret: continue
        results = model.track(current_frame, persist=True, tracker="bytetrack.yaml", conf=CONF_THRESHOLD, verbose=False)
        with lock:
            frame = current_frame
            latest_results = results

threading.Thread(target=inference_worker, daemon=True).start()

while True:
    if frame is None or latest_results is None: continue
    with lock:
        curr_frame = frame.copy()
        results = latest_results

    track_ids = [int(box.id[0]) for r in results for box in r.boxes if int(box.cls[0]) == 0 and box.id is not None]
    tracker.update(track_ids)
    
    stable_count = tracker.get_count()
    auth_count = get_authorized_count()
    
    # Tailgating Logic: If more people inside than authorized
    if stable_count > auth_count:
        state = "TAILGATING_ALERT"
    else:
        state = rule_engine.update(stable_count)

    # Rendering
    for r in results:
        for box in r.boxes:
            if int(box.cls[0]) == 0 and box.id is not None:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                cv2.rectangle(curr_frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                
    cv2.putText(curr_frame, f"AUTH: {auth_count} | ROOM: {stable_count}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
    cv2.putText(curr_frame, f"STATE: {state}", (20, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    cv2.imshow("CAM2 - Surveillance System", curr_frame)

    if cv2.waitKey(1) & 0xFF == ord('q'): break
cv2.destroyAllWindows()