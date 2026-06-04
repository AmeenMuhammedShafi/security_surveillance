import time
import logging

# Configure audit logging
logging.basicConfig(
	filename='surveillance_audit.log',
	level=logging.INFO,
	format='%(asctime)s, %(levelname)s, %(message)s'
)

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

		if self.in_cooldown:
			if now - self.last_alert_time >= self.cooldown_time:
				self.in_cooldown = False
			else:
				return "COOLDOWN"

		if is_valid:
			self.violation_start_time = None
			self.state = "OK"
			return self.state

		if self.violation_start_time is None:
			self.violation_start_time = now

		if now - self.violation_start_time >= self.violation_threshold:
			self.state = "VIOLATION_ALERT"
			self.trigger_alert(stable_count)
		else:
			self.state = "VIOLATION_PENDING"
		return self.state

	def trigger_alert(self, count):
		self.in_cooldown = True
		self.last_alert_time = time.time()
		logging.info(f"ALERT_TRIGGERED, {self.state}, {count}, Occupancy violation")