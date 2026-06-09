"""
cam1_client/face_engine.py

Thin wrapper around InsightFace buffalo_l.
Given a person crop from the tracker, attempts to find exactly one face
and return a normalised embedding vector.

Returns (None, None) when:
  - No face is detected in the crop
  - More than one face is detected (ambiguous)
  - The detected face is too small to be reliable
"""

import numpy as np
from insightface.app import FaceAnalysis


MIN_FACE_PX = 60       # minimum face bounding box side length in pixels


class FaceEngine:
    def __init__(self, model_name: str = "buffalo_l", ctx_id: int = 0):
        self.app = FaceAnalysis(name=model_name)
        self.app.prepare(ctx_id=ctx_id, det_size=(320, 320))

    def get_embedding(self, crop) -> tuple[np.ndarray | None, dict | None]:
        """
        Extract a face embedding from a person crop.

        Args:
            crop: BGR numpy array (person bounding box region)

        Returns:
            (embedding, face_info) where embedding is a normalised float32
            ndarray of shape (512,), or (None, None) on failure.
        """
        if crop is None or crop.size == 0:
            return None, None

        try:
            faces = self.app.get(crop)
        except Exception:
            return None, None

        if len(faces) != 1:
            return None, None

        face = faces[0]
        x1, y1, x2, y2 = map(int, face.bbox)
        if (x2 - x1) < MIN_FACE_PX or (y2 - y1) < MIN_FACE_PX:
            return None, None

        emb = face.embedding
        emb = emb / (np.linalg.norm(emb) + 1e-9)

        info = {
            "bbox":   [x1, y1, x2, y2],
            "det_score": float(face.det_score),
        }
        return emb.astype(np.float32), info
