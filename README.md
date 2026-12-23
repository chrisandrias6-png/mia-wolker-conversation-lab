# Mia Wolker Conversation Lab

A small, reproducible conversational NPC system for **Mia Wolker**, a fictional character. It runs in Google Colab or locally, works out of the box without an API key, and can optionally use any OpenAI-compatible chat-completions endpoint.

The prototype combines a character brief, bounded conversation history, optional persistent memories, a supplied world snapshot, structured dialogue output, and a validated action allowlist. It does not train a foundation model or claim that an NPC is a real person.

## Run it in Google Colab

Open [`notebooks/Mia_Wolker_Conversation_Lab.ipynb`](notebooks/Mia_Wolker_Conversation_Lab.ipynb) in Colab and run the cells from top to bottom. The built-in demo provider works without credentials. A later notebook cell shows how to connect an OpenAI-compatible endpoint using Colab's secret manager.

## Run it locally

Requires Python 3.10 or later; the core package uses only the standard library.

```bash
git clone https://github.com/chrisandrias6-png/mia-wolker-conversation-lab.git
cd mia-wolker-conversation-lab
python -m unittest discover -s tests -v
python -m mia_npc
```

For a local HTTP endpoint suitable for a UE development build:

```bash
python -m mia_npc.server
```

It listens on `127.0.0.1:8000`. Send `POST /chat` with JSON such as `{"message":"What are you working on today?","world_context":"Location: Astoria; time: evening"}`. The response is JSON containing `dialogue`, `emotion`, `intent`, and a whitelisted `action`. This local development server has no authentication; do not expose it to an untrusted network.

## Connect a real model (optional)

Set an API key, model name, and OpenAI-compatible base URL. The base URL is the API prefix; the client appends `/chat/completions`.

```bash
export MIA_API_KEY="your-provider-key"
export MIA_MODEL="your-provider-model"
export MIA_API_BASE_URL="https://your-provider.example/v1"
python -m mia_npc
```

Never commit API keys. For Colab, use **Secrets** and read the values from `google.colab.userdata`; the notebook includes an example. The local demo remains available without credentials.

## Design and integration

- `mia_npc/character.py` contains the fictional character brief and behavior rules.
- `mia_npc/engine.py` manages recent dialogue, memory retrieval, state, and strict response validation.
- `mia_npc/providers.py` contains the no-key demo and optional OpenAI-compatible provider.
- `mia_npc/server.py` exposes a small local JSON endpoint for Unreal Engine experiments.
- [`docs/unreal-integration.md`](docs/unreal-integration.md) describes the request/response contract and safe action dispatch.

The model may suggest only `none`, `end_conversation`, `suggest_walk`, or `check_schedule`. Unreal should validate and execute these actions itself; never execute arbitrary model-generated code or treat dialogue as a command.

## Limitations

The no-key provider is a deterministic demo, not an LLM. A real provider is needed for open-ended language. Memory is limited to brief player-approved facts and a small local JSON file; this is a prototype, not a production identity or account system. In-game world facts must be supplied by the game rather than invented by the model.

## License

MIT. See [LICENSE](LICENSE).
