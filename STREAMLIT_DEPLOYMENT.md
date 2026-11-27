# Deploy EchoNPC to GitHub and Streamlit Community Cloud

This guide uses a **separate private repository** for the Phase 4 Streamlit app. It does not use or replace the `EchoNPC-Research` survey repository. Keep this repository private during testing: evaluation scenarios are intended to stay held out, and the app stores player messages and memory records in your Supabase project.

## Before publishing

1. Confirm the local app and Supabase schema are configured.
2. Keep `.streamlit/secrets.toml` out of Git. `.gitignore` excludes it.
3. The entire `research/` directory is excluded because it contains the survey response workbook and derived research materials. The app does not need those files to run.

## Create a private GitHub repository

1. Sign in to GitHub and choose **New repository**.
2. Name it `echonpc-agent` and select **Private**.
3. Leave the options to add a README, `.gitignore`, or license unchecked; the local project already has these files.
4. Create the empty repository. Do not select or overwrite the existing `EchoNPC-Research` repository, which contains the separate survey website.

## Commit and push the local project

Open PowerShell and run:

```powershell
cd C:\Users\User\Documents\Codex\EchoNPC
git init -b main
git check-ignore -v .streamlit/secrets.toml research/survey_responses.xlsx research/cleaned_responses.csv
git add .
git status --short
```

Before continuing, confirm `.streamlit/secrets.toml` and everything under `research/` do **not** appear in the status output. Then commit and connect the empty repository:

```powershell
git commit -m "Prepare EchoNPC Phase 4 app"
git remote add origin https://github.com/mariamiiadze1-bussiness/Echonpc-Agent.git
git push -u origin main
```

Git for Windows may open a browser sign-in the first time you push. If Git says `remote origin already exists`, inspect it with `git remote -v` before changing it.

## Create the Streamlit Community Cloud app

1. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
2. If prompted, connect GitHub and authorize access to the **private** `Echonpc-Agent` repository.
3. Choose **Create app** and select:
   - Repository: `mariamiiadze1-bussiness/Echonpc-Agent`
   - Branch: `main`
   - Main file path: `app.py`
4. Open **Advanced settings** before deploying and select Python **3.11**.
5. In the **Secrets** field, enter the TOML values below, replacing placeholders with the matching values from your local `.streamlit/secrets.toml`. Do not commit or share the actual values:

   ```toml
   GROQ_API_KEY = "your Groq key"
   GROQ_MODEL = "openai/gpt-oss-20b"
   SUPABASE_URL = "https://your-project-id.supabase.co"
   SUPABASE_PUBLISHABLE_KEY = "your Supabase publishable key"
   SUPABASE_SECRET_KEY = "your Supabase secret key"
   ```

6. Deploy. In the app's **Settings → Sharing**, keep access private while you test. Streamlit app settings let you edit secrets and access after deployment.

Streamlit Community Cloud installs packages from `requirements.txt`; `websockets` is pinned to avoid the import mismatch encountered locally. Do not upload `.venv/`.

## Configure Supabase email confirmation for the hosted app

After Streamlit gives you the app URL, open Supabase **Authentication → URL Configuration**. Set **Site URL** to the exact Streamlit app URL and add it to the allowed redirect URLs. Keep email confirmation enabled before inviting real users. Make sure the confirmation email template has a working `{{ .ConfirmationURL }}` link, and configure a real SMTP provider before onboarding others.

For the first hosted check, keep app access restricted to yourself and use a dedicated synthetic test account. Confirm sign-in, one NPC response, memory persistence in a new conversation, journal isolation, and reset behavior. Check **Manage app → Logs** if something fails. Never test with survey participants or copy their responses into this app.

## Push updates

After editing project files, run:

```powershell
git add .
git status --short
git commit -m "Describe the EchoNPC change"
git push
```

Confirm that no secrets or research files appear in `git status --short` before every commit. Streamlit Community Cloud watches the connected GitHub branch and rebuilds after pushes.

Official guides: [Streamlit deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), [secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management), and [connecting GitHub](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account).
