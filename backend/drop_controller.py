"""
DropController

Triggered when cam2 occupancy drops below its current value.

Rules:
  1. On first drop, record the drop amount and start a 30-second timer.
  2. If occupancy drops further within the window, update the target
     (lower) but DO NOT reset the timer — the window is fixed from the
     first drop event.
  3. If occupancy rises back during the window, cancel entirely.
  4. After WAIT_TIME seconds of sustained lower occupancy, apply the drop:
       - occupancy_count  -= drop_amount
       - expected_count   -= drop_amount   (person left = no longer expected)
     Both clamped to >= 0.

No track IDs involved. Count only.
"""

import time
from typing import Optional


WAIT_TIME = 30.0   # seconds


class DropController:
    def __init__(self, wait_time: float = WAIT_TIME):
        self.wait_time = wait_time
        self._pending:       bool  = False
        self._window_start:  float = 0.0
        self._original_occ:  int   = 0   # occupancy when drop first seen
        self._target_occ:    int   = 0   # lowest stable occupancy seen

    # ── called from cam2 endpoint ─────────────────────────────────────────────

    def register_drop(self, current_occ: int, new_occ: int):
        """Occupancy fell. Start (or update) the pending window."""
        if not self._pending:
            self._pending      = True
            self._window_start = time.time()
            self._original_occ = current_occ
            self._target_occ   = new_occ
        else:
            # Window already running — just update the target lower
            self._target_occ = min(self._target_occ, new_occ)

    def heartbeat(self, current_occ: int):
        """Same count as before — keep target updated if in a window."""
        if self._pending:
            self._target_occ = min(self._target_occ, current_occ)

    def cancel(self):
        """Occupancy rose — drop is no longer relevant."""
        self._pending      = False
        self._window_start = 0.0
        self._original_occ = 0
        self._target_occ   = 0

    # ── called from background tick ───────────────────────────────────────────

    def tick(self) -> Optional[int]:
        """
        Returns the drop_amount to apply if the window has elapsed,
        otherwise None. Caller must decrement both counts by this value.
        """
        if not self._pending:
            return None
        if time.time() - self._window_start < self.wait_time:
            return None

        drop_amount = self._original_occ - self._target_occ
        self.cancel()
        return max(0, drop_amount)

    # ── info ──────────────────────────────────────────────────────────────────

    @property
    def pending(self) -> bool:
        return self._pending

    @property
    def seconds_remaining(self) -> float:
        if not self._pending:
            return 0.0
        return max(0.0, self.wait_time - (time.time() - self._window_start))

    @property
    def target_occ(self) -> int:
        return self._target_occ
