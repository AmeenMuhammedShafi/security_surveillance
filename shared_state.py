import json
import os
import logging

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))

STATE_FILE = os.path.join(ROOT_DIR, "shared_state.json")
CENTRAL_LOG_FILE = os.path.join(ROOT_DIR, "central_security_audit.log")


# -------------------------
# SAFE LOAD
# -------------------------

def _load_state():
    if not os.path.exists(STATE_FILE):
        return {
            "authorized_count": 0,
            "room_count": 0
        }

    try:
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    except:
        return {
            "authorized_count": 0,
            "room_count": 0
        }


# -------------------------
# SAFE FIELD UPDATE
# -------------------------

def _update_field(key, value):
    state = _load_state()
    state[key] = value
    _save_state(state)


def _save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


# -------------------------
# AUTH (CAM1)
# -------------------------

def increment_authorized_count():
    state = _load_state()
    state["authorized_count"] += 1
    _save_state(state)


def decrement_authorized_count():
    state = _load_state()
    state["authorized_count"] = max(0, state["authorized_count"] - 1)
    _save_state(state)


def get_authorized_count():
    return _load_state()["authorized_count"]


# -------------------------
# ROOM (CAM2 writes THIS ONLY)
# -------------------------

def set_room_count(value):
    _update_field("room_count", int(value))


def get_room_count():
    return _load_state()["room_count"]


def reset_counts():
    _save_state({
        "authorized_count": 0,
        "room_count": 0
    })


# -------------------------
# LOGGING
# -------------------------

security_logger = logging.getLogger("SecurityAudit")

if not security_logger.handlers:
    security_logger.setLevel(logging.INFO)

    file_handler = logging.FileHandler(CENTRAL_LOG_FILE)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )

    file_handler.setFormatter(formatter)
    security_logger.addHandler(file_handler)


def write_security_log(message):
    security_logger.info(message)

def decrement_authorized_count_by(value):
    state = _load_state()
    state["authorized_count"] = max(0, state.get("authorized_count", 0) - int(value))
    _save_state(state)