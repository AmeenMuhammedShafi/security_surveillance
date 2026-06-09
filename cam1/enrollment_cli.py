"""
cam1/enrollment_cli.py

Command-line enrollment tool.
- Prompts for emp_id, name, department, role.
- Creates the employee record via API.
- Captures face embeddings from camera.
- Posts embeddings to API.

Run: python -m cam1.enrollment_cli
"""

import cv2
import time
import numpy as np
import requests

from insightface.app import FaceAnalysis

BACKEND_URL      = "http://localhost:6676"
REQUIRED_SAMPLES = 6
CAPTURE_COOLDOWN = 0.5
SIMILARITY_THR   = 0.45


class EnrollmentCLI:
    def __init__(self):
        self.app = FaceAnalysis(name="buffalo_l")
        self.app.prepare(ctx_id=0, det_size=(640, 640))

    def _cosine(self, a, b):
        a, b = np.array(a), np.array(b)
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))

    def _check_duplicate_on_server(self, embeddings: list) -> tuple[bool, str]:
        """Check captured embeddings against all stored ones via API."""
        try:
            r = requests.get(f"{BACKEND_URL}/enrollment/list", timeout=3)
            employees = r.json()
            for emp in employees:
                er = requests.get(
                    f"{BACKEND_URL}/enrollment/{emp['emp_id']}/embeddings",
                    timeout=3
                )
                if er.status_code != 200:
                    continue
                stored = er.json()["embeddings"]
                for new_emb in embeddings:
                    for s in stored:
                        if self._cosine(new_emb, s) > SIMILARITY_THR:
                            return True, emp["emp_id"]
        except Exception as e:
            print(f"[WARN] Duplicate check failed: {e}")
        return False, ""

    def enroll(self):
        print("\n╔══════════════════════════════╗")
        print("║   SecureCam Enrollment CLI   ║")
        print("╚══════════════════════════════╝\n")

        emp_id     = input("Employee ID   : ").strip()
        name       = input("Full Name     : ").strip()
        department = input("Department    : ").strip() or None
        role       = input("Role / Title  : ").strip() or None

        if not emp_id or not name:
            print("❌ emp_id and name are required.")
            return

        # Create record on backend
        try:
            r = requests.post(
                f"{BACKEND_URL}/enrollment/create",
                json={"emp_id": emp_id, "name": name,
                      "department": department, "role": role},
                timeout=5,
            )
            if r.status_code == 400:
                print(f"❌ {r.json()['detail']}")
                return
            r.raise_for_status()
            print(f"\n✅ Record created for {name} ({emp_id})")
        except Exception as e:
            print(f"❌ Could not create record: {e}")
            return

        print("\n📷 Starting camera. Press SPACE to capture, Q to abort.\n")

        cap = cv2.VideoCapture(0)
        embeddings        = []
        last_capture_time = 0.0

        while True:
            ret, frame = cap.read()
            if not ret:
                continue

            faces  = self.app.get(frame)
            status = "NO FACE"
            color  = (0, 0, 255)

            if len(faces) == 1:
                face = faces[0]
                x1, y1, x2, y2 = map(int, face.bbox)
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                if (x2 - x1 > 120 and y2 - y1 > 120):
                    status = "PRESS SPACE TO CAPTURE"
                    color  = (0, 255, 0)
                else:
                    status = "MOVE CLOSER"

            elif len(faces) > 1:
                status = "ONE FACE ONLY"

            cv2.putText(frame, status, (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
            cv2.putText(
                frame,
                f"Samples: {len(embeddings)}/{REQUIRED_SAMPLES}",
                (20, 90),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2
            )
            cv2.imshow(f"Enrolling: {name}", frame)

            key = cv2.waitKey(1) & 0xFF

            if key == 32 and len(faces) == 1 and (x2 - x1 > 120):
                if time.time() - last_capture_time < CAPTURE_COOLDOWN:
                    continue
                emb = faces[0].embedding
                emb = (emb / np.linalg.norm(emb)).tolist()
                embeddings.append(emb)
                last_capture_time = time.time()
                print(f"  📸 {len(embeddings)}/{REQUIRED_SAMPLES}")

            if key == ord('q'):
                print("⚠ Enrollment aborted.")
                cap.release()
                cv2.destroyAllWindows()
                # Clean up the record we created
                requests.delete(f"{BACKEND_URL}/enrollment/{emp_id}", timeout=3)
                return

            if len(embeddings) >= REQUIRED_SAMPLES:
                break

        cap.release()
        cv2.destroyAllWindows()

        # Duplicate check
        dup, dup_id = self._check_duplicate_on_server(embeddings)
        if dup:
            print(f"\n❌ Face matches existing employee: {dup_id}")
            requests.delete(f"{BACKEND_URL}/enrollment/{emp_id}", timeout=3)
            return

        # Upload embeddings
        ok = 0
        for emb in embeddings:
            try:
                r = requests.post(
                    f"{BACKEND_URL}/enrollment/{emp_id}/embeddings",
                    json={"embedding": emb},
                    timeout=5,
                )
                if r.status_code == 200:
                    ok += 1
            except Exception as e:
                print(f"[WARN] Failed to upload embedding: {e}")

        print(f"\n✅ Enrollment complete! {ok}/{len(embeddings)} embeddings stored.")
        print(f"   Employee: {name} | ID: {emp_id}\n")


if __name__ == "__main__":
    EnrollmentCLI().enroll()
