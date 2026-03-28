# Call Logging Execution Log

## 1. Goal

Add Retell call logging for all three agents so each call can be recorded locally with:

- call time
- transcript content
- transcript object
- transcript with tool calls
- recording links
- disconnection reason
- post-call analysis when available

## 2. Final wiring choice

Two implementation paths now exist in the repo:

1. `scripts/call_logging_webhook_server.py`
   - standalone webhook server
   - useful later if call logging should run as an independent service

2. `scripts/normalization_server.py`
   - now also exposes `/retell-call-webhook`
   - this is the fastest path for current use because the normalization service is already being exposed through Cloudflare Tunnel

Current agent JSONs are wired to the existing normalization tunnel route:

- `https://clip-ground-listen-samuel.trycloudflare.com/retell-call-webhook`

## 3. Files changed

### Logging runtime

- `scripts/call_logging_helpers.py`
  - shared Retell webhook processing
  - optional signature verification
  - optional `Get Call` enrichment on selected events
  - local file persistence by `call_id`

- `scripts/normalization_server.py`
  - added `POST /retell-call-webhook`
  - `/health` now includes call logging status

- `scripts/call_logging_webhook_server.py`
  - standalone webhook server added by parallel implementation

### Agent wiring

- `agent_json/meemah_en_basic_blueprint.json`
- `agent_json/meemah_zh_basic_blueprint.json`
- `agent_json/meemah_router_blueprint.json`

Added:

- `webhook_url`
- `webhook_events`
- `webhook_timeout_ms`

Adjusted transfer behavior for better logging continuity:

- router transfer-to-English node: `webhook_setting = both_agents`
- router transfer-to-Chinese node: `webhook_setting = both_agents`
- Chinese `Switch To English` node: `webhook_setting = both_agents`

Reason:

- with `only_source_agent`, transferred calls can leave the destination agent without its own webhook trail

### Script support

- `scripts/create_meemah_retell_agent.mjs`
  - added env/config support for:
    - `RETELL_WEBHOOK_URL`
    - `RETELL_WEBHOOK_EVENTS`
    - `RETELL_WEBHOOK_TIMEOUT_MS`

### Documentation

- `CALL_LOGGING_WEBHOOK.md`
- `README.md`
- this file

## 4. Local storage shape

The integrated helper writes call logs under:

- `runtime/call_logs/event_stream.jsonl`
- `runtime/call_logs/call_summaries.jsonl`
- `runtime/call_logs/rejected_events.jsonl`
- `runtime/call_logs/calls/<call_id>/events.jsonl`
- `runtime/call_logs/calls/<call_id>/latest_summary.json`
- `runtime/call_logs/calls/<call_id>/latest_webhook_payload.json`
- `runtime/call_logs/calls/<call_id>/latest_call_data.json`
- `runtime/call_logs/calls/<call_id>/transcript.txt`
- `runtime/call_logs/calls/<call_id>/transcript_object.json`
- `runtime/call_logs/calls/<call_id>/transcript_with_tool_calls.json`
- `runtime/call_logs/calls/<call_id>/call_analysis.json`
- `runtime/call_logs/calls/<call_id>/retell_get_call_response.json`

## 5. Events currently configured in the three agent JSONs

- `call_started`
- `transcript_updated`
- `call_ended`
- `call_analyzed`

This set is intended to balance completeness and cost:

- `call_started` creates the record early
- `transcript_updated` keeps the transcript trail fresh
- `call_ended` captures ending metadata
- `call_analyzed` captures post-call analysis

## 6. Current operational note

Because the agents now point to the normalization tunnel route, the following must remain up for call logging to work:

- the `normalization_server.py` process
- the existing Cloudflare Tunnel pointing to port `8788`

After code changes to `normalization_server.py`, the process must be restarted once so `/retell-call-webhook` becomes active.

## 7. Recommended next check after restart

Once `normalization_server.py` is restarted, verify:

- `GET http://127.0.0.1:8788/health`
  - should show the nested `call_logging` section

Then send a test POST or run a real Retell test call and confirm that:

- `runtime/call_logs/calls/<call_id>/...` files are created
- transcript and recording links appear in the per-call folder

