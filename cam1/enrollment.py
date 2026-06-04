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

        self.required_samples = 25
        self.similarity_threshold = 0.45

        self.embeddings = []

    # ---------------------------
    # UTILS
    # ---------------------------
    def cosine(self, a, b):
        return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

    def check_duplicate(self, emb):
        for user, data in self.db.items():
            score = self.cosine(emb, data["embedding"])
            if score > self.similarity_threshold:
                return True, user
        return False, None

    def is_quality_face(self, faces):
        """
        Only accept clean single-face frames
        """
        if len(faces) != 1:
            return False
        return True

    # ---------------------------
    # GUIDED INSTRUCTIONS
    # ---------------------------
    def guide_user(self, step):
        messages = [
            "Look straight at the camera",
            "Slowly turn your head left",
            "Slowly turn your head right",
            "Move slightly closer",
            "Hold still for capture"
        ]

        print(f"[ENROLLMENT] {messages[step % len(messages)]}")

    # ---------------------------
    # MAIN ENROLLMENT
    # ---------------------------
    def enroll(self, user_id=None):
        cap = cv2.VideoCapture(0)

        if user_id is None:
            user_id = f"user_{len(self.db) + 1}"

        print(f"\n🔐 Starting enrollment for {user_id}\n")

        step = 0
        last_capture_time = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            self.guide_user(step)

            faces = self.app.get(frame)

            # ❌ reject multi-face frames
            if not self.is_quality_face(faces):
                cv2.putText(frame, "Ensure single face visible", (20, 40),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                cv2.imshow("Enrollment", frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                continue

            face = faces[0]
            emb = face.embedding

            # throttle capture (avoid duplicates)
            if time.time() - last_capture_time > 0.8:
                self.embeddings.append(emb)
                last_capture_time = time.time()
                step += 1

            # draw UI
            x1, y1, x2, y2 = map(int, face.bbox)

            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

            cv2.putText(frame,
                        f"Samples: {len(self.embeddings)}/{self.required_samples}",
                        (20, 80),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        1,
                        (255, 255, 0),
                        2)

            cv2.imshow("Enrollment", frame)

            if len(self.embeddings) >= self.required_samples:
                break

            if cv2.waitKey(1) & 0xFF == ord('q'):
                cap.release()
                cv2.destroyAllWindows()
                return

        cap.release()
        cv2.destroyAllWindows()

        # ---------------------------
        # EMBEDDING AGGREGATION
        # ---------------------------
        embeddings = np.array(self.embeddings)

        # remove outliers (simple version)
        mean_emb = np.mean(embeddings, axis=0)
        distances = [self.cosine(e, mean_emb) for e in embeddings]

        filtered = [
            e for e, d in zip(embeddings, distances)
            if d > 0.5
        ]

        final_emb = np.mean(filtered, axis=0)

        # ---------------------------
        # DUPLICATE CHECK
        # ---------------------------
        is_dup, match_user = self.check_duplicate(final_emb)

        if is_dup:
            print(f"❌ Duplicate identity detected with {match_user}")
            return

        # ---------------------------
        # SAVE USER
        # ---------------------------
        self.db[user_id] = {
            "embedding": final_emb
        }

        save_db(self.db)

        print(f"\n✅ Enrollment successful: {user_id}\n")


if __name__ == "__main__":
    system = EnrollmentSystem()
    system.enroll()