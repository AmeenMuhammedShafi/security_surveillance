"""
SystemState — single mutable object owned by the backend.

Counts:
    expected_count  — incremented by cam1 each time a face is authenticated.
                      Decremented by drop controller after wait_time.
    occupancy_count — set by cam2's raw person count.
                      Decremented by drop controller after wait_time.

Alert states:
    NORMAL            — expected == 0 AND occupancy == 0
    UNDER_OCCUPIED    — expected == 1 OR occupancy == 1  (dual-auth requires exactly 2)
    SECURE            — expected == 2 AND occupancy == 2
    OVER_OCCUPIED     — expected > 2 OR occupancy > 2
    TAILGATING        — occupancy > expected (unauthorised person in room)
"""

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
    # total >= 3, or mismatch above 2
    return "OVER_OCCUPIED"


class SystemState:
    def __init__(self):
        self.expected_count:  int = 0
        self.occupancy_count: int = 0
        self.alert_state:     str = "NORMAL"

    def recompute(self):
        self.alert_state = compute_alert_state(
            self.expected_count, self.occupancy_count
        )

    def reset(self):
        self.expected_count  = 0
        self.occupancy_count = 0
        self.alert_state     = "NORMAL"

    def snapshot(self) -> dict:
        return {
            "expected_count":  self.expected_count,
            "occupancy_count": self.occupancy_count,
            "alert_state":     self.alert_state,
            "timestamp":       time.time(),
        }
        def evaluate_state(self):
            if self.occupancy_count > self.authorized_count:
                self.alert_state = "TAILGATING"
            elif self.authorized_count == 0 and self.occupancy_count == 0:
                self.alert_state = "NORMAL"
                if self.active_emp_ids:
                    print("[STATE] Room dropped to (0,0). Flushing active employee sessions for clean re-auth.")
                    self.active_emp_ids.clear() # 🌟 Board reset completed
                
            # 3. Dual-Authentication structural warning: Exactly 1 person registered
            elif self.authorized_count == 1 or self.occupancy_count == 1:
                self.alert_state = "UNDER_OCCUPIED"
            
            # 4. Perfect operational state: Exactly 2 people authenticated and inside
            elif self.authorized_count == 2 and self.occupancy_count == 2:
                self.alert_state = "SECURE"
            
            # 5. Over-crowding / Excess entry tracking
            else:
                self.alert_state = "OVER_OCCUPIED"
            
            return self.alert_state