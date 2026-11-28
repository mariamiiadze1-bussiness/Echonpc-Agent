# Groq setup

## Model choice

The default model is openai/gpt-oss-20b. Groq currently documents it as supporting strict JSON Schema structured outputs. The app uses the official groq Python SDK (groq 1.7.0). It tries the combined structured reply first, then makes one dialogue-only request if the structured request is rejected or its reply cannot be recovered. Individual invalid memory or relationship proposals are skipped while keeping a valid reply. The model identifier can be changed with GROQ_MODEL; incompatible structured output is logged and falls back to text when possible.

## Add a key locally

1. Create an API key in your GroqCloud account.
2. Open .streamlit/secrets.toml in the project and set GROQ_API_KEY = "...".
3. Keep GROQ_MODEL = "openai/gpt-oss-20b" unless you choose another currently supported compatible model.
4. Restart Streamlit after saving the secrets file.
5. Send a fictional test message. If an actual Groq request fails, the server logs a bounded error class, HTTP status, provider code and redacted provider message. It never logs the key, player prompt, messages or tokens. The player sees a short character-themed retry message and a technical status caption.

Never commit the key, put it in data/, paste it into the notebook itself, or send it to Codex. The Colab notebook reads it from Colab Secrets.

## Data sent to Groq

The selected NPC's authored profile and public world canon, the player's alias, current message, up to eight recent chat messages, up to ten retrieved sourced memories and current relationship band/score are included. Up to two relevant examples from the separate synthetic style-reference dataset may be included; they guide voice only. The Auth email, other players' data, other NPCs' private memories, the survey workbook and held-out evaluation data are excluded. The reply is required for a successful turn; memory and relationship metadata are optional and must pass independent validation before they can be saved.
