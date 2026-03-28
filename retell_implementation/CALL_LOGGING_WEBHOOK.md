# Retell Call Logging Webhook

This service records every Retell webhook payload locally and keeps a per-call snapshot up to date.

Current repo note:

- there is also an integrated fast path in `scripts/normalization_server.py`
- that server now exposes `POST /retell-call-webhook`
- if you already keep the normalization service and its Cloudflare Tunnel running, that is the quickest way to turn on call logging right now
- this standalone server is still useful if you want call logging to run separately later

Files and folders:

- `scripts/call_logging_webhook_server.py`: the webhook server.
- `runtime/retell_call_logging/events/`: full webhook payload logs in daily JSONL files.
- `runtime/retell_call_logging/snapshots/`: one merged JSON snapshot per `call_id`.
- `runtime/retell_call_logging/errors/`: signature and parse failures for debugging.

## What It Stores

The webhook log keeps the raw payload for each event, plus a per-call snapshot with:

- `call_id`
- `agent_id`
- `event history`
- `call_status`
- `direction`
- `recording_url`
- `recording_multi_channel_url`
- `disconnection_reason`
- `transcript`
- `transcript_object`
- `transcript_with_tool_calls`
- `call_analysis`

## How To Run

```powershell
$env:RETELL_WEBHOOK_KEY="your_retell_webhook_secret_or_api_key"
$env:RETELL_WEBHOOK_PORT="8791"
python .\retell_implementation\scripts\call_logging_webhook_server.py
```

Default local URL:

```text
http://127.0.0.1:8791/webhook/retell
```

If you expose it with `cloudflared`, use the public URL in Retell.

## Recommended Retell Setup

Use one account-level webhook URL if you want all three agents to log calls through the same endpoint. That keeps the setup simple and covers the English agent, Chinese agent, and router without editing the agent JSON files.

If you prefer agent-level webhooks, reuse the same webhook URL on all three agents.

If Retell exposes webhook event selection in your console, keep the call events enabled, especially:

- `call_started`
- `call_ended`
- `call_analyzed`
- `transcript_updated` if available in the UI

## Debugging

Useful local endpoints:

- `GET /health`
- `GET /calls`
- `GET /calls/<call_id>`
- `GET /calls/<call_id>/events`

## Security

If `RETELL_WEBHOOK_KEY`, `RETELL_WEBHOOK_SECRET`, or `RETELL_API_KEY` is set, the server expects the Retell signature header and rejects invalid requests.
