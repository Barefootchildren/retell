from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Mapping
from urllib import error, request


ROOT = Path(__file__).resolve().parents[1]
CALL_LOG_ROOT = ROOT / "runtime" / "call_logs"
CALLS_DIR = CALL_LOG_ROOT / "calls"
EVENT_STREAM_PATH = CALL_LOG_ROOT / "event_stream.jsonl"
SUMMARY_STREAM_PATH = CALL_LOG_ROOT / "call_summaries.jsonl"
REJECTED_EVENTS_PATH = CALL_LOG_ROOT / "rejected_events.jsonl"

DEFAULT_RETELL_BASE_URL = "https://api.retellai.com"
DEFAULT_TIMEOUT_SECONDS = 12
DEFAULT_SIGNATURE_TIMEOUT_MS = 5 * 60 * 1000


def iso_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def ensure_string(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float, bool)):
        return str(value)
    return ""


def parse_bool_env(name: str, default: bool) -> bool:
    raw = ensure_string(os.environ.get(name))
    if not raw:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def get_runtime_config() -> dict[str, Any]:
    api_key = ensure_string(os.environ.get("RETELL_API_KEY"))
    return {
        "retell_base_url": ensure_string(os.environ.get("RETELL_BASE_URL")) or DEFAULT_RETELL_BASE_URL,
        "retell_api_key": api_key,
        "retell_api_key_source": "RETELL_API_KEY" if api_key else "",
        "verify_signature": parse_bool_env("RETELL_VERIFY_WEBHOOK_SIGNATURE", bool(api_key)),
        "fetch_full_call": parse_bool_env("RETELL_FETCH_FULL_CALL", bool(api_key)),
        "timeout_seconds": int(ensure_string(os.environ.get("RETELL_CALL_LOGGER_TIMEOUT_SECONDS")) or DEFAULT_TIMEOUT_SECONDS),
        "signature_timeout_ms": int(
            ensure_string(os.environ.get("RETELL_WEBHOOK_SIGNATURE_TIMEOUT_MS")) or DEFAULT_SIGNATURE_TIMEOUT_MS
        ),
    }


