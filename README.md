EchoNPC

**Every choice leaves an echo.** EchoNPC is a medieval fantasy demo where players talk with three AI characters: Aldric, Sir Valen and Lyra. The characters can remember important details, react to past choices and change their relationship with each player.

## What we built

- A fantasy world map, entrance, tavern, castle, mage’s tower and memory archive.
- Three NPC conversation rooms with distinct characters, voices and portraits.
- Guest play with temporary conversations and memories.
- Supabase accounts and private, player-specific memory for signed-in users.
- Relationship and trust tracking, plus a collapsible Memory & Relationship panel.
- Optional NPC speech using ElevenLabs, with browser speech as a fallback where supported.
- A Developer Export Studio for customizing an NPC and downloading its configuration.
- A portable Python NPC runtime with in-memory and SQLite storage.
- A separate research survey website and survey analysis. Survey responses are not part of the game website or NPC exports.

## What the survey found

Eight people responded to the survey. Six (75%) wanted NPCs to remember previous conversations. All eight said repetitive dialogue reduces immersion: five (62.5%) said significantly and three (37.5%) slightly. Six (75%) said they would test memory-enabled AI NPCs, and two (25%) said maybe.

These are early results from a small survey, not proof of what all players want.

## Run the app

You need Python 3.11 or newer. In PowerShell, open this project folder and run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .streamlit\secrets.example.toml .streamlit\secrets.toml
streamlit run app.py
```

Add your private service keys to `.streamlit/secrets.toml` before using live AI, sign-in or voice features. Never publish this file or put keys in GitHub. The example file shows the required setting names. Streamlit Community Cloud has a separate **Secrets** settings box where the same values can be entered for the deployed app.

The app uses Groq for NPC replies and Supabase for accounts and saved player data. ElevenLabs voice playback is optional. Follow [Supabase setup](docs/supabase_setup.md) and [deployment instructions](STREAMLIT_DEPLOYMENT.md) for configuration.

## Privacy in brief

Guest conversations and memories are temporary and kept in the current app session; they are not copied into a new account. Signed-in player data is scoped to that player in Supabase. NPC messages and relevant conversation context are sent to Groq to create replies. When NPC speech is used, dialogue text is sent to ElevenLabs or spoken by the browser. Use fictional information. Review [security and privacy](docs/security.md) for details.

The research survey is separate from the game, and its responses are not shown on the site. Exports do not include player conversations, memories or credentials.

## Checks

Run the offline checks from this folder:

```powershell
python scripts/validate_dataset.py
python -m pytest -q tests
python -m compileall -q app.py agent services views components portable_runtime tests
```

These checks do not test live Groq, Supabase, ElevenLabs or the deployed website. Those services need private credentials and should be checked separately.

## Project limits

EchoNPC is a prototype, not a finished commercial game. Guest data can disappear when a session ends. Live service setup and deployment must be verified by the project owner. The portable runtime is a Python component; Unity or Unreal integration would need a separate authenticated game backend.


- Session-state guest data can reset as described above; it is not recoverable across sessions.
- Groq availability/model configuration is required for actual dialogue. The provider call can fail; no scripted dialogue fallback is used.
- Relationship trust changes require backend-verified game events, except the app's existing deterministic direct-access event rule. The prototype has no game engine to verify quests or promises.
- The ZIP runs as a Python component. It is not a hosted service or turnkey Unity/Unreal integration.
- Live auth, live Groq, deployment, and user acceptance testing remain manual tasks.
- The research evaluation should be completed and reviewed before making study or production claims.
