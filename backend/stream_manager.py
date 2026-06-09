"""
StreamManager

Camera clients POST JPEG frames to /stream/push/{cam_id}.
Frontend clients subscribe via GET /stream/{cam_id} (MJPEG).

Each cam_id has a queue; subscribers get frames as they arrive.
If no frame has been pushed yet, subscribers wait.
"""

import asyncio
from typing import AsyncIterator


class StreamManager:
    def __init__(self):
        # cam_id -> latest frame bytes
        self._frames: dict[str, bytes] = {}
        # cam_id -> list of asyncio.Event for waiting subscribers
        self._events: dict[str, asyncio.Event] = {}

    def _ensure(self, cam_id: str):
        if cam_id not in self._events:
            self._events[cam_id] = asyncio.Event()

    def push_frame(self, cam_id: str, jpeg_bytes: bytes):
        self._ensure(cam_id)
        self._frames[cam_id] = jpeg_bytes
        self._events[cam_id].set()
        self._events[cam_id].clear()

    async def subscribe(self, cam_id: str) -> AsyncIterator[bytes]:
        self._ensure(cam_id)
        while True:
            # If we have a frame, yield it immediately; otherwise wait
            if cam_id in self._frames:
                yield self._frames[cam_id]
            await asyncio.wait_for(
                self._events[cam_id].wait(),
                timeout=5.0
            )