def ensure_dirs() -> None:
    CALLS_DIR.mkdir(parents=True, exist_ok=True)


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_json(path: Path, payload: dict[str, Any] | list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def get_header(headers: Mapping[str, Any], name: str) -> str:
    lowered = name.lower()
    if hasattr(headers, "get"):
        direct = headers.get(name) or headers.get(lowered)
        if direct:
            return ensure_string(direct)
    for key, value in headers.items():
        if ensure_string(key).lower() == lowered:
            return ensure_string(value)
    return ""


def verify_retell_signature(body_text: str, signature: str, api_key: str, timeout_ms: int) -> tuple[bool, str]:
    match = re.fullmatch(r"v=(\d+),d=([0-9a-fA-F]+)", ensure_string(signature))
    if not match:
        return False, "invalid_signature_format"

    timestamp = int(match.group(1))
    digest = match.group(2).lower()
    now_ms = int(datetime.now(UTC).timestamp() * 1000)
    if abs(now_ms - timestamp) > timeout_ms:
        return False, "signature_timestamp_expired"

    expected = hmac.new(api_key.encode("utf-8"), f"{body_text}{timestamp}".encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, digest):
        return False, "signature_digest_mismatch"
    return True, ""


def extract_event_type(payload: dict[str, Any]) -> str:
    for key in ("event", "event_type", "type", "webhook_event", "event_name"):
        value = ensure_string(payload.get(key))
        if value:
            return value
    data = payload.get("data")
    if isinstance(data, dict):
        for key in ("event", "event_type", "type", "webhook_event", "event_name"):
            value = ensure_string(data.get(key))
            if value:
                return value
    return "unknown"


def extract_call_object(payload: dict[str, Any]) -> dict[str, Any]:
    if isinstance(payload.get("call"), dict):
        return dict(payload["call"])

    data = payload.get("data")
    if isinstance(data, dict):
        if isinstance(data.get("call"), dict):
            return dict(data["call"])
        if any(key in data for key in ("call_id", "agent_id", "from_number", "to_number", "transcript")):
            return dict(data)

    if any(key in payload for key in ("call_id", "agent_id", "from_number", "to_number", "transcript")):
        return dict(payload)

    return {}


def get_call_id(payload: dict[str, Any], call_object: dict[str, Any]) -> str:
    for container in (call_object, payload):
        value = ensure_string(container.get("call_id"))
        if value:
            return value
    data = payload.get("data")
    if isinstance(data, dict):
        value = ensure_string(data.get("call_id"))
        if value:
            return value
    return ""


def format_transcript_object(transcript_object: list[Any]) -> str:
    lines: list[str] = []
    for entry in transcript_object:
        if not isinstance(entry, dict):
            continue
        role = ensure_string(entry.get("role") or entry.get("speaker") or entry.get("source") or "unknown")
        text = ensure_string(
            entry.get("words")
            or entry.get("text")
            or entry.get("transcript")
            or entry.get("message")
            or entry.get("content")
        )
        if text:
            lines.append(f"{role}: {text}")
    return "\n".join(lines).strip()


def get_transcript_text(call_data: dict[str, Any]) -> str:
    transcript = ensure_string(call_data.get("transcript"))
    if transcript:
        return transcript

    transcript_object = call_data.get("transcript_object")
    if isinstance(transcript_object, list):
        return format_transcript_object(transcript_object)

    transcript_with_tool_calls = call_data.get("transcript_with_tool_calls")
    if isinstance(transcript_with_tool_calls, list):
        return format_transcript_object(transcript_with_tool_calls)

    return ""


def maybe_write_json(path: Path, payload: Any) -> None:
    if payload in (None, "", [], {}):
        return
    if isinstance(payload, (dict, list)):
        write_json(path, payload)
        return
    write_text(path, ensure_string(payload))


def fetch_call_details(call_id: str, runtime_config: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
    if not call_id:
        return None, "missing_call_id"
    if not runtime_config["fetch_full_call"]:
        return None, "fetch_disabled"
    if not runtime_config["retell_api_key"]:
        return None, "missing_retell_api_key"

    base_url = ensure_string(runtime_config["retell_base_url"]).rstrip("/")
    http_request = request.Request(
        f"{base_url}/v2/get-call/{call_id}",
        headers={"Authorization": f"Bearer {runtime_config['retell_api_key']}"},
        method="GET",
    )

    try:
        with request.urlopen(http_request, timeout=runtime_config["timeout_seconds"]) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        return None, f"http_error:{exc.code}:{detail[:200]}"
    except Exception as exc:  # noqa: BLE001
        return None, f"request_failed:{exc}"

    try:
        parsed = json.loads(body)
        if isinstance(parsed, dict):
            return parsed, ""
    except json.JSONDecodeError as exc:
        return None, f"invalid_json:{exc}"

    return None, "invalid_response_object"


def build_summary(event_type: str, call_id: str, call_data: dict[str, Any], payload: dict[str, Any], fetch_error: str) -> dict[str, Any]:
    transcript_text = get_transcript_text(call_data)
    call_analysis = call_data.get("call_analysis") if isinstance(call_data.get("call_analysis"), dict) else {}
    return {
        "call_id": call_id,
        "event_type": event_type,
        "agent_id": ensure_string(call_data.get("agent_id") or payload.get("agent_id")),
        "call_status": ensure_string(call_data.get("call_status")),
        "from_number": ensure_string(call_data.get("from_number")),
        "to_number": ensure_string(call_data.get("to_number")),
        "direction": ensure_string(call_data.get("direction")),
        "start_timestamp": call_data.get("start_timestamp"),
        "end_timestamp": call_data.get("end_timestamp"),
        "duration_ms": call_data.get("duration_ms"),
        "disconnection_reason": ensure_string(call_data.get("disconnection_reason")),
        "recording_url": ensure_string(call_data.get("recording_url")),
        "recording_multi_channel_url": ensure_string(call_data.get("recording_multi_channel_url")),
        "transcript_chars": len(transcript_text),
        "transcript_object_count": len(call_data.get("transcript_object") or []) if isinstance(call_data.get("transcript_object"), list) else 0,
        "transcript_with_tool_calls_count": len(call_data.get("transcript_with_tool_calls") or [])
        if isinstance(call_data.get("transcript_with_tool_calls"), list)
        else 0,
        "call_analysis_summary": ensure_string(call_analysis.get("summary")),
        "call_analysis_status": ensure_string(call_analysis.get("call_status") or call_analysis.get("status")),
        "fetch_error": fetch_error,
    }


def persist_call_files(
    call_dir: Path,
    payload: dict[str, Any],
    call_data: dict[str, Any],
    enriched_call: dict[str, Any] | None,
    event_record: dict[str, Any],
    summary: dict[str, Any],
) -> None:
    append_jsonl(call_dir / "events.jsonl", event_record)
    write_json(call_dir / "latest_webhook_payload.json", payload)
    write_json(call_dir / "latest_summary.json", summary)
    write_json(call_dir / "latest_call_data.json", call_data)

    transcript_text = get_transcript_text(call_data)
    if transcript_text:
        write_text(call_dir / "transcript.txt", transcript_text + "\n")

    maybe_write_json(call_dir / "transcript_object.json", call_data.get("transcript_object"))
    maybe_write_json(call_dir / "transcript_with_tool_calls.json", call_data.get("transcript_with_tool_calls"))
    maybe_write_json(call_dir / "call_analysis.json", call_data.get("call_analysis"))
    if enriched_call:
        write_json(call_dir / "retell_get_call_response.json", enriched_call)


def process_retell_call_webhook(raw_body: bytes, headers: Mapping[str, Any]) -> tuple[int, dict[str, Any]]:
    ensure_dirs()
    runtime_config = get_runtime_config()
    body_text = raw_body.decode("utf-8", errors="replace")

    try:
        payload = json.loads(body_text or "{}")
        if not isinstance(payload, dict):
            raise ValueError("Webhook payload must be a JSON object.")
    except Exception as exc:  # noqa: BLE001
        return 400, {"success": False, "message": f"Invalid JSON body: {exc}"}

    signature = get_header(headers, "x-retell-signature")
    signature_verified: bool | None = None
    signature_error = ""
    if runtime_config["verify_signature"]:
        if not runtime_config["retell_api_key"]:
            signature_error = "signature_verification_enabled_but_retell_api_key_missing"
        elif not signature:
            signature_error = "missing_x_retell_signature"
        else:
            signature_verified, signature_error = verify_retell_signature(
                body_text,
                signature,
                runtime_config["retell_api_key"],
                runtime_config["signature_timeout_ms"],
            )
            if not signature_verified:
                rejected_record = {
                    "received_at": iso_now(),
                    "signature_error": signature_error,
                    "payload_excerpt": body_text[:500],
                }
                append_jsonl(REJECTED_EVENTS_PATH, rejected_record)
                return 401, {"success": False, "message": f"Invalid Retell webhook signature: {signature_error}"}

    event_type = extract_event_type(payload)
    call_object = extract_call_object(payload)
    call_id = get_call_id(payload, call_object) or f"call_unknown_{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
    call_dir = CALLS_DIR / call_id

    enriched_call = None
    fetch_error = ""
    if event_type in {"call_ended", "call_analyzed", "transfer_ended"}:
        enriched_call, fetch_error = fetch_call_details(call_id, runtime_config)

    call_data = dict(call_object)
    if isinstance(enriched_call, dict):
        call_data = dict(enriched_call)

    summary = build_summary(event_type, call_id, call_data, payload, fetch_error)
    event_record = {
        "received_at": iso_now(),
        "call_id": call_id,
        "event_type": event_type,
        "agent_id": summary["agent_id"],
        "signature_verified": signature_verified,
        "signature_error": signature_error,
        "fetch_error": fetch_error,
        "payload": payload,
    }

    append_jsonl(EVENT_STREAM_PATH, {key: value for key, value in event_record.items() if key != "payload"})
    append_jsonl(SUMMARY_STREAM_PATH, summary)
    persist_call_files(call_dir, payload, call_data, enriched_call, event_record, summary)

    return 200, {
        "success": True,
        "call_id": call_id,
        "event_type": event_type,
        "agent_id": summary["agent_id"],
        "signature_verified": signature_verified,
        "signature_error": signature_error,
        "fetched_call_details": bool(enriched_call),
        "fetch_error": fetch_error,
        "storage_dir": str(call_dir),
    }

