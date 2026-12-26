"""WebSocket hub. Request handlers run in worker threads, so `publish` hands the
message to the event loop instead of awaiting it.

One hub lives in one process. To run several backend processes, put Redis
pub/sub behind `publish`.
"""
import asyncio
import json
from dataclasses import dataclass

from fastapi import WebSocket


@dataclass(eq=False)
class Client:
    socket: WebSocket
    user_id: int | None
    role: str | None


class Hub:
    def __init__(self) -> None:
        self.clients: set[Client] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    def publish(self, message: dict, user_id: int | None = None, role: str | None = None) -> None:
        """Without `user_id` or `role` the message goes to everyone connected."""
        if self.loop is None or not self.clients:
            return
        text = json.dumps(message, default=str)
        targets = [c for c in list(self.clients)
                   if (user_id is None or c.user_id == user_id) and (role is None or c.role == role)]
        for client in targets:
            asyncio.run_coroutine_threadsafe(self._send(client, text), self.loop)

    async def _send(self, client: Client, text: str) -> None:
        try:
            await asyncio.wait_for(client.socket.send_text(text), timeout=5)
        except Exception:  # a closed or stuck connection must not affect the others
            self.clients.discard(client)


hub = Hub()
