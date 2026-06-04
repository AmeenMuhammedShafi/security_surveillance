import time
from collections import deque

class StabilityFilter:
    def __init__(self, stable_time_threshold=2.0, lost_time_threshold=1.0, buffer_size=10):
        self.stable_time_threshold = stable_time_threshold
        self.lost_time_threshold = lost_time_threshold
        self.tracks = {}
        # Buffer to store recent counts for smoothing
        self.count_buffer = deque(maxlen=buffer_size)

    def update(self, track_ids):
        now = time.time()
        for tid in track_ids:
            if tid not in self.tracks:
                self.tracks[tid] = {"first_seen": now, "last_seen": now}
            else:
                self.tracks[tid]["last_seen"] = now

        # Remove old
        to_delete = [tid for tid, data in self.tracks.items() 
                     if now - data["last_seen"] > self.lost_time_threshold]
        for tid in to_delete:
            del self.tracks[tid]

        # Add to smoothing buffer
        stable_count = len([tid for tid, data in self.tracks.items() 
                            if now - data["first_seen"] >= self.stable_time_threshold])
        self.count_buffer.append(stable_count)

    def get_count(self):
        # Return the most frequent count in the buffer to prevent jitter
        if not self.count_buffer: return 0
        return max(set(self.count_buffer), key=self.count_buffer.count)