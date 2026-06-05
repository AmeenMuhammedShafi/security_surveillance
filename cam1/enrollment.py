import cv2
import numpy as np
import time

from insightface.app import FaceAnalysis
from db import load_db, save_db


class EnrollmentSystem:

    def __init__(self):

        self.app = FaceAnalysis(name="buffalo_l")
        self.app.prepare(ctx_id=0, det_size=(640, 640))

        self.db = load_db()

        self.similarity_threshold = 0.45

        self.required_samples = 6
        self.embeddings = []

        self.last_capture_time = 0
        self.capture_cooldown = 0.5

        print("\n📌 MANUAL ENROLLMENT MODE")
        print("➡ Press SPACE to capture face embedding")
        print("➡ Press Q to quit\n")

    # -------------------------------
    # COSINE SIMILARITY
    # -------------------------------
    def cosine(self, a, b):
        return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

    # -------------------------------
    # DUPLICATE CHECK
    # -------------------------------
    def check_duplicate(self):

        for new_emb in self.embeddings:

            for user, data in self.db.items():

                for stored_emb in data["embeddings"]:

                    score = self.cosine(new_emb, stored_emb)

                    if score > self.similarity_threshold:
                        return True, user, score

        return False, None, 0

    # -------------------------------
    # ENROLL
    # -------------------------------
    def enroll(self, user_id=None):

        cap = cv2.VideoCapture(0)

        if user_id is None:
            user_id = f"user_{len(self.db) + 1}"

        print(f"\nStarting enrollment for {user_id}\n")

        while True:

            ret, frame = cap.read()
            if not ret:
                continue

            faces = self.app.get(frame)

            status = "NO FACE DETECTED"
            color = (0, 0, 255)

            if len(faces) == 1:

                face = faces[0]
                x1, y1, x2, y2 = map(int, face.bbox)

                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

                face_size_ok = (x2 - x1 > 120 and y2 - y1 > 120)

                if not face_size_ok:
                    status = "MOVE CLOSER"
                    color = (0, 0, 255)

                else:
                    status = "PRESS SPACE TO CAPTURE"
                    color = (0, 255, 0)

            elif len(faces) > 1:
                status = "ONLY ONE FACE ALLOWED"
                color = (0, 0, 255)

            cv2.putText(frame, status, (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)

            cv2.putText(frame,
                        f"Captured: {len(self.embeddings)}/{self.required_samples}",
                        (20, 90),
                        cv2.FONT_HERSHEY_SIMPLEX, 1,
                        (255, 255, 0), 2)

            cv2.imshow("Enrollment", frame)

            key = cv2.waitKey(1) & 0xFF

            # ---------------------------
            # SPACE → CAPTURE EMBEDDING
            # ---------------------------
            if key == 32:  # SPACE key

                if len(faces) != 1:
                    print("❌ Need exactly one face")
                    continue

                if len(self.embeddings) >= self.required_samples:
                    print("Already enough samples")
                    continue

                if time.time() - self.last_capture_time < self.capture_cooldown:
                    continue

                emb = faces[0].embedding
                emb = emb / np.linalg.norm(emb)

                self.embeddings.append(emb)
                self.last_capture_time = time.time()

                print(f"📸 Captured {len(self.embeddings)}/{self.required_samples}")

            # ---------------------------
            # EXIT
            # ---------------------------
            if key == ord('q'):
                cap.release()
                cv2.destroyAllWindows()
                return

            if len(self.embeddings) >= self.required_samples:
                break

        cap.release()
        cv2.destroyAllWindows()

        # ---------------------------
        # DUPLICATE CHECK
        # ---------------------------
        duplicate, user, score = self.check_duplicate()

        if duplicate:
            print(f"\n❌ Duplicate detected: {user} (score={score:.3f})")
            return

        # ---------------------------
        # SAVE USER
        # ---------------------------
        self.db[user_id] = {
            "embeddings": self.embeddings
        }

        save_db(self.db)

        print(f"\n✅ Enrollment successful: {user_id}\n")


if __name__ == "__main__":
    EnrollmentSystem().enroll()