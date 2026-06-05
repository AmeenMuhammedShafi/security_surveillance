import cv2
from insightface.app import FaceAnalysis

app = FaceAnalysis(name="buffalo_l")
app.prepare(ctx_id=0, det_size=(640, 640))

cap = cv2.VideoCapture(0)

while True:

    ret, frame = cap.read()

    if not ret:
        continue

    faces = app.get(frame)

    if len(faces) > 0:

        face = faces[0]

        print("Available attributes:")
        print(dir(face))

        print("\nFace object:")
        print(face)

        break

    cv2.imshow("Test", frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()