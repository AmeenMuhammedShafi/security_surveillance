# passive_liveness.py
import cv2
import numpy as np
import collections

class PassiveLivenessEngine:
    def __init__(self, window_size=10):
        self.window_size = window_size
        self.landmark_history = collections.deque(maxlen=window_size)
        self.confidence = 0.5 

    def calculate_transformation(self, prev_landmarks, curr_landmarks):
        src_pts = np.array(prev_landmarks, dtype=np.float32)
        dst_pts = np.array(curr_landmarks, dtype=np.float32)
        matrix, _ = cv2.estimateAffinePartial2D(src_pts, dst_pts)
        return matrix

    def analyze_rigidity(self, matrix):
        if matrix is None: return 0.5
        scale_x = matrix[0, 0]
        shear = matrix[0, 1]
        # Screens are rigid (scale=1, shear=0), Human faces are non-rigid
        is_rigid = abs(scale_x - 1.0) < 0.005 and abs(shear) < 0.005
        return is_rigid

    def update(self, current_landmarks):
        if len(self.landmark_history) > 0:
            prev = self.landmark_history[-1]
            matrix = self.calculate_transformation(prev, current_landmarks)
            if self.analyze_rigidity(matrix):
                self.confidence = max(0.0, self.confidence - 0.15)
            else:
                self.confidence = min(1.0, self.confidence + 0.05)
        self.landmark_history.append(current_landmarks)
        return self.confidence