import cv2
import time
import logging
from tracker_engine import PersonTracker
from face_engine import FaceEngine
from recognizer import Recognizer
from identity_memory import IdentityMemory

# -------------------------
# LOGGING CONFIG
# -------------------------
logging.basicConfig(
    filename='auth_audit.log',
    level=logging.INFO,
    format='%(asctime)s, %(message)s'
)

class AuthenticationSystem:
    def __init__(self):
        self.tracker = PersonTracker()
        self.face_engine = FaceEngine()
        self.recognizer = Recognizer()
        self.memory = IdentityMemory()

        self.last_recognition = {}
        self.logged_identities = set() 
        self.recognition_interval = 1.0

    def process_track(self, frame, track):
        track_id = track["track_id"]
        x1, y1, x2, y2 = track["bbox"]

        # Bounds checking
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)
        person_crop = frame[y1:y2, x1:x2]

        if person_crop.size == 0:
            return

        stable_identity = self.memory.get_stable_identity(track_id)

        # Recognition Logic
        if stable_identity == "UNKNOWN":
            now = time.time()
            if track_id not in self.last_recognition or now - self.last_recognition[track_id] > self.recognition_interval:
                self.last_recognition[track_id] = now
                embedding, _ = self.face_engine.get_embedding(person_crop)
                
                if embedding is not None:
                    identity, confidence = self.recognizer.match(embedding)
                    self.memory.update(track_id, identity, confidence)

        # Re-check identity after potential update
        stable_identity = self.memory.get_stable_identity(track_id)

        # -------------------------
        # AUDIT LOGGING
        # -------------------------
        if stable_identity != "UNKNOWN" and track_id not in self.logged_identities:
            logging.info(f"AUTH_SUCCESS, ID:{track_id}, User:{stable_identity}")
            self.logged_identities.add(track_id)

        # Rendering
        color = (0, 255, 0) if stable_identity != "UNKNOWN" else (0, 0, 255)
        label = f"ID:{track_id} {stable_identity}"
        
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
        cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

    def run(self):
        cap = cv2.VideoCapture(0)
        print("🚀 Authentication System Active. Monitoring...")

        while True:
            ret, frame = cap.read()
            if not ret: break

            tracks = self.tracker.track(frame)
            
            # Cleanup: Remove logs for IDs no longer in the tracker
            current_track_ids = {t["track_id"] for t in tracks}
            self.logged_identities = {tid for tid in self.logged_identities if tid in current_track_ids}

            for track in tracks:
                self.process_track(frame, track)

            cv2.imshow("Multi-Person Authentication", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

        cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    system = AuthenticationSystem()
    system.run()