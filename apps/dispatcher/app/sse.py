import asyncio
import json
from collections import defaultdict
from typing import Any

def format_sse(event_type: str, payload: dict[str, Any]) -> str:
    data = json.dumps(payload)
    return f"event: {event_type}\ndata: {data}\n\n"

class SSEManager:
    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue]] = defaultdict(list)

    async def subscribe(self, run_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._queues[run_id].append(q)
        return q

    def unsubscribe(self, run_id: str, queue: asyncio.Queue) -> None:
        if run_id in self._queues:
            try:
                self._queues[run_id].remove(queue)
            except ValueError:
                pass

    async def publish(self, run_id: str, event_type: str, payload: dict[str, Any]) -> None:
        event = {"event_type": event_type, "payload": payload}
        for q in list(self._queues.get(run_id, [])):
            await q.put(event)

sse_manager = SSEManager()
