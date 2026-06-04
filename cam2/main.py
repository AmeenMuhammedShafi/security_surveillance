import cv2
import threading
from ultralytics import YOLO
from logic.stability_filter import StabilityFilter
from logic.rule_engine import RuleEngine

# -------------------------
# CONFIG & STATE
# -------------------------
CONF_THRESHOLD = 0.5
model = YOLO("yolov8n.pt")
tracker = StabilityFilter(stable_time_threshold=2.0, lost_time_threshold=1.0)
rule_engine = RuleEngine(violation_threshold=3.0, cooldown_time=10.0)

# Shared variables
frame = None
latest_results = None
lock = threading.Lock()

def inference_worker():
    global frame, latest_results
    cap = cv2.VideoCapture(0)
    while True:
        ret, current_frame = cap.read()
        if not ret: continue
        
        # Run inference
        results = model.track(current_frame, persist=True, tracker="bytetrack.yaml", 
                              conf=CONF_THRESHOLD, verbose=False)
        
        with lock:
            frame = current_frame
            latest_results = results

# Start background inference
threading.Thread(target=inference_worker, daemon=True).start()

# -------------------------
# MAIN LOOP (UI & LOGIC)
# -------------------------
while True:
    if frame is None or latest_results is None:
        continue

    # Copy shared data
    with lock:
        curr_frame = frame.copy()
        results = latest_results

    # Extract IDs
    track_ids = []
    for r in results:
        for box in r.boxes:
            if int(box.cls[0]) == 0 and box.id is not None:
                track_ids.append(int(box.id[0]))

    # Logic
    tracker.update(track_ids)
    state = rule_engine.update(tracker.get_count())

    # Rendering (Simplified)
    for r in results:
        for box in r.boxes:
            if int(box.cls[0]) == 0 and box.id is not None:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                tid = int(box.id[0]) if box.id is not None else -1
                cv2.rectangle(curr_frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(curr_frame, f"ID: {tid}", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
                
    cv2.putText(curr_frame, f"STATE: {state}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
    cv2.imshow("CAM2 - Surveillance System", curr_frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()