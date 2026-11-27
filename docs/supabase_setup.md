# Supabase setup

This application uses Supabase Auth for accounts and PostgreSQL for server-managed player data. It does not use the EchoNPC survey spreadsheet or its email addresses.

## 1. Create or choose a Supabase project

In the Supabase Dashboard, create a project you control. Choose a region suitable for your demo and keep the database password in your password manager.

## 2. Run the database schema

1. Open SQL Editor in the project Dashboard.
2. Choose New query.
3. Open this repository's database/schema.sql, copy all its contents and paste them into the SQL Editor.
4. Click Run. Confirm that it completes without an error.
5. In Table Editor, confirm these tables exist: player_profiles, npc_profiles, conversations, messages, memories, relationships and relationship_events.
6. In Database → Policies, confirm RLS is enabled on every table. The SQL file creates owner-only read policies and deliberately grants no direct authenticated writes.

The schema's write functions are invoker functions, executable only by service_role, and are called from the server with a service key after the Supabase Auth JWT is verified. Do not grant their execute privilege to anon, authenticated or PUBLIC.

## 3. Check Data API access

The Python SDK uses the Supabase Data API. In the Dashboard open Integrations → Data API → Settings. Ensure the Data API is enabled and public is an exposed schema. The SQL file grants the minimum table/function privileges needed: owner-scoped SELECT for authenticated users, plus server-only writes for service_role.

Supabase projects created or updated under the 2026 Data API changes may not expose newly created tables automatically. If requests return an API/schema-not-found error, check that public is exposed and that the schema SQL grants were run. Keep RLS enabled; do not solve an error by granting anonymous access or disabling RLS. Leave automatic exposure of future tables off.

## 4. Configure Supabase Auth

1. Open Authentication → Sign In / Providers → Email and enable email/password sign-in.
2. For a private local test only, you may disable Confirm email so signup returns an immediate session. This is convenient for development, but it does not verify that an email address belongs to the person who typed it.
3. For a public deployment, leave confirmation enabled, configure a production SMTP provider, set the Auth Site URL to the real app URL and add that URL to the allowed redirect URLs. Test the confirmation flow from the deployed domain.
4. The app uses auth.users.id as the player key. It stores no email in its profile, conversation or memory tables. The alias is a display label only.

## 5. Configure local Streamlit secrets

1. In the project folder, copy .streamlit/secrets.example.toml to .streamlit/secrets.toml.
2. In Supabase Integrations → Data API, copy the Project URL.
3. In Settings → API Keys, copy the publishable key (sb_publishable_...) or the legacy anon key into SUPABASE_PUBLISHABLE_KEY.
4. Copy the secret server key (sb_secret_...) or legacy service_role key into SUPABASE_SECRET_KEY.
5. Do not use the database password as an API key. Do not put the secret key in a browser, public frontend variable, screenshot, notebook output, GitHub or chat.
6. Add GROQ_API_KEY and optionally set GROQ_MODEL as described in groq_setup.md.

The app also accepts SUPABASE_ANON_KEY and SUPABASE_SERVICE_ROLE_KEY for older projects. The server secret bypasses RLS, so it is used only in Python server code after the Auth user is verified and every data query is scoped to that UUID.

## 6. Verify the connection

1. Start the app using the README instructions.
2. Open Player Profile, create a test account, confirm its email if required, and sign in.
3. Enter an NPC room, send a fictional message such as “My name is Rowan. I promise to return the stolen sword tomorrow.”
4. Confirm an assistant response and source-backed memory appear.
5. Start a new conversation with the same NPC and ask what you promised. The answer should use the stored reported quote or say it does not know.
6. Open Memory Journal. Confirm only the current account's records appear.
7. Open Settings → Reset all stored game data, confirm the warning and delete the test data.

If a schema error appears, first confirm SQL setup and Data API exposure. If an Auth error appears, check the URL/key pair and Email provider settings. Never paste secret values into Codex.
