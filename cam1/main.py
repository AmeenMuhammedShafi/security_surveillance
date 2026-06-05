import cv2
import time

from cam1.tracker_engine import PersonTracker
from cam1.face_engine import FaceEngine
from cam1.recognizer import Recognizer
from cam1.identity_memory import IdentityMemory

from shared_state import (
    increment_authorized_count,
    write_security_log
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

        x1, y1, x2, y2 = map(int, track["bbox"])

        h, w = frame.shape[:2]

        x1 = max(0, x1)
        y1 = max(0, y1)
        x2 = min(w, x2)
        y2 = min(h, y2)

        person_crop = frame[y1:y2, x1:x2]

        if person_crop.size == 0:
            return

        stable_identity = self.memory.get_stable_identity(track_id)

        if stable_identity == "UNKNOWN":

            now = time.time()

            if (
                track_id not in self.last_recognition
                or now - self.last_recognition[track_id]
                > self.recognition_interval
            ):

                self.last_recognition[track_id] = now

                embedding, _ = self.face_engine.get_embedding(
                    person_crop
                )

                if embedding is not None:

                    identity, confidence = (
                        self.recognizer.match(
                            embedding
                        )
                    )

                    self.memory.update(
                        track_id,
                        identity,
                        confidence
                    )

        stable_identity = self.memory.get_stable_identity(
            track_id
        )

        if (
            stable_identity != "UNKNOWN"
            and track_id not in self.logged_identities
        ):

            write_security_log(
                f"CAM1 | AUTH_SUCCESS | "
                f"TrackID:{track_id} | "
                f"User:{stable_identity}"
            )

            self.logged_identities.add(
                track_id
            )

            increment_authorized_count()

        color = (
            (0, 255, 0)
            if stable_identity != "UNKNOWN"
            else (0, 0, 255)
        )

        label = (
            f"ID:{track_id} "
            f"{stable_identity}"
        )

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

            tracks = self.tracker.track(
                frame
            )

            for track in tracks:
                self.process_track(
                    frame,
                    track
                )

            cv2.imshow(
                "Multi-Person Authentication",
                frame
            )

            if (
                cv2.waitKey(1)
                & 0xFF
                == ord("q")
            ):
                break

        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    AuthenticationSystem().run()