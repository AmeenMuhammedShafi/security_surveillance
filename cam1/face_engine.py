from insightface.app import FaceAnalysis


class FaceEngine:
    def __init__(self):
        self.app = FaceAnalysis(name="buffalo_l")
        self.app.prepare(ctx_id=0, det_size=(640, 640))

    def get_embedding(self, crop):
        faces = self.app.get(crop)

        if len(faces) == 0:
            return None, None

        face = faces[0]
        return face.embedding, face.bbox