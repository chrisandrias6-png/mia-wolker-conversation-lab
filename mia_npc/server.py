"""Minimal localhost JSON API for Unreal Engine development experiments."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

from .engine import ConversationEngine, MemoryStore
from .providers import provider_from_environment

MAX_REQUEST_BYTES = 16_384


class MiaRequestHandler(BaseHTTPRequestHandler):
    engine: ConversationEngine

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/chat":
            self._send_json(404, {"error": "Not found."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length."})
            return
        if length <= 0 or length > MAX_REQUEST_BYTES:
            self._send_json(413, {"error": "Request body must be between 1 and 16384 bytes."})
            return
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Request body must be valid UTF-8 JSON."})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "Request body must be a JSON object."})
            return
        message = payload.get("message")
        world_context = payload.get("world_context", "")
        if not isinstance(message, str) or not message.strip():
            self._send_json(400, {"error": "message must be a non-empty string."})
            return
        if len(message) > 4000:
            self._send_json(400, {"error": "message must be at most 4000 characters."})
            return
        if not isinstance(world_context, str):
            self._send_json(400, {"error": "world_context must be a string."})
            return
        try:
            result = self.engine.reply(
                message,
                world_context=world_context,
            )
        except ValueError as error:
            self._send_json(502, {"error": f"Invalid model response: {error}"})
            return
        except RuntimeError as error:
            self._send_json(502, {"error": str(error)})
            return
        self._send_json(200, result)

    def log_message(self, format: str, *args: object) -> None:
        super().log_message(format, *args)

    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    handler = MiaRequestHandler
    handler.engine = ConversationEngine(
        provider=provider_from_environment(),
        memory=MemoryStore(os.getenv("MIA_MEMORY_PATH", "mia_memory.json")),
    )
    server = HTTPServer(("127.0.0.1", 8000), handler)
    print("Mia API listening on http://127.0.0.1:8000/chat")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Mia API.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
