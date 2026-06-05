import json
import os
import logging

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))

STATE_FILE = os.path.join(ROOT_DIR, "shared_state.json")
CENTRAL_LOG_FILE = os.path.join(ROOT_DIR, "central_security_audit.log")


# -------------------------
# State Management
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


def _save_state(state):

    with open(STATE_FILE, "w") as f:
        json.dump(state, f)


# -------------------------
# Authorized Count
# -------------------------

def increment_authorized_count():

    state = _load_state()

    state["authorized_count"] += 1

    _save_state(state)


def decrement_authorized_count():

    state = _load_state()

    state["authorized_count"] = max(
        0,
        state["authorized_count"] - 1
    )

    _save_state(state)


def get_authorized_count():

    state = _load_state()

    return state["authorized_count"]


# -------------------------
# Room Count
# -------------------------

def increment_room_count():

    state = _load_state()

    state["room_count"] += 1

    _save_state(state)


def decrement_room_count():

    state = _load_state()

    state["room_count"] = max(
        0,
        state["room_count"] - 1
    )

    _save_state(state)


def get_room_count():

    state = _load_state()

    return state["room_count"]


# -------------------------
# Reset Utility
# -------------------------

def reset_counts():

    _save_state({
        "authorized_count": 0,
        "room_count": 0
    })


# -------------------------
# Central Logger
# -------------------------

security_logger = logging.getLogger(
    "SecurityAudit"
)

if not security_logger.handlers:

    security_logger.setLevel(
        logging.INFO
    )

    file_handler = logging.FileHandler(
        CENTRAL_LOG_FILE
    )

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )

    file_handler.setFormatter(
        formatter
    )

    security_logger.addHandler(
        file_handler
    )


def write_security_log(message):

    security_logger.info(message)