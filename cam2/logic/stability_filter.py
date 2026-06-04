import time


class StabilityFilter:
	def __init__(self, stable_time_threshold=2.0, lost_time_threshold=1.0):
		self.stable_time_threshold = stable_time_threshold
		self.lost_time_threshold = lost_time_threshold

		# track_id -> timestamps
		self.tracks = {}

	def update(self, track_ids):
		now = time.time()

		# update seen tracks
		for tid in track_ids:
			if tid not in self.tracks:
				self.tracks[tid] = {
					"first_seen": now,
					"last_seen": now
				}
			else:
				self.tracks[tid]["last_seen"] = now

		# remove lost tracks
		to_delete = []
		for tid, data in self.tracks.items():
			if now - data["last_seen"] > self.lost_time_threshold:
				to_delete.append(tid)

		for tid in to_delete:
			del self.tracks[tid]

	def get_stable_tracks(self):
		now = time.time()
		stable = []

		for tid, data in self.tracks.items():
			lifetime = now - data["first_seen"]

			if lifetime >= self.stable_time_threshold:
				stable.append(tid)

		return stable

	def get_count(self):
		return len(self.get_stable_tracks())