import json
import tempfile
import unittest
from pathlib import Path

from mia_npc.engine import ConversationEngine, MemoryStore
from mia_npc.providers import DemoProvider


class FixedProvider:
    def __init__(self, response: str) -> None:
        self.response = response
        self.messages = None

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.messages = messages
        return self.response


def model_response(**overrides: object) -> str:
    response: dict[str, object] = {
        "dialogue": "I can do that.",
        "emotion": "warm",
        "intent": "reply",
        "memory_to_remember": None,
        "action": "none",
    }
    response.update(overrides)
    return json.dumps(response)


class ConversationEngineTests(unittest.TestCase):
    def test_demo_provider_runs_without_credentials(self) -> None:
        result = ConversationEngine(DemoProvider()).reply("Hi, Mia")
        self.assertIn("dialogue", result)
        self.assertEqual(result["emotion"], "warm")
        self.assertEqual(result["action"], "none")

    def test_remembers_player_approved_fact_and_reloads(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.json"
            engine = ConversationEngine(
                FixedProvider(
                    model_response(memory_to_remember="Player likes jazz music.")
                ),
                memory=MemoryStore(path),
            )
            engine.reply("Please remember: I like jazz music.")
            restored = MemoryStore(path)
            self.assertEqual(
                [item.text for item in restored.items],
                ["Player likes jazz music."],
            )

    def test_model_memory_suggestion_requires_explicit_player_request(self) -> None:
        engine = ConversationEngine(
            FixedProvider(model_response(memory_to_remember="Player likes jazz music."))
        )
        engine.reply("I like jazz music.")
        self.assertEqual(engine.memory.items, ())

    def test_non_string_action_is_rejected(self) -> None:
        engine = ConversationEngine(FixedProvider(model_response(action=["none"])))
        with self.assertRaisesRegex(ValueError, "Unsupported action"):
            engine.reply("Hello")

    def test_invalid_action_is_rejected(self) -> None:
        engine = ConversationEngine(FixedProvider(model_response(action="run_shell")))
        with self.assertRaisesRegex(ValueError, "Unsupported action"):
            engine.reply("Hello")

    def test_invalid_response_does_not_change_history(self) -> None:
        engine = ConversationEngine(FixedProvider("not JSON"))
        with self.assertRaisesRegex(ValueError, "valid JSON"):
            engine.reply("Hello")
        self.assertEqual(engine.history, [])

    def test_empty_and_oversized_messages_are_rejected(self) -> None:
        engine = ConversationEngine(DemoProvider())
        for message in (" ", "x" * 4001):
            with self.subTest(message_length=len(message)):
                with self.assertRaises(ValueError):
                    engine.reply(message)

    def test_history_is_bounded(self) -> None:
        engine = ConversationEngine(DemoProvider())
        for index in range(12):
            engine.reply(f"Message {index}")
        self.assertEqual(len(engine.history), 16)


if __name__ == "__main__":
    unittest.main()
