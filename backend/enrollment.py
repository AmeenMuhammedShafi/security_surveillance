"""
EnrollmentStore — persists employee records + face embeddings to JSON.
Embeddings are stored as lists of floats (serialization-friendly).
"""
import json
import os
import time
from pathlib import Path
from typing import Optional, List, Dict, Any

from models import EnrollmentCreate, EnrollmentUpdate


DATA_PATH = Path(os.environ.get("ENROLLMENT_DB", "data/enrollment.json"))


class EnrollmentStore:
    def __init__(self):
        DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        if not DATA_PATH.exists():
            DATA_PATH.write_text("{}")
        self._db: Dict[str, Any] = json.loads(DATA_PATH.read_text())

    def _save(self):
        DATA_PATH.write_text(json.dumps(self._db, indent=2))

    def all(self) -> List[dict]:
        return [
            {k: v for k, v in entry.items() if k != "embeddings"}
            for entry in self._db.values()
        ]

    def get(self, emp_id: str) -> Optional[dict]:
        return self._db.get(emp_id)

    def create(self, payload: EnrollmentCreate) -> dict:
        entry = {
            "emp_id":     payload.emp_id,
            "name":       payload.name,
            "department": payload.department,
            "role":       payload.role,
            "embeddings": [],
            "created_at": time.time(),
        }
        self._db[payload.emp_id] = entry
        self._save()
        return {k: v for k, v in entry.items() if k != "embeddings"}

    def update(self, emp_id: str, payload: EnrollmentUpdate) -> Optional[dict]:
        if emp_id not in self._db:
            return None
        entry = self._db[emp_id]
        if payload.name       is not None: entry["name"]       = payload.name
        if payload.department is not None: entry["department"] = payload.department
        if payload.role       is not None: entry["role"]       = payload.role
        self._save()
        return {k: v for k, v in entry.items() if k != "embeddings"}

    def delete(self, emp_id: str) -> bool:
        if emp_id not in self._db:
            return False
        del self._db[emp_id]
        self._save()
        return True

    def add_embedding(self, emp_id: str, embedding: List[float]):
        self._db[emp_id]["embeddings"].append(embedding)
        self._save()

    def all_with_embeddings(self) -> List[dict]:
        """For face recognition matching — includes embeddings."""
        return list(self._db.values())
