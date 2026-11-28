# GitHub and Streamlit Community Cloud deployment

This is the EchoNPC agent application. It is separate from the EchoNPC research survey site. The research folder is excluded from Git and must not be published with this app.

## Before pushing

The configured GitHub repository is `mariamiiadze1-bussiness/Echonpc-Agent` and it is currently **public**. If you want the source private, change it in GitHub: repository **Settings → General → Danger Zone → Change repository visibility → Make private**. Streamlit can deploy from private repositories after you authorize GitHub access. Keeping the repository public exposes source code and synthetic examples, but it must never expose actual keys, Streamlit secrets, or research responses.

The local checkout used to prepare these changes has `main` at a different commit from GitHub's current `main` and has no upstream tracking branch configured. Do not force-push it. Use the latest GitHub clone as the base before pushing:

1. In GitHub Desktop, select **File → Clone repository** and clone `mariamiiadze1-bussiness/Echonpc-Agent` into a new folder, for example `C:\Users\User\Documents\Codex\Echonpc-Agent-publish`.
2. Close Streamlit if it is running. In PowerShell, copy the prepared app files into that clone while excluding Git history, local environments, secrets, and research materials:

   ```powershell
   robocopy "C:\Users\User\Documents\Codex\EchoNPC" "C:\Users\User\Documents\Codex\Echonpc-Agent-publish" /E /XD .git .venv __pycache__ .pytest_cache research .streamlit /XF .env
   ```

   `robocopy` exit codes 0–7 indicate files copied or differences; 8 or higher means an error. Do not use `/MIR`. Skipping `.streamlit` prevents local secrets and credentials from being copied.
3. If the clone needs the safe Streamlit config, create its `.streamlit` folder and copy only the example/config files:

   ```powershell
   New-Item -ItemType Directory -Force "C:\Users\User\Documents\Codex\Echonpc-Agent-publish\.streamlit"
   Copy-Item "C:\Users\User\Documents\Codex\EchoNPC\.streamlit\config.toml" "C:\Users\User\Documents\Codex\Echonpc-Agent-publish\.streamlit\config.toml"
   Copy-Item "C:\Users\User\Documents\Codex\EchoNPC\.streamlit\secrets.example.toml" "C:\Users\User\Documents\Codex\Echonpc-Agent-publish\.streamlit\secrets.example.toml"
   ```

4. Open the cloned folder and inspect `git status --short` in GitHub Desktop (or PowerShell). Confirm there is no `.streamlit/secrets.toml`, `.streamlit/credentials.toml`, `.env`, `.venv`, `research/`, survey workbook, or real player data in the changes. The clone should retain its own `.git` directory and GitHub history.
5. Review the changed files, commit with a message such as `Add guest mode and portable NPC exports`, and push the `main` branch in GitHub Desktop. Do not use `--force`.

If you already have a current local clone with an upstream, you can instead copy these prepared files into it and use GitHub Desktop to review and push the changes. Avoid `git init`, `git remote add origin`, or force-push for the existing repository.

## Streamlit Community Cloud

1. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) using the GitHub account that can access the repository.
2. Open the existing EchoNPC app and choose **Manage app → Settings → Repository** (wording may vary) to verify repository `mariamiiadze1-bussiness/Echonpc-Agent`, branch `main`, and entry point `app.py`. If no app exists, choose **Create app** and enter those same values.
3. Open **Settings → Secrets**. Keep the existing values and confirm these exact top-level names are present with credentials from the same Supabase project:

   ```toml
   SUPABASE_URL = "https://your-project-ref.supabase.co"
   SUPABASE_PUBLISHABLE_KEY = "sb_publishable_..."
   SUPABASE_SECRET_KEY = "sb_secret_..."
   GROQ_API_KEY = "your Groq key"
   GROQ_MODEL = "openai/gpt-oss-20b"
   ELEVENLABS_API_KEY = "your ElevenLabs API key"
   ALDRIC_VOICE_ID = "unique voice ID for Aldric"
   VALEN_VOICE_ID = "unique voice ID for Sir Valen"
   LYRA_VOICE_ID = "unique voice ID for Lyra"
   ```

   Use your actual values directly in Streamlit's Secrets editor. Never paste them into GitHub, this document, screenshots, or chat. `SUPABASE_PUBLISHABLE_KEY` (or the legacy anon key) is used by Auth; the secret/service-role key is server-only. The app reads `SUPABASE_ANON_KEY` and `SUPABASE_SERVICE_ROLE_KEY` as legacy fallbacks.
4. Save Secrets, reboot the app, and wait for the new GitHub commit to finish building. `requirements.txt` supplies Streamlit, Supabase, Groq, and the compatible `websockets` version. ElevenLabs voice keys are optional; the app uses Python's built-in HTTP client, so no additional package is required. NPC voices use the `eleven_flash_v2_5` model. Add distinct voice IDs for all three characters; never put real values in this example file.
5. Check **Manage app → Logs** if the build or runtime fails. Auth failures log a sanitized provider message/code/status where available; they do not log passwords, keys, tokens, or email addresses.

## Supabase settings

1. In Supabase **Authentication → Sign In / Providers → Email**, keep email/password sign-in enabled. For the current private university prototype, **Confirm email** may remain disabled; then signup should return a usable session and send the new account to the World Map. Re-enable confirmation for public onboarding and configure a verified redirect URL plus production email delivery.
2. Keep the existing schema, RLS, grants, and server-only write functions. Guest mode never connects to Supabase. Developer persistent memories remain scoped to the verified Supabase Auth UUID.
3. The code has no `auth.users` profile-creation trigger requirement. Profile alias creation happens after successful Auth on the server. Do not disable RLS or grant anonymous access to fix account errors.

## Manual acceptance after redeployment

1. Open the app and choose **Enter as Guest**. Check that the World Map opens without any Supabase secrets or Auth session.
2. With Groq configured, talk to an NPC, switch characters, return to the map, and return to the first NPC. Check that its session memories remain. Guest memory is temporary and is not written to Supabase or disk.
3. In Settings, confirm **Reset guest memory** and verify the journal/relationships/conversations clear for this session.
4. Choose **Export this NPC** as a guest. Create or sign in to a developer account. Confirm the app resumes in Export Studio and does not copy the guest messages.
5. Customize an NPC; inspect JSON and prompt, then download the ZIP. Verify it contains the documented runtime files and no keys or player records.
6. In a synthetic developer account, test an NPC reply and memory in Supabase, open Memory Journal, then verify logout returns to the Opening screen and clears local app session state.
7. Test the exported runtime separately with a private Groq key and a local SQLite database. Do not use a real player's data for this acceptance check.

These are manual hosted checks. Offline tests do not claim that live Supabase, Groq, Streamlit deployment, email delivery, or the hosted export flow has been verified.
