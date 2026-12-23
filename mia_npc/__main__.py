"""Interactive command-line demo."""

from .engine import ConversationEngine, MemoryStore
from .providers import provider_from_environment


def main() -> None:
    engine = ConversationEngine(
        provider=provider_from_environment(),
        memory=MemoryStore("mia_memory.json"),
    )
    print("Mia conversation demo. Type /quit to stop.")
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if message.casefold() in {"/quit", "/exit"}:
            break
        if not message:
            continue
        result = engine.reply(message)
        print(f"Mia [{result['emotion']}]: {result['dialogue']}")
        if result["action"] != "none":
            print(f"Suggested game action: {result['action']}")


if __name__ == "__main__":
    main()
