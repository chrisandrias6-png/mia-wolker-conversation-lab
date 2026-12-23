# Unreal Engine integration

The prototype exposes a local JSON endpoint so a UE client can send dialogue and a game-authored world snapshot without coupling game code to a specific LLM SDK.

## Start the development server

```bash
python -m mia_npc.server
```

The server binds to `127.0.0.1:8000` and accepts `POST /chat`.

### Request

```json
{
  "message": "Want to walk for a bit?",
  "world_context": "Location: Astoria; time: evening; weather: clear"
}
```

Keep the world snapshot short and factual. It should come from authoritative game state, not from prior model output.

### Response

```json
{
  "dialogue": "Maybe after I finish these notes. The evening's nice, though.",
  "emotion": "warm",
  "intent": "consider_suggestion",
  "memory_to_remember": null,
  "action": "suggest_walk",
  "session_id": "local-demo"
}
```

UE should display `dialogue`, map `emotion` to authored animation/voice parameters, and independently validate `action` before executing it. `intent` is descriptive text, not an instruction. The game must never execute code or arbitrary tool calls from the model.

## Unreal client outline

Use UE's HTTP module to send a UTF-8 JSON request from a game subsystem. Parse the JSON response on success, validate each field against the game's own enums, and marshal UI/animation updates back to the game thread. Handle timeouts, non-2xx responses, and invalid JSON as visible NPC/service errors; do not show a fabricated successful reply.

The local server binds to loopback and is intended for same-machine development only. A Colab runtime cannot be reached at `127.0.0.1` from a developer's PC or game build. For Colab experiments, interact with the notebook itself; for UE integration, run this backend locally or deploy it behind authenticated HTTPS. Do not expose the unauthenticated development server to the public internet.
