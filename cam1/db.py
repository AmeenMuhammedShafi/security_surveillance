import numpy as np
import json
import os

DB_PATH = "face_db.json"


def load_db():
    if not os.path.exists(DB_PATH):
        return {}

    with open(DB_PATH, "r") as f:
        data = json.load(f)

    for k in data:
        data[k]["embedding"] = np.array(data[k]["embedding"])

    return data


def save_db(db):
    out = {}

    for k, v in db.items():
        out[k] = {
            "embedding": v["embedding"].tolist()
        }

    with open(DB_PATH, "w") as f:
        json.dump(out, f)