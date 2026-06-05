import cv2
import numpy as np
import time

from insightface.app import FaceAnalysis
from db import load_db, save_db


class EnrollmentSystem:

    def __init__(self):

        self.app = FaceAnalysis(name="buffalo_l")
        self.app.prepare(
            ctx_id=0,
            det_size=(640, 640)
        )

        self.db = load_db()

        self.similarity_threshold = 0.45

        self.instructions = [
            "LOOK STRAIGHT",
            "TURN LEFT",
            "TURN RIGHT",
            "LOOK UP",
            "LOOK DOWN",
            "LOOK STRAIGHT AGAIN"
        ]

        self.required_samples = len(
            self.instructions
        )

        self.embeddings = []

    # -----------------------------------
    # COSINE
    # -----------------------------------

    def cosine(self, a, b):
        return np.dot(a, b) / (
            np.linalg.norm(a)
            * np.linalg.norm(b)
        )

    # -----------------------------------
    # POSE VALIDATION
    # -----------------------------------

    def pose_matches_instruction(
        self,
        pose,
        step
    ):

        yaw = pose[0]
        pitch = pose[1]

        if step == 0:
            return abs(yaw) < 10 and abs(pitch) < 10

        elif step == 1:
            return yaw < -15

        elif step == 2:
            return yaw > 15

        elif step == 3:
            return pitch > 10

        elif step == 4:
            return pitch < -10

        elif step == 5:
            return abs(yaw) < 10 and abs(pitch) < 10

        return False

    # -----------------------------------
    # DUPLICATE CHECK
    # -----------------------------------

    def check_duplicate(self):

        for new_emb in self.embeddings:

            for user, data in self.db.items():

                stored_embeddings = data["embeddings"]

                for stored_emb in stored_embeddings:

                    score = self.cosine(
                        new_emb,
                        stored_emb
                    )

                    if score > self.similarity_threshold:

                        return (
                            True,
                            user,
                            score
                        )

        return (
            False,
            None,
            0
        )

    # -----------------------------------
    # ENROLL
    # -----------------------------------

    def enroll(
        self,
        user_id=None
    ):

        cap = cv2.VideoCapture(0)

        if user_id is None:

            user_id = (
                f"user_{len(self.db)+1}"
            )

        print(
            f"\nStarting enrollment for "
            f"{user_id}\n"
        )

        current_step = 0

        capture_cooldown = 1.5

        last_capture_time = 0

        while True:

            ret, frame = cap.read()

            if not ret:
                continue

            faces = self.app.get(frame)

            status_text = (
                self.instructions[
                    current_step
                ]
            )

            color = (0, 0, 255)

            if len(faces) == 1:

                face = faces[0]

                pose = face.pose

                x1, y1, x2, y2 = map(
                    int,
                    face.bbox
                )

                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    (0, 255, 0),
                    2
                )

                if self.pose_matches_instruction(
                    pose,
                    current_step
                ):

                    color = (0, 255, 0)

                    if (
                        time.time()
                        - last_capture_time
                        > capture_cooldown
                    ):

                        self.embeddings.append(
                            face.embedding
                        )

                        current_step += 1

                        last_capture_time = (
                            time.time()
                        )

                        print(
                            f"Captured "
                            f"{current_step}/6"
                        )

            elif len(faces) > 1:

                status_text = (
                    "ONLY ONE FACE ALLOWED"
                )

            else:

                status_text = (
                    "FACE NOT DETECTED"
                )

            cv2.putText(
                frame,
                status_text,
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                color,
                2
            )

            cv2.putText(
                frame,
                f"Captured: "
                f"{len(self.embeddings)}/6",
                (20, 90),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (255, 255, 0),
                2
            )

            cv2.imshow(
                "Enrollment",
                frame
            )

            if (
                len(self.embeddings)
                >= self.required_samples
            ):
                break

            if (
                cv2.waitKey(1)
                & 0xFF
                == ord("q")
            ):
                cap.release()
                cv2.destroyAllWindows()
                return

        cap.release()
        cv2.destroyAllWindows()

        duplicate, user, score = (
            self.check_duplicate()
        )

        if duplicate:

            print(
                f"\nDuplicate detected "
                f"({user}) "
                f"score={score:.3f}"
            )

            return

        self.db[user_id] = {
            "embeddings": [
                emb.tolist()
                for emb in self.embeddings
            ]
        }

        save_db(self.db)

        print(
            f"\nEnrollment successful: "
            f"{user_id}\n"
        )


if __name__ == "__main__":

    EnrollmentSystem().enroll()