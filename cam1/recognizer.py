import numpy as np
from cam1.db import load_db

class Recognizer:
    def __init__(self):
        self.db = load_db()
        self.threshold = 0.45

    def cosine(self, a, b):
        return np.dot(a, b) / (
            np.linalg.norm(a) *
            np.linalg.norm(b)
        )

    def match(self, embedding):

        best_user = "UNKNOWN"
        best_score = -1

        for user, data in self.db.items():

            user_best_score = -1

            for stored_emb in data["embeddings"]:

                score = self.cosine(
                    embedding,
                    stored_emb
                )

                if score > user_best_score:
                    user_best_score = score

            if user_best_score > best_score:
                best_score = user_best_score
                best_user = user

        if best_score >= self.threshold:
            return best_user, best_score

        return "UNKNOWN", best_score