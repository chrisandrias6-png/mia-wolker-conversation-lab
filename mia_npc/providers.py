"""Language-model provider adapters."""

from __future__ import annotations

import json
import os
import re
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


Message = dict[str, str]


class ChatProvider(Protocol):
    def complete(self, messages: list[Message]) -> str:
        """Return the assistant message content as text."""


class DemoProvider:
    """A deterministic, no-key provider for testing the full conversation flow."""

    def complete(self, messages: list[Message]) -> str:
        latest = next(
            (item["content"] for item in reversed(messages) if item["role"] == "user"),
            "",
        )
        player_text = latest.partition("Player:")[2].strip() or latest.strip()
        lowered = player_text.casefold()

        if any(word in lowered for word in ("remember", "تذكر", "تذكري")):
            dialogue = "I can keep a short note of that for our next conversation."
            emotion = "warm"
            intent = "acknowledge_memory_request"
            memory = player_text.partition(":")[2].strip()
            if not memory:
                match = re.search(
                    r"(?:please\s+)?remember(?:\s+that)?|تذكري|تذكر",
                    player_text,
                    flags=re.IGNORECASE,
                )
                memory = player_text[match.end() :].strip(" \t:,-.") if match else ""
            memory = memory or None
        elif any(word in lowered for word in ("hello", "hi", "hey", "مرحبا", "أهلا")):
            dialogue = "Hey. I was just sorting out notes for a story about Queens."
            emotion = "warm"
            intent = "greet"
            memory = None
        elif "?" in player_text or "؟" in player_text:
            dialogue = "I'm still figuring that out, but I can tell you what I know so far."
            emotion = "curious"
            intent = "answer_question"
            memory = None
        else:
            dialogue = "That gives me something to think about. What brought it up?"
            emotion = "neutral"
            intent = "continue_conversation"
            memory = None

        return json.dumps(
            {
                "dialogue": dialogue,
                "emotion": emotion,
                "intent": intent,
                "memory_to_remember": memory,
                "action": "none",
            },
            ensure_ascii=False,
        )


class OpenAICompatibleProvider:
    """Call an OpenAI-compatible chat-completions API using the standard library."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout: float = 45,
    ) -> None:
        if not api_key.strip():
            raise ValueError("An API key is required for the remote provider.")
        if not model.strip():
            raise ValueError("A model name is required for the remote provider.")
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def complete(self, messages: list[Message]) -> str:
        endpoint = f"{self.base_url}/chat/completions"
        body = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "temperature": 0.7,
            }
        ).encode("utf-8")
        request = Request(
            endpoint,
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            raise RuntimeError(
                f"Chat provider returned HTTP {error.code}."
            ) from error
        except URLError as error:
            raise RuntimeError(f"Could not reach chat provider: {error.reason}") from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RuntimeError("Chat provider returned invalid JSON.") from error

        try:
            content = payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise RuntimeError(
                "Chat provider response is missing choices[0].message.content."
            ) from error
        if isinstance(content, str) and content.strip():
            return content
        if isinstance(content, list):
            text = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            )
            if text.strip():
                return text
        raise RuntimeError("Chat provider returned empty assistant content.")


def provider_from_environment() -> ChatProvider:
    """Use a remote provider when configured; otherwise keep the demo runnable."""
    api_key = os.getenv("MIA_API_KEY")
    model = os.getenv("MIA_MODEL")
    if not api_key and not model:
        return DemoProvider()
    if not api_key or not model:
        raise ValueError("Set both MIA_API_KEY and MIA_MODEL, or neither.")
    return OpenAICompatibleProvider(
        api_key=api_key,
        model=model,
        base_url=os.getenv("MIA_API_BASE_URL", "https://api.openai.com/v1"),
    )
