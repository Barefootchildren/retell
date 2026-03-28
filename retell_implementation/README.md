# MEEMAH Retell Implementation Pack

This folder turns the MEEMAH plan into working build assets for Retell.

What is included:

- `kb/meemah_retell_kb.md`: the English knowledge base text to upload or create through the API.
- `data/meemah_menu.mock.json`: a curated menu dataset for mock function calls.
- `config/meemah_flow_blueprint.json`: the flow blueprint with prompts, node routing, and tool definitions.
- `scripts/mock_tools_server.py`: a local mock API server for menu lookup, order drafting, and callback saving.
- `scripts/call_logging_webhook_server.py`: a local webhook server that stores full Retell call payloads and per-call snapshots.
- `scripts/create_meemah_retell_agent.mjs`: a script that can export payloads or create the KB, flow, and voice agent through the Retell API.

## Before You Run Anything

You will need:

- A Retell API key
- A Retell voice id
- A staff transfer phone number in E.164 format, for example `+17329062223`
- A public HTTPS URL for the tool server

Important:

- Retell cloud tools cannot call `localhost`.
- If you start the mock server on your computer, expose it through a public HTTPS tunnel first.
- The current pack assumes the real ordering system does not exist yet, so it saves order leads and callback requests instead of placing a final paid order.

## 1. Start The Mock Tool Server

Run:

```powershell
python .\retell_implementation\scripts\mock_tools_server.py
```

Default local URL:

```text
http://127.0.0.1:8787
```

Then expose that server with your preferred tunnel tool and copy the public base URL.

## 2. Export Retell Payloads First

Dry-run mode will build the exact request payloads without creating anything in Retell.

```powershell
$env:RETELL_VOICE_ID="YOUR_VOICE_ID"
$env:RETELL_TRANSFER_NUMBER="+17329062223"
$env:RETELL_TOOLS_BASE_URL="https://your-public-tool-url"
$env:RETELL_STT_MODE="accurate"
$env:RETELL_BOOSTED_KEYWORDS_FILE=".\retell_implementation\config\meemah_boosted_keywords.json"
node .\retell_implementation\scripts\create_meemah_retell_agent.mjs --dry-run
```

If you want custom STT instead of the built-in `accurate` mode, add:

```powershell
$env:RETELL_STT_MODE="custom"
$env:RETELL_STT_PROVIDER="deepgram"
$env:RETELL_STT_ENDPOINTING_MS="50"
```

Current Retell SDK support in this repo exposes custom STT providers as `deepgram` or `azure`.

Generated files will appear in:

```text
retell_implementation\output
```

## 3. Create The KB, Flow, And Agent

When the payloads look right, set the API key and run the same script without `--dry-run`.

```powershell
$env:RETELL_API_KEY="YOUR_RETELL_API_KEY"
$env:RETELL_VOICE_ID="YOUR_VOICE_ID"
$env:RETELL_TRANSFER_NUMBER="+17329062223"
$env:RETELL_TOOLS_BASE_URL="https://your-public-tool-url"
$env:RETELL_STT_MODE="accurate"
$env:RETELL_BOOSTED_KEYWORDS_FILE=".\retell_implementation\config\meemah_boosted_keywords.json"
node .\retell_implementation\scripts\create_meemah_retell_agent.mjs
```

What the script does:

1. Creates the KB from `kb/meemah_retell_kb.md`
2. Creates the conversation flow from `config/meemah_flow_blueprint.json`
3. Creates the voice agent and attaches the flow
4. Writes the returned ids into `retell_implementation/output/created_resources.json`

## 4. Suggested Retell Test Pass

After creation, test these in Retell LLM Playground and then real voice calls:

- Restaurant style and lunch special questions
- Item lookup and order building
- Order review plus lead save
- Human transfer request
- Transfer failure fallback into callback
- Catering inquiry
- Non-customer business call
- Unconfirmed policy questions like delivery, payment, reservations, and wait time

## Notes

- The menu mock file is curated, not a perfect POS export.
- The mock server also searches the original menu text file in the workspace as a fallback, so common menu lookups still work even if a dish is not in the curated JSON.
- If you later get a real POS or order API, keep the flow and replace the mock tool URLs only.
- `RETELL_DENOISING_MODE` can be set to `no-denoise`, `noise-cancellation`, or `noise-and-background-speech-cancellation`.
- `RETELL_VOCAB_SPECIALIZATION` can be set to `general` or `medical`. For this restaurant agent, keep it at `general`.
- See `CALL_LOGGING_WEBHOOK.md` for the call logging webhook server and how to wire it into Retell.
