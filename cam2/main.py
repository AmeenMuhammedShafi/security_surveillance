"""
cam2_client/main.py — Room Occupancy Camera

Responsibilities:
  1. Count persons in the room via YOLO + ByteTrack + StabilityFilter.
  2. POST count to /occupancy/update on change or heartbeat.
  3. POST JPEG frames to /stream/push/cam2 for frontend display.

All logic (drop timer, state transitions, alerts) lives in the backend.
This client counts and reports. Nothing else.
"""

import cv2
import threading
import time
import base64
import requests

import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ultralytics import YOLO
from stability_filter import StabilityFilter
from backend.camera_manager import CameraManager

camera_manager = CameraManager()
BACKEND_URL    = "http://localhost:6676"
CONF_THRESHOLD = 0.5
SEND_INTERVAL  = 1.0    # heartbeat: push count to backend every 1 s minimum
STREAM_INTERVAL = 0.1   # push frame every ~100 ms (10 fps to frontend)
CAMERA_INDEX   = camera_manager.get("iriun")


# ─── model + filter ───────────────────────────────────────────────────────────

print("[CAM2] Loading YOLO...")
model = YOLO("yolov8n.pt")
print("[CAM2] Ready.")

stability_filter = StabilityFilter(
    stable_time_threshold=2.0,
    lost_time_threshold=1.0,
    buffer_size=10,
)

# ─── shared frame state ───────────────────────────────────────────────────────

_frame   = None
_results = None
_lock    = threading.Lock()


def _inference_worker():
    global _frame, _results
    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print("[CAM2][ERROR] Camera not accessible!")
        return
    while True:
        ret, f = cap.read()
        if not ret:
            time.sleep(0.05)
            continue
        results = model.track(
            f, persist=True, tracker="bytetrack.yaml",
            conf=CONF_THRESHOLD, classes=[0], verbose=False,
        )
        with _lock:
            _frame   = f
            _results = results


threading.Thread(target=_inference_worker, daemon=True).start()


# ─── push helpers ─────────────────────────────────────────────────────────────

_last_sent_count  = -1
_last_send_time   = 0.0
_last_stream_push = 0.0


def _send_occupancy(count: int):
    global _last_sent_count, _last_send_time
    try:
        requests.post(
            f"{BACKEND_URL}/occupancy/update",
            json={"count": count},
            timeout=2,
        )
        _last_sent_count = count
        _last_send_time  = time.time()
    except Exception as e:
        print(f"[CAM2][WARN] {e}")


def _push_frame(frame):
    global _last_stream_push
    now = time.time()
    if now - _last_stream_push < STREAM_INTERVAL:
        return
    _last_stream_push = now
    try:
        _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
        b64 = base64.b64encode(buf).decode()
        requests.post(
            f"{BACKEND_URL}/stream/push/cam2",
            json={"frame": b64},
            timeout=1,
        )
    except Exception:
        pass


# ─── main loop ────────────────────────────────────────────────────────────────

print("[CAM2] Entering main loop. Press Q to quit.")

while True:
    with _lock:
        if _frame is None:
            time.sleep(0.1)
            continue
        frame   = _frame.copy()
        results = _results

    # Draw detections and collect active IDs
    active_ids = set()
    for r in results:
        if r.boxes is None:
            continue
        for box in r.boxes:
            if box.id is None:
                continue
            tid = int(box.id[0])
            active_ids.add(tid)
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.putText(frame, f"ID:{tid}", (x1, y1 - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)

    stability_filter.update(active_ids)
    room_count = stability_filter.get_count()

    now = time.time()
    if room_count != _last_sent_count or (now - _last_send_time) >= SEND_INTERVAL:
        _send_occupancy(room_count)

    # Overlay
    cv2.putText(frame, f"CAM2 - OCCUPANCY: {room_count}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 0), 2)

    _push_frame(frame)
    cv2.imshow("CAM2 — Occupancy", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cv2.destroyAllWindows()
print("[CAM2] Stopped.")
