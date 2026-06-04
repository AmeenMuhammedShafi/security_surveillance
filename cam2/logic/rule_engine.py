import time


class RuleEngine:
    def __init__(self, violation_threshold=3.0, cooldown_time=10.0):
        self.violation_threshold = violation_threshold
        self.cooldown_time = cooldown_time

        self.violation_start_time = None
        self.in_cooldown = False
        self.last_alert_time = 0

        self.state = "OK"

    def update(self, stable_count):
        now = time.time()

        is_valid = (stable_count == 0 or stable_count == 2)

        # cooldown handling
        if self.in_cooldown:
            if now - self.last_alert_time >= self.cooldown_time:
                self.in_cooldown = False

        if self.in_cooldown:
            self.state = "COOLDOWN"
            return self.state

        # valid state resets violation
        if is_valid:
            self.violation_start_time = None
            self.state = "OK"
            return self.state

        # violation tracking
        if self.violation_start_time is None:
            self.violation_start_time = now

        violation_duration = now - self.violation_start_time

        if violation_duration >= self.violation_threshold:
            self.trigger_alert()
            self.state = "VIOLATION_ALERT"
        else:
            self.state = "VIOLATION_PENDING"

        return self.state

    def trigger_alert(self):
        self.in_cooldown = True
        self.last_alert_time = time.time()

        print("🚨 ALERT: Occupancy violation detected!")