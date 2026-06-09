"""
cam1_client/identity_memory.py

Per-track identity accumulator.

Problem it solves:
  Face recognition on individual frames is noisy — the same person can
  momentarily return "UNKNOWN" due to pose, motion blur, or occlusion.
  IdentityMemory votes across recent recognitions per track ID and only
  commits to a stable identity once enough evidence has accumulated.

  Once a track is committed to a non-UNKNOWN identity it stays there
  for the lifetime of the track, preventing oscillation.

Design:
  - Each track_id has a vote counter: {identity: count}
  - A stable identity is declared when one identity has VOTE_THRESHOLD votes
    AND leads the second-best candidate by MIN_LEAD votes.
  - After STALE_SECONDS with no update a track is evicted to free memory.
"""

import time
from collections import defaultdict


VOTE_THRESHOLD = 4      # minimum votes to commit
MIN_LEAD       = 2      # must lead nearest rival by this many votes
STALE_SECONDS  = 30.0   # evict tracks idle for this long


class IdentityMemory:
    def __init__(self):
        # track_id -> {"votes": {identity: int}, "committed": str|None, "last_seen": float}
        self._tracks: dict[int, dict] = {}

    # ── public API ────────────────────────────────────────────────────────────

    def update(self, track_id: int, identity: str, confidence: float):
        """
        Record one recognition result for a track.
        identity should be an emp_id string, or "UNKNOWN".
        """
        self._evict_stale()
        if track_id not in self._tracks:
            self._tracks[track_id] = {
                "votes":     defaultdict(int),
                "committed": None,
                "last_seen": time.time(),
            }

        rec = self._tracks[track_id]
        rec["last_seen"] = time.time()

        # Once committed, ignore further votes (prevents flip-flopping)
        if rec["committed"] is not None:
            return

        rec["votes"][identity] += 1
        self._try_commit(track_id)

    def get_stable_identity(self, track_id: int) -> str:
        """
        Returns the committed identity for this track, or "UNKNOWN" if
        not yet stable.
        """
        rec = self._tracks.get(track_id)
        if rec is None:
            return "UNKNOWN"
        return rec["committed"] or "UNKNOWN"

    def clear_track(self, track_id: int):
        self._tracks.pop(track_id, None)

    # ── internals ─────────────────────────────────────────────────────────────

    def _try_commit(self, track_id: int):
        rec   = self._tracks[track_id]
        votes = rec["votes"]
        if not votes:
            return

        sorted_ids = sorted(votes, key=votes.__getitem__, reverse=True)
        best       = sorted_ids[0]
        best_count = votes[best]

        if best_count < VOTE_THRESHOLD:
            return

        second_count = votes[sorted_ids[1]] if len(sorted_ids) > 1 else 0
        if best_count - second_count < MIN_LEAD:
            return

        # Commit — but only non-UNKNOWN identities lock the track
        if best != "UNKNOWN":
            rec["committed"] = best

    def _evict_stale(self):
        now  = time.time()
        dead = [tid for tid, r in self._tracks.items()
                if now - r["last_seen"] > STALE_SECONDS]
        for tid in dead:
            del self._tracks[tid]
