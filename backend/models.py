from pydantic import BaseModel, Field
from typing import Optional, List


class OccupancyUpdate(BaseModel):
    count: int = Field(..., ge=0, description="Current raw person count from cam2")
    cam_id: str = "cam2"


class AuthEntry(BaseModel):
    emp_id: str
    name: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    track_id: Optional[int] = None


class AuthExit(BaseModel):
    emp_id: str
    track_id: Optional[int] = None


class EnrollmentCreate(BaseModel):
    emp_id: str
    name: str
    department: Optional[str] = None
    role: Optional[str] = None


class EnrollmentUpdate(BaseModel):
    name: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None
