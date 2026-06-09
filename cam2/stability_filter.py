"""
cam2_client/stability_filter.py

Smooths the raw occupancy count from YOLO tracking.

Problem:
  ByteTrack occasionally loses a person for 1–3 frames due to occlusion,
  lighting changes, or detector jitter. Without filtering this causes
  spurious count drops that would trigger the backend drop controller.

Solution:
  - Maintain a sliding window of recent raw counts.
  - A track ID is considered "present" once it has been seen for
    stable_time_threshold seconds continuously.
  - A track ID is considered "lost" only after it has been absent for
    lost_time_threshold seconds continuously.
  - The stable count is the number of currently-present track IDs.

This adds a small lag to rises (stable_time_threshold) and drops
(lost_time_threshold) but eliminates single-frame noise entirely.
The backend drop controller then adds a further 10-second gate on top.
"""

import time
from typing import Set


class StabilityFilter:
    def __init__(
        self,
        stable_time_threshold: float = 2.0,
        lost_time_threshold:   float = 1.0,
        buffer_size:           int   = 10,
    ):
        self.stable_time_threshold = stable_time_threshold
        self.lost_time_threshold   = lost_time_threshold
        self.buffer_size           = buffer_size

        # track_id -> timestamp first seen (candidate)
        self._candidates:  dict[int, float] = {}
        # track_id -> timestamp last seen (confirmed)
        self._confirmed:   dict[int, float] = {}
        # sliding buffer of raw counts for fallback smoothing
        self._count_buffer: list[int] = []

    def update(self, active_track_ids: Set[int]):
        """
        Call once per frame with the set of track IDs currently visible.
        """
        now = time.time()

        # ── promote candidates to confirmed ──────────────────────────────────
        for tid in active_track_ids:
            if tid in self._confirmed:
                self._confirmed[tid] = now          # refresh last-seen
            else:
                if tid not in self._candidates:
                    self._candidates[tid] = now     # start candidacy
                elif now - self._candidates[tid] >= self.stable_time_threshold:
                    self._confirmed[tid] = now      # promote
                    del self._candidates[tid]

        # ── drop candidates that disappeared before becoming confirmed ────────
        gone_candidates = [
            tid for tid in list(self._candidates)
            if tid not in active_track_ids
        ]
        for tid in gone_candidates:
            del self._candidates[tid]

        # ── expire confirmed tracks that have been absent long enough ─────────
        expired = [
            tid for tid, last in self._confirmed.items()
            if tid not in active_track_ids
            and now - last >= self.lost_time_threshold
        ]
        for tid in expired:
            del self._confirmed[tid]

        # ── update count buffer ───────────────────────────────────────────────
        self._count_buffer.append(len(self._confirmed))
        if len(self._count_buffer) > self.buffer_size:
            self._count_buffer.pop(0)

    def get_count(self) -> int:
        """Return the current stable occupancy count."""
        if not self._confirmed:
            return 0
        return len(self._confirmed)

    def get_smoothed_count(self) -> int:
        """
        Returns a buffer-smoothed count (mode of recent window).
        More conservative than get_count() — use if you see residual jitter.
        """
        if not self._count_buffer:
            return 0
        return max(set(self._count_buffer), key=self._count_buffer.count)
