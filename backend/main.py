"""
SecureCam Backend

Cam1  →  POST /auth/entry          increments expected_count
Cam2  →  POST /occupancy/update    updates occupancy_count

Drop logic (30 s wait):
  When cam2 count drops and stays dropped for 30 s:
    expected_count  -= drop_amount
    occupancy_count -= drop_amount

State machine (recomputed after every mutation):
    NORMAL         expected==0, occupancy==0
    UNDER_OCCUPIED max(expected,occupancy)==1
    SECURE         expected==2, occupancy==2
    OVER_OCCUPIED  either > 2
    TAILGATING     occupancy > expected

Camera streams:
    GET /stream/cam1   MJPEG stream (annotated)
    GET /stream/cam2   MJPEG stream (annotated)
"""

import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from state       import SystemState
from drop_controller import DropController
from enrollment  import EnrollmentStore
from logger      import AuditLogger
from models      import OccupancyUpdate, AuthEntry, EnrollmentCreate, EnrollmentUpdate
from websocket_manager import WebSocketManager
from stream_manager import StreamManager


# ─── singletons ──────────────────────────────────────────────────────────────

system_state    = SystemState()
drop_ctrl       = DropController(wait_time=30.0)
enrollment      = EnrollmentStore()
audit           = AuditLogger()
ws_manager      = WebSocketManager()
stream_manager  = StreamManager()


# ─── lifespan ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    asyncio.create_task(_background_tick())
    yield


app = FastAPI(title="SecureCam API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── background tick ──────────────────────────────────────────────────────────

async def _background_tick():
    while True:
        await asyncio.sleep(0.5)
        drop_amount = drop_ctrl.tick()
        if drop_amount and drop_amount > 0:
            old_exp = system_state.expected_count
            old_occ = system_state.occupancy_count
            system_state.expected_count  = max(0, system_state.expected_count  - drop_amount)
            system_state.occupancy_count = max(0, system_state.occupancy_count - drop_amount)
            audit.log(
                "DROP_APPLIED",
                f"drop={drop_amount} | "
                f"expected {old_exp}→{system_state.expected_count} | "
                f"occupancy {old_occ}→{system_state.occupancy_count}"
            )
            await _recompute_and_push()


# ─── helpers ──────────────────────────────────────────────────────────────────

async def _recompute_and_push():
    old_state = system_state.alert_state
    system_state.recompute()

    if system_state.alert_state != old_state:
        audit.log(
            "STATE_CHANGE",
            f"{old_state} → {system_state.alert_state} | "
            f"expected={system_state.expected_count} "
            f"occupancy={system_state.occupancy_count}"
        )
        if system_state.alert_state == "TAILGATING":
            audit.log(
                "SECURITY_VIOLATION",
                f"Tailgating — occupancy={system_state.occupancy_count} "
                f"expected={system_state.expected_count}"
            )

    snap = system_state.snapshot()
    snap["drop_pending"]           = drop_ctrl.pending
    snap["drop_seconds_remaining"] = round(drop_ctrl.seconds_remaining, 1)
    snap["drop_target_occ"]        = drop_ctrl.target_occ
    snap["recent_logs"]            = audit.recent(30)
    await ws_manager.broadcast(snap)


# ─── CAM2 — occupancy ─────────────────────────────────────────────────────────

@app.post("/occupancy/update")
async def update_occupancy(payload: OccupancyUpdate):
    raw = max(0, payload.count)
    cur = system_state.occupancy_count

    if raw > cur:
        system_state.occupancy_count = raw
        drop_ctrl.cancel()
        audit.log("OCCUPANCY_UP", f"cam2: {cur} → {raw}")
        await _recompute_and_push()

    elif raw < cur:
        drop_ctrl.register_drop(current_occ=cur, new_occ=raw)
        # Don't update occupancy_count yet — wait for drop to confirm
        snap = system_state.snapshot()
        snap["drop_pending"]           = drop_ctrl.pending
        snap["drop_seconds_remaining"] = round(drop_ctrl.seconds_remaining, 1)
        snap["drop_target_occ"]        = drop_ctrl.target_occ
        snap["recent_logs"]            = audit.recent(30)
        await ws_manager.broadcast(snap)

    else:
        drop_ctrl.heartbeat(raw)

    return {"status": "ok"}


# ─── CAM1 — auth entry ────────────────────────────────────────────────────────
"""
@app.post("/auth/entry")
async def auth_entry(payload: AuthEntry):
    system_state.expected_count += 1
    audit.log(
        "AUTH_ENTRY",
        f"emp_id={payload.emp_id} name={payload.name} "
        f"conf={payload.confidence:.2f} | "
        f"expected now {system_state.expected_count}"
    )
    await _recompute_and_push()
    return {"status": "ok", "expected_count": system_state.expected_count}
"""
@app.post("/auth/entry")
async def auth_entry(payload: AuthEntry):
    """
    Handles entry requests from Cam1.
    Blocks duplicate scans within the same active room session flight.
    """
    # 1. Initialize tracking pool dynamically if not yet declared in system_state
    if not hasattr(system_state, 'active_emp_ids'):
        system_state.active_emp_ids = set()

    # 2. Strict anti-spoof check: Reject if employee already checked into current flight
    if payload.emp_id in system_state.active_emp_ids:
        print(f"[AUTH_REJECT] Blocked duplicate scan for: {payload.emp_id}")
        current_count = getattr(system_state, "expected_count", getattr(system_state, "authorized_count", 0))
        return {
            "status": "already_active", 
            "expected_count": current_count,
            "message": "Employee credential already active in current session."
        }

    # 3. Secure first-time check-in registration
    if hasattr(system_state, "expected_count"):
        system_state.expected_count += 1
    elif hasattr(system_state, "authorized_count"):
        system_state.authorized_count += 1
        
    system_state.active_emp_ids.add(payload.emp_id)

    # 4. Extract active count safely for log mapping
    current_count = getattr(system_state, "expected_count", getattr(system_state, "authorized_count", 0))
    
    # Use 'audit' explicitly to resolve your Pylance undefined error
    audit.log(
        "AUTH_ENTRY",
        f"emp_id={payload.emp_id} name={payload.name} "
        f"conf={payload.confidence:.2f} | "
        f"expected now {current_count}"
    )
    
    # 5. Execute your live state recalculation and broadcast values to frontend
    await _recompute_and_push()
    return {"status": "ok", "expected_count": current_count}

# ─── CAMERA STREAMS ───────────────────────────────────────────────────────────

@app.post("/stream/push/{cam_id}")
async def push_frame(cam_id: str, request_body: dict):
    """
    Camera clients POST JPEG frames as base64 here.
    Frontend reads from GET /stream/{cam_id}.
    """
    import base64
    frame_b64 = request_body.get("frame")
    if not frame_b64:
        raise HTTPException(400, "No frame")
    frame_bytes = base64.b64decode(frame_b64)
    stream_manager.push_frame(cam_id, frame_bytes)
    return {"status": "ok"}


@app.get("/stream/{cam_id}")
async def mjpeg_stream(cam_id: str):
    async def generate():
        async for frame in stream_manager.subscribe(cam_id):
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n"
                + frame +
                b"\r\n"
            )
    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


