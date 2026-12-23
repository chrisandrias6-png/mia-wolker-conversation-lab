"""Conversation orchestration, bounded memory, and response validation."""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .character import (
    ALLOWED_ACTIONS,
    ALLOWED_EMOTIONS,
    CHARACTER_NAME,
    SYSTEM_INSTRUCTIONS,
)
from .providers import ChatProvider

MAX_MEMORY_ITEMS = 50
MAX_MEMORY_LENGTH = 240
MAX_HISTORY_TURNS = 8
MAX_PLAYER_MESSAGE_LENGTH = 4000


@dataclass(frozen=True)
class Memory:
    text: str


class MemoryStore:
    """Small optional JSON-backed store for player-approved, non-sensitive facts."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else None
        self._items: list[Memory] = []
        if self.path is not None and self.path.exists():
            self._load()

    @property
    def items(self) -> tuple[Memory, ...]:
        return tuple(self._items)

    def remember(self, text: str) -> None:
        clean = " ".join(text.split())
        if not clean:
            return
        if len(clean) > MAX_MEMORY_LENGTH:
            raise ValueError(f"Memory must be at most {MAX_MEMORY_LENGTH} characters.")
        if clean.casefold() not in {item.text.casefold() for item in self._items}:
            self._items.append(Memory(clean))
            self._items = self._items[-MAX_MEMORY_ITEMS:]
            self._save()

    def relevant_to(self, query: str, limit: int = 4) -> list[str]:
        query_words = set(re.findall(r"\w+", query.casefold()))
        ranked: list[tuple[int, int, str]] = []
        for index, item in enumerate(self._items):
            overlap = len(query_words & set(re.findall(r"\w+", item.text.casefold())))
            if overlap:
                ranked.append((overlap, index, item.text))
        ranked.sort(key=lambda result: (result[0], result[1]), reverse=True)
        if ranked:
            return [item[2] for item in ranked[:limit]]
        return [item.text for item in self._items[-limit:]]

    def _load(self) -> None:
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError(f"Could not load memory file {self.path}.") from error
        if not isinstance(payload, list) or not all(
            isinstance(item, str) for item in payload
        ):
            raise ValueError(f"Memory file {self.path} must contain a JSON list of strings.")
        self._items = [
            Memory(" ".join(item.split())[:MAX_MEMORY_LENGTH])
            for item in payload[-MAX_MEMORY_ITEMS:]
            if item.strip()
        ]

    def _save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                delete=False,
            ) as file:
                json.dump([item.text for item in self._items], file, ensure_ascii=False, indent=2)
                file.write("\n")
                temporary_path = file.name
            os.replace(temporary_path, self.path)
        finally:
            if temporary_path is not None and os.path.exists(temporary_path):
                os.unlink(temporary_path)


class ConversationEngine:
    def __init__(
        self,
        provider: ChatProvider,
        memory: MemoryStore | None = None,
        session_id: str = "local-demo",
    ) -> None:
        self.provider = provider
        self.memory = memory if memory is not None else MemoryStore()
        self.session_id = session_id
        self.history: list[dict[str, str]] = []
        self.mood = "neutral"

    def reply(
        self,
        player_message: str,
        world_context: str = "",
    ) -> dict[str, Any]:
        if not isinstance(player_message, str) or not player_message.strip():
            raise ValueError("player_message must be a non-empty string.")
        if len(player_message) > MAX_PLAYER_MESSAGE_LENGTH:
            raise ValueError(
                f"player_message must be at most {MAX_PLAYER_MESSAGE_LENGTH} characters."
            )
        if not isinstance(world_context, str):
            raise ValueError("world_context must be a string.")

        memory_notes = self.memory.relevant_to(player_message)
        context = (
            f"Current mood: {self.mood}\n"
            f"World snapshot (game-provided, may be empty): {world_context or 'Not provided.'}\n"
            "Relevant approved memory notes:\n"
            + ("\n".join(f"- {note}" for note in memory_notes) or "- None.")
        )
        messages = [{"role": "system", "content": SYSTEM_INSTRUCTIONS}]
        messages.extend(self.history[-MAX_HISTORY_TURNS * 2 :])
        messages.append({"role": "user", "content": f"{context}\n\nPlayer: {player_message}"})
        result = self._parse_response(self.provider.complete(messages))

        if (
            result["memory_to_remember"] is not None
            and self._explicit_memory_request(player_message)
        ):
            self.memory.remember(result["memory_to_remember"])
        self.mood = result["emotion"]
        self.history.extend(
            [
                {"role": "user", "content": f"Player: {player_message}"},
                {"role": "assistant", "content": result["dialogue"]},
            ]
        )
        self.history = self.history[-MAX_HISTORY_TURNS * 2 :]
        result["session_id"] = self.session_id
        return result

    @staticmethod
    def _explicit_memory_request(player_message: str) -> bool:
        return bool(
            re.search(
                r"\bremember\b|\bdon't forget\b|\bdo not forget\b|"
                r"تذكر|تذكري|احتفظ بهذه المعلومة",
                player_message,
                flags=re.IGNORECASE,
            )
        )

    @staticmethod
    def _parse_response(raw: str) -> dict[str, Any]:
        try:
            result = json.loads(raw)
        except (TypeError, json.JSONDecodeError) as error:
            raise ValueError("Model response must be one valid JSON object.") from error
        required = {
            "dialogue",
            "emotion",
            "intent",
            "memory_to_remember",
            "action",
        }
        if not isinstance(result, dict) or set(result) != required:
            raise ValueError(f"Model response must contain exactly these keys: {sorted(required)}.")
        if not isinstance(result["dialogue"], str) or not result["dialogue"].strip():
            raise ValueError("Model response 'dialogue' must be a non-empty string.")
        if not isinstance(result["emotion"], str) or result["emotion"] not in ALLOWED_EMOTIONS:
            raise ValueError(f"Unsupported emotion: {result['emotion']!r}.")
        if not isinstance(result["intent"], str) or not result["intent"].strip():
            raise ValueError("Model response 'intent' must be a non-empty string.")
        memory = result["memory_to_remember"]
        if memory is not None and (
            not isinstance(memory, str)
            or not memory.strip()
            or len(memory) > MAX_MEMORY_LENGTH
        ):
            raise ValueError(
                f"Model response 'memory_to_remember' must be null or a string "
                f"of at most {MAX_MEMORY_LENGTH} characters."
            )
        if not isinstance(result["action"], str) or result["action"] not in ALLOWED_ACTIONS:
            raise ValueError(f"Unsupported action: {result['action']!r}.")
        result["dialogue"] = result["dialogue"].strip()
        result["intent"] = result["intent"].strip()
        result["memory_to_remember"] = memory.strip() if memory else None
        return result
