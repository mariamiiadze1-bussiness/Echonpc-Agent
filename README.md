# EchoNPC — persistent NPC memory prototype

**Every choice leaves an echo.** EchoNPC is a Streamlit RPG prototype where three fictional NPCs can recall a signed-in player's earlier conversations and sourced claims. Player memory is private to one Supabase Auth account and one NPC. The app uses Groq for dialogue and Supabase for authentication and persistent storage.

## Project contents

- `app.py`, `views/`, `components/`, `styles/`: Streamlit app and existing visual design.
- `data/characters.json`: three authored NPC profiles.
- `data/dialogues_reference.json`: 45 synthetic development scenarios.
- `data/dialogues_evaluation.json`: 15 held-out synthetic scenarios. Production code never loads this file.
- `database/schema.sql`: tables, row-level security, grants, atomic turn persistence and game-data reset functions.
- `agent/`: Groq prompts/client, strict output schema, memory extraction and turn orchestration.
- `services/`: verified Auth identity, player-scoped database facade, memory retrieval and relationship rules.
- `tests/`: offline tests; no credentials or live calls required.
- `notebooks/EchoNPC_Agent_Testing.ipynb`: optional Google Colab test guide using Colab Secrets.
- `docs/`: architecture, privacy, setup and testing notes.
- `STREAMLIT_DEPLOYMENT.md`: private GitHub repository and Streamlit Community Cloud setup.

All example players, events and dialogue scenarios in the datasets are fictional synthetic material. They are not survey answers or model training data.

## Run locally

Python 3.11 or newer is required.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .streamlit\secrets.example.toml .streamlit\secrets.toml
```

Edit `.streamlit/secrets.toml` locally with the Supabase URL, publishable key, server secret key and Groq API key. Follow [Supabase setup](docs/supabase_setup.md) and [Groq setup](docs/groq_setup.md). These are server-side secrets: do not commit or share `secrets.toml`.

```powershell
streamlit run app.py
```

Without service credentials, the app can render its local opening/interface, but signup, dialogue generation and persistence will not work. Never enter real-world sensitive information in this research prototype.

## Configure services

1. Create a Supabase project, run `database/schema.sql` in its SQL Editor, and configure Email Auth and Data API as described in [docs/supabase_setup.md](docs/supabase_setup.md).
2. Create a Groq API key and add it to the local Streamlit secrets file as described in [docs/groq_setup.md](docs/groq_setup.md).
3. Create a test account, exercise a memory across two conversations, inspect Memory Journal, then erase the test data in Settings.

The Auth email is not stored in app tables or sent to Groq. Alias, dialogue, sourced memory claims and game relationship data are stored in the configured Supabase project. Current conversation context and selected sourced memories are sent to Groq to generate a response. No automatic data expiration is configured; users can reset game data in Settings. See [docs/security.md](docs/security.md).

The EchoNPC research survey is a separate site/data flow and is not connected to this prototype.

Research workbooks, cleaned survey responses and derived analysis in `research/` are intentionally excluded from Git. Keep this app repository separate from the survey repository and private during testing.

## Validate locally

```powershell
python scripts/validate_dataset.py
python -m pytest -q
python -m compileall -q agent services views components app.py
```

These are offline structural/unit checks. Live Auth, database and Groq behavior requires service credentials and must be tested with a separate test account. The 15 held-out scenarios are reserved for a documented evaluation and are not included in production prompts. See [docs/agent_testing.md](docs/agent_testing.md).

## Important limitations

- Player statements are stored as reported evidence, never as independently verified facts. The app has no game engine to verify quest, promise, debt or betrayal outcomes.
- The only current trust change is a deterministic -3 for a direct, non-negated attempt to access another player's private data. Other reported actions do not change trust.
- Trust is a fictional mechanic, not a psychological measure.
- Model output is validated before storage, but an LLM can still produce poor dialogue. Complete the held-out evaluation and human review before relying on the prototype in a study or public demo.
- No live service credentials are part of this repository. Live end-to-end testing and hosted deployment are not claimed as completed.

