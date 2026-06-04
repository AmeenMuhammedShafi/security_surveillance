import numpy as np
import collections

class PassiveLivenessEngine:
    def __init__(self):
        self.neutral_ratio = None
        self.confidence = 0.5
        self.history = collections.deque(maxlen=10)

    def get_ratio(self, landmarks):
        # Tracking the ratio between left eye (33) and nose tip (1)
        # This is a stable, internal facial metric
        eye = np.array([landmarks[33].x, landmarks[33].y])
        nose = np.array([landmarks[1].x, landmarks[1].y])
        return np.linalg.norm(eye - nose)

    def update(self, landmarks):
        if landmarks is None:
            return None # Signal 'WAITING'

        current_ratio = self.get_ratio(landmarks)
        
        if self.neutral_ratio is None:
            self.neutral_ratio = current_ratio
            return 0.5

        # If the ratio changes (parallax), we have 3D depth
        # If the ratio stays the same (flat photo), we have a spoof
        delta = abs(current_ratio - self.neutral_ratio)
        
        if delta > 0.01: # Threshold for 'organic' movement
            self.confidence = min(1.0, self.confidence + 0.1)
        else:
            self.confidence = max(0.0, self.confidence - 0.05)
            
        return self.confidence