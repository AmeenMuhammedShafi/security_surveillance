"""
cam1_client/main.py — Entry Authentication Camera

Responsibilities:
  1. Track persons entering via YOLO + ByteTrack.
  2. Recognise face → match against backend enrollment DB.
  3. POST /auth/entry once per unique emp_id per run session.
  4. POST JPEG frames to /stream/push/cam1 for frontend display.

Does NOT manage any state. Does NOT decrement anything. Ever.
"""

import cv2
import time
import base64
import numpy as np
import requests

import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from typing import Optional

from tracker_engine  import PersonTracker
from face_engine     import FaceEngine
from identity_memory import IdentityMemory
from backend.camera_manager import CameraManager


camera_manager = CameraManager()
BACKEND_URL          = "http://localhost:6676"
RECOGNITION_INTERVAL = 1.0
STREAM_INTERVAL      = 0.1    
CAMERA_INDEX         = camera_manager.get("laptop")


# ─── recogniser ───────────────────────────────────────────────────────────────

class BackendRecognizer:
    SIMILARITY_THRESHOLD = 0.45
    REFRESH_INTERVAL     = 60.0

    def __init__(self):
        self._known: list = []
        self._last_refresh = 0.0
        self._refresh()

    def _refresh(self):
        try:
            r   = requests.get(f"{BACKEND_URL}/enrollment/list", timeout=3)
            ids = [e["emp_id"] for e in r.json()]
            records = []
            for emp_id in ids:
                er = requests.get(f"{BACKEND_URL}/enrollment/{emp_id}/embeddings", timeout=3)
                if er.ok:
                    d = er.json()
                    if d["embeddings"]:
                        records.append(d)
            self._known = records
            self._last_refresh = time.time()
            print(f"[CAM1] Loaded {len(self._known)} enrolled persons.")
        except Exception as e:
            print(f"[CAM1][WARN] Embedding refresh failed: {e}")

    def _maybe_refresh(self):
        if time.time() - self._last_refresh > self.REFRESH_INTERVAL:
            self._refresh()

    @staticmethod
    def _cosine(a, b) -> float:
        a, b = np.array(a), np.array(b)
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))

    def match(self, embedding) -> tuple[Optional[str], float]:
        self._maybe_refresh()
        best_score, best_id = -1.0, None
        for rec in self._known:
            for stored in rec["embeddings"]:
                s = self._cosine(embedding, stored)
                if s > best_score:
                    best_score, best_id = s, rec["emp_id"]
        if best_score >= self.SIMILARITY_THRESHOLD:
            return best_id, best_score
        return None, best_score

    def name_for(self, emp_id: str) -> str:
        for rec in self._known:
            if rec["emp_id"] == emp_id:
                return rec.get("name", emp_id)
        return emp_id


# ─── main system ──────────────────────────────────────────────────────────────

class AuthenticationSystem:
    def __init__(self):
        self.tracker    = PersonTracker()
        self.face_engine = FaceEngine()
        self.recognizer  = BackendRecognizer()
        self.memory      = IdentityMemory()

        self.last_recognition: dict[int, float] = {}
        self.notified_emp_ids: set[str]         = set()
        self.last_stream_push = 0.0

    def _post_entry(self, emp_id: str, name: str, confidence: float):
        #if emp_id in self.notified_emp_ids:
        #    return
        try:
            r = requests.post(
                f"{BACKEND_URL}/auth/entry",
                json={"emp_id": emp_id, "name": name, "confidence": confidence},
                timeout=2,
            )
            if r.ok:
                self.notified_emp_ids.add(emp_id)
                print(f"[CAM1] AUTH_ENTRY → {emp_id} ({name})")
        except Exception as e:
            print(f"[CAM1][WARN] /auth/entry failed: {e}")

    def _push_frame(self, frame):
        now = time.time()
        if now - self.last_stream_push < STREAM_INTERVAL:
            return
        self.last_stream_push = now
        try:
            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            b64 = base64.b64encode(buf).decode()
            requests.post(
                f"{BACKEND_URL}/stream/push/cam1",
                json={"frame": b64},
                timeout=1,
            )
        except Exception:
            pass

    def process_track(self, frame, track):
        track_id        = track["track_id"]
        x1, y1, x2, y2 = map(int, track["bbox"])
        h, w = frame.shape[:2]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        crop = frame[y1:y2, x1:x2]
        if crop.size == 0:
            return

        stable = self.memory.get_stable_identity(track_id)

        if stable == "UNKNOWN":
            now = time.time()
            if now - self.last_recognition.get(track_id, 0) > RECOGNITION_INTERVAL:
                self.last_recognition[track_id] = now
                embedding, _ = self.face_engine.get_embedding(crop)
                if embedding is not None:
                    emp_id, conf = self.recognizer.match(embedding)
                    self.memory.update(track_id, emp_id or "UNKNOWN", conf)

        stable = self.memory.get_stable_identity(track_id)

        if stable != "UNKNOWN":
            name = self.recognizer.name_for(stable)
            self._post_entry(stable, name, 1.0)

        color = (0, 255, 0) if stable != "UNKNOWN" else (0, 0, 255)
        label = f"ID:{track_id} {stable}"
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(frame, label, (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)

    def run(self):
        cap = cv2.VideoCapture(CAMERA_INDEX)
        print("[CAM1] Running. Press Q to quit.")
        while True:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            tracks = self.tracker.track(frame)
            for t in tracks:
                self.process_track(frame, t)

            # Overlay label
            cv2.putText(frame, "CAM1 - ENTRY AUTH", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)

            self._push_frame(frame)
            cv2.imshow("CAM1 — Entry Auth", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    AuthenticationSystem().run()
