# ─── STATE ENGINE CORRECTION FOR backend/state.py ─────────────────────

import time

STATES = ["NORMAL", "UNDER_OCCUPIED", "SECURE", "OVER_OCCUPIED", "TAILGATING"]


def compute_alert_state(expected: int, occupancy: int) -> str:
    # Tailgating takes priority — someone inside who didn't authenticate
    if occupancy > expected:
        return "TAILGATING"

    total = max(expected, occupancy)

    if total == 0:
        return "NORMAL"
    if total == 1:
        return "UNDER_OCCUPIED"
    if expected == 2 and occupancy == 2:
        return "SECURE"
    
    return "OVER_OCCUPIED"


class SystemState:
    def __init__(self):
        self.expected_count:  int = 0
        self.occupancy_count: int = 0
        self.alert_state:     str = "NORMAL"
        self.active_emp_ids:  set = set() # 🌟 Correctly initialized in memory here!

    def recompute(self):
        # 1. Update the security alert state first
        self.alert_state = compute_alert_state(
            self.expected_count, self.occupancy_count
        )
        
        # 2. 🌟 CRITICAL RESET PATH: If room reaches true ground zero, flush identities!
        if self.expected_count == 0 and self.occupancy_count == 0:
            if self.active_emp_ids:
                print("[STATE-ENGINE] Room reached (0,0). Purging active tracking history for clean re-auth.")
                self.active_emp_ids.clear()

    def reset(self):
        self.expected_count  = 0
        self.occupancy_count = 0
        self.alert_state     = "NORMAL"
        self.active_emp_ids.clear()

    def snapshot(self) -> dict:
        return {
            "expected_count":  self.expected_count,
            "occupancy_count": self.occupancy_count,
            "alert_state":     self.alert_state,
            "active_sessions": list(self.active_emp_ids), # Forward to frontend UI
            "timestamp":       time.time(),
        }