import numpy as np
from collections import defaultdict, deque


class IdentityMemory:
    def __init__(self, window_size=10, lock_threshold=0.65):
        self.history = defaultdict(lambda: deque(maxlen=window_size))
        self.locked_identity = {}
        self.lock_threshold = lock_threshold

    def update(self, track_id, identity, confidence):
        self.history[track_id].append((identity, confidence))

    def get_stable_identity(self, track_id):
        if track_id in self.locked_identity:
            return self.locked_identity[track_id]

        data = list(self.history[track_id])

        if len(data) < 3:
            return "UNKNOWN"

        scores = {}

        for identity, conf in data:
            if identity not in scores:
                scores[identity] = []
            scores[identity].append(conf)

        avg = {k: np.mean(v) for k, v in scores.items()}

        best_identity = max(avg, key=avg.get)
        best_score = avg[best_identity]

        if best_score >= self.lock_threshold and best_identity != "UNKNOWN":
            self.locked_identity[track_id] = best_identity

        return best_identity