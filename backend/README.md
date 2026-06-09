# SecureCam — Tailgating Detection System

## Architecture

```
┌──────────┐   POST /auth/entry     ┌─────────────┐   WebSocket   ┌──────────┐
│  CAM 1   │ ─────────────────────► │             │ ────────────► │          │
│ (entry   │                        │  FastAPI    │               │ Frontend │
│  auth)   │                        │  Backend    │               │ Dashboard│
└──────────┘   POST /occupancy/     │  :8000      │               └──────────┘
               update               │             │
┌──────────┐ ─────────────────────► │  Owns all   │
│  CAM 2   │                        │  state &    │
│ (room    │                        │  logic      │
│  count)  │                        └─────────────┘
└──────────┘
```

**Key design decisions:**
- Cameras are dumb senders. No state lives in the camera processes.
- Backend is the single source of truth.
- Auth count only increments on cam1 recognition. Decrements happen only after cam2 shows a 10-second persistent drop.
- Alerts and all logic are purely server-side.
- WebSocket pushes live state to all connected frontend clients.

---

## Setup

### 1. Backend

```bash
cd backend
pip install -r requirements.txt
mkdir -p data
uvicorn main:app --reload --port 8000
```

### 2. Cam1 (Authentication Camera)

```bash
pip install opencv-python ultralytics insightface requests
python -m cam1_client.main
```

### 3. Cam2 (Occupancy Camera)

```bash
pip install opencv-python ultralytics requests
python -m cam2_client.main
```

### 4. Frontend

```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
```

---

## Enrollment

### Via Web UI
1. Open the dashboard → **Enrollment** tab.
2. Fill in Employee ID, Full Name, Department, Role.
3. Click **Register Employee** — creates the record in the backend DB.
4. Then run the CLI to add face embeddings:

```bash
python -m cam1_client.enrollment_cli
```

The CLI will:
- Prompt for the same `emp_id` (must match what you created in UI).
- Open camera, guide you to capture 6 face samples.
- Check for duplicates against all existing employees.
- Upload embeddings to the backend.

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/occupancy/update` | Cam2 sends `{"count": N}` |
| POST | `/auth/entry` | Cam1 sends recognized person |
| POST | `/auth/exit` | Cam1 session close (optional) |
| GET | `/state` | Current full state snapshot |
| GET | `/logs?limit=N` | Audit log entries |
| POST | `/admin/reset` | Reset all counts to 0 |
| GET | `/enrollment/list` | List all employees (no embeddings) |
| POST | `/enrollment/create` | Create employee record |
| PUT | `/enrollment/{emp_id}` | Update name/dept/role |
| DELETE | `/enrollment/{emp_id}` | Remove employee |
| POST | `/enrollment/{emp_id}/embeddings` | Add face embedding |
| GET | `/enrollment/{emp_id}/embeddings` | Get embeddings for matching |
| WS | `/ws` | Live state push |

---

## Drop Logic

When cam2 count drops:
1. A 10-second window starts.
2. During the window, further drops update the target (lower) but do **not** reset the timer.
3. If occupancy rises back during the window, the drop is cancelled entirely.
4. After 10 seconds of persistent lower occupancy, auth count is decremented by the amount of the drop.

This prevents transient tracking glitches (someone briefly out of frame) from incorrectly decrementing the authorized count.
