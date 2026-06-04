import json
import os

# Ensures the json is always created in the root folder, not inside the cam folders
ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(ROOT_DIR, "shared_state.json")

def update_authorized_count(count):
    with open(STATE_FILE, "w") as f:
        json.dump({"authorized_entries": count}, f)

def get_authorized_count():
    if not os.path.exists(STATE_FILE): return 0
    with open(STATE_FILE, "r") as f:
        try: return json.load(f).get("authorized_entries", 0)
        except: return 0