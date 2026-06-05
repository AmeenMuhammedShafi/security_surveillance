import numpy as np
import json
import os

DB_PATH = "face_db.json"


def load_db():
    if not os.path.exists(DB_PATH):
        return {}

    with open(DB_PATH, "r") as f:
        data = json.load(f)

    for user in data:
        data[user]["embeddings"] = [
            np.array(e)
            for e in data[user]["embeddings"]
        ]

    return data


def save_db(db):
    out = {}

    for user, data in db.items():
        out[user] = {
            "embeddings": [
                e.tolist()
                for e in data["embeddings"]
            ]
        }

    with open(DB_PATH, "w") as f:
        json.dump(out, f, indent=4)