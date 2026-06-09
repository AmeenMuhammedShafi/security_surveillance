"""
AuditLogger — writes to file and keeps a ring buffer for the frontend.
"""
import logging
import time
import os
from collections import deque
from pathlib import Path
from typing import List

LOG_PATH = Path(os.environ.get("AUDIT_LOG", "data/audit.log"))


class AuditLogger:
    def __init__(self, max_buffer: int = 500):
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        self._buffer: deque = deque(maxlen=max_buffer)

        self._logger = logging.getLogger("securecam.audit")
        if not self._logger.handlers:
            self._logger.setLevel(logging.INFO)
            h = logging.FileHandler(LOG_PATH)
            h.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
            self._logger.addHandler(h)

    def log(self, event: str, detail: str = ""):
        ts  = time.time()
        msg = f"{event} | {detail}"
        self._logger.info(msg)
        self._buffer.append({
            "ts":    ts,
            "event": event,
            "detail": detail,
        })

    def recent(self, n: int = 50) -> List[dict]:
        items = list(self._buffer)
        return items[-n:]
