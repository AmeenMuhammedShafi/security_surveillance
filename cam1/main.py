import cv2
import time

from tracker_engine import PersonTracker
from face_engine import FaceEngine
from recognizer import Recognizer
from identity_memory import IdentityMemory


class AuthenticationSystem:
    def __init__(self):
        self.tracker = PersonTracker()
        self.face_engine = FaceEngine()
        self.recognizer = Recognizer()
        self.memory = IdentityMemory()

        # Recognition throttle
        self.last_recognition = {}

        # Run recognition once every 1 second per track
        self.recognition_interval = 1.0

    def process_track(self, frame, track):
        track_id = track["track_id"]
        x1, y1, x2, y2 = track["bbox"]

        h, w = frame.shape[:2]

        x1 = max(0, x1)
        y1 = max(0, y1)
        x2 = min(w, x2)
        y2 = min(h, y2)

        person_crop = frame[y1:y2, x1:x2]

        if person_crop.size == 0:
            return

        stable_identity = self.memory.get_stable_identity(track_id)

        # Skip recognition if already locked
        if stable_identity == "UNKNOWN":

            now = time.time()

            if (
                track_id not in self.last_recognition
                or now - self.last_recognition[track_id]
                > self.recognition_interval
            ):

                self.last_recognition[track_id] = now

                embedding, face_bbox = self.face_engine.get_embedding(
                    person_crop
                )

                if embedding is not None:

                    identity, confidence = self.recognizer.match(
                        embedding
                    )

                    self.memory.update(
                        track_id,
                        identity,
                        confidence
                    )

        stable_identity = self.memory.get_stable_identity(track_id)

        # Display color
        if stable_identity == "UNKNOWN":
            color = (0, 0, 255)
            label = f"ID:{track_id} UNKNOWN"
        else:
            color = (0, 255, 0)
            label = f"ID:{track_id} {stable_identity}"

        cv2.rectangle(
            frame,
            (x1, y1),
            (x2, y2),
            color,
            2
        )

        cv2.putText(
            frame,
            label,
            (x1, y1 - 10),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            color,
            2
        )

    def run(self):
        cap = cv2.VideoCapture(0)

        while True:
            ret, frame = cap.read()

            if not ret:
                break

            tracks = self.tracker.track(frame)

            for track in tracks:
                self.process_track(frame, track)

            cv2.imshow(
                "Multi-Person Authentication",
                frame
            )

            key = cv2.waitKey(1) & 0xFF

            if key == ord("q"):
                break

        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    system = AuthenticationSystem()
    system.run()