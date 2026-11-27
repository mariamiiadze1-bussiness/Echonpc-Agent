# Groq setup

## Model choice

The default model is openai/gpt-oss-20b, selected from Groq's current production model list. Groq currently lists it as a production model and supports strict JSON Schema structured outputs for it. The app uses the official groq Python SDK (groq 1.7.0) and strict structured output for the NPC reply plus memory/event proposals. The model identifier can be changed with GROQ_MODEL; use a model that supports the structured-output mode in agent/groq_client.py.

## Add a key locally

1. Create an API key in your GroqCloud account.
2. Open .streamlit/secrets.toml in the project and set GROQ_API_KEY = "...".
3. Keep GROQ_MODEL = "openai/gpt-oss-20b" unless you choose another currently supported compatible model.
4. Restart Streamlit after saving the secrets file.
5. Send a fictional test message. If the key is invalid, the app shows a generic configuration error and does not print the key or prompt in logs.

Never commit the key, put it in data/, paste it into the notebook itself, or send it to Codex. The Colab notebook reads it from Colab Secrets.

## Data sent to Groq

The selected NPC's static profile, the player's alias, current message, up to eight recent chat messages, up to ten retrieved sourced memories and current relationship band/score are included. The Auth email, other players' data, other NPCs' memories, the survey workbook and held-out evaluation data are excluded. The reply and memory proposals are validated before they can be saved.