# ─── ENROLLMENT ───────────────────────────────────────────────────────────────

@app.get("/enrollment/list")
async def list_employees():
    return enrollment.all()


@app.post("/enrollment/create")
async def create_employee(payload: EnrollmentCreate):
    if enrollment.get(payload.emp_id):
        raise HTTPException(400, f"Employee {payload.emp_id} already exists")
    entry = enrollment.create(payload)
    audit.log("ENROLLMENT_CREATE", f"emp_id={payload.emp_id} name={payload.name}")
    return entry


@app.put("/enrollment/{emp_id}")
async def update_employee(emp_id: str, payload: EnrollmentUpdate):
    entry = enrollment.update(emp_id, payload)
    if not entry:
        raise HTTPException(404, "Employee not found")
    audit.log("ENROLLMENT_UPDATE", f"emp_id={emp_id}")
    return entry


@app.delete("/enrollment/{emp_id}")
async def delete_employee(emp_id: str):
    if not enrollment.delete(emp_id):
        raise HTTPException(404, "Employee not found")
    audit.log("ENROLLMENT_DELETE", f"emp_id={emp_id}")
    return {"status": "deleted"}


@app.post("/enrollment/{emp_id}/embeddings")
async def add_embedding(emp_id: str, payload: dict):
    if not enrollment.get(emp_id):
        raise HTTPException(404, "Employee not found")
    enrollment.add_embedding(emp_id, payload["embedding"])
    audit.log("ENROLLMENT_EMBEDDING", f"emp_id={emp_id}")
    return {"status": "ok", "count": len(enrollment.get(emp_id)["embeddings"])}


@app.get("/enrollment/{emp_id}/embeddings")
async def get_embeddings(emp_id: str):
    entry = enrollment.get(emp_id)
    if not entry:
        raise HTTPException(404, "Employee not found")
    return {"emp_id": emp_id, "embeddings": entry["embeddings"]}


# ─── STATE / ADMIN ────────────────────────────────────────────────────────────

@app.get("/state")
async def get_state():
    snap = system_state.snapshot()
    snap["drop_pending"]           = drop_ctrl.pending
    snap["drop_seconds_remaining"] = round(drop_ctrl.seconds_remaining, 1)
    snap["drop_target_occ"]        = drop_ctrl.target_occ
    snap["recent_logs"]            = audit.recent(30)
    return snap


@app.post("/admin/reset")
async def admin_reset():
    system_state.reset()
    drop_ctrl.cancel()
    audit.log("ADMIN_RESET", "all counts zeroed")
    await _recompute_and_push()
    return {"status": "reset"}


@app.get("/logs")
async def get_logs(limit: int = 200):
    return audit.recent(limit)


# ─── WEBSOCKET ────────────────────────────────────────────────────────────────

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        snap = system_state.snapshot()
        snap["drop_pending"]           = drop_ctrl.pending
        snap["drop_seconds_remaining"] = round(drop_ctrl.seconds_remaining, 1)
        snap["drop_target_occ"]        = drop_ctrl.target_occ
        snap["recent_logs"]            = audit.recent(30)
        await ws.send_json(snap)
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
