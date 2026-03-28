from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = ROOT / "runtime"
CALL_LOG_ROOT = RUNTIME_DIR / "retell_call_logging"
EVENT_LOG_DIR = CALL_LOG_ROOT / "events"
SNAPSHOT_DIR = CALL_LOG_ROOT / "snapshots"
ERROR_LOG_DIR = CALL_LOG_ROOT / "errors"
INDEX_PATH = CALL_LOG_ROOT / "index.json"

DEFAULT_HOST = os.environ.get("RETELL_WEBHOOK_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("RETELL_WEBHOOK_PORT", "8791"))
DEFAULT_PATH = os.environ.get("RETELL_WEBHOOK_PATH", "/webhook/retell").strip() or "/webhook/retell"
DEFAULT_SIGNATURE_MAX_AGE_SECONDS = int(os.environ.get("RETELL_WEBHOOK_SIGNATURE_MAX_AGE_SECONDS", "300"))
DEFAULT_LOG_LEVEL = os.environ.get("RETELL_WEBHOOK_LOG_LEVEL", "info").lower()

WEBHOOK_SECRET = (
    os.environ.get("RETELL_WEBHOOK_KEY")
    or os.environ.get("RETELL_WEBHOOK_SECRET")
    or os.environ.get("RETELL_API_KEY")
    or ""
).strip()

EVENT_ROUTES = {
    DEFAULT_PATH,
    "/webhook",
    "/retell-webhook",
    "/webhook/retell",
    "/retell/webhook",
}

CALL_SNAPSHOT_LOCK = threading.Lock()
CALL_SNAPSHOTS: dict[str, dict[str, Any]] = {}

SIG_PATTERN = re.compile(r"^v=(\d+),d=([0-9a-fA-F]+)$")
SAFE_CHARS_PATTERN = re.compile(r"[^A-Za-z0-9_.-]+")

TRACKED_CALL_FIELDS = (
    "call_id",
    "agent_id",
    "agent_name",
    "call_type",
    "call_status",
    "direction",
    "from_number",
    "to_number",
    "start_timestamp",
    "end_timestamp",
    "disconnection_reason",
    "metadata",
    "retell_llm_dynamic_variables",
    "recording_url",
    "recording_multi_channel_url",
    "transcript",
    "transcript_object",
    "transcript_with_tool_calls",
    "call_analysis",
)


def log_debug(message: str) -> None:
    if DEFAULT_LOG_LEVEL == "debug":
        print(message)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utc_now().isoformat(timespec="seconds").replace("+00:00", "Z")


def now_stamp() -> str:
    return utc_now().strftime("%Y%m%d-%H%M%S")


def ensure_dirs() -> None:
    EVENT_LOG_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    ERROR_LOG_DIR.mkdir(parents=True, exist_ok=True)
    CALL_LOG_ROOT.mkdir(parents=True, exist_ok=True)


def compact_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def ensure_string(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return compact_whitespace(value)
    if isinstance(value, (int, float, bool)):
        return str(value)
    return ""


def safe_filename(value: str) -> str:
    cleaned = SAFE_CHARS_PATTERN.sub("_", ensure_string(value))
    return cleaned.strip("._") or "unknown"


def load_json_file(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if isinstance(loaded, dict):
            return loaded
    except Exception:  # noqa: BLE001
        return None
    return None


def write_json_file(path: Path, payload: dict[str, Any]) -> None:
    ensure_dirs()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    with temp_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    temp_path.replace(path)


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    ensure_dirs()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False))
        handle.write("\n")


def current_event_log_path() -> Path:
    return EVENT_LOG_DIR / f"{utc_now().strftime('%Y%m%d')}.jsonl"


def current_error_log_path() -> Path:
    return ERROR_LOG_DIR / f"{utc_now().strftime('%Y%m%d')}.jsonl"


def extract_call_object(payload: dict[str, Any]) -> dict[str, Any]:
    call_obj = payload.get("call")
    if isinstance(call_obj, dict):
        return dict(call_obj)
    nested = payload.get("data")
    if isinstance(nested, dict) and isinstance(nested.get("call"), dict):
        return dict(nested["call"])
    if isinstance(payload.get("call_detail"), dict):
        return dict(payload["call_detail"])
    direct_fields = {field: payload[field] for field in TRACKED_CALL_FIELDS if field in payload}
    if direct_fields:
        return direct_fields
    return {}


def extract_event_name(payload: dict[str, Any]) -> str:
    for key in ("event", "event_type", "type"):
        value = ensure_string(payload.get(key))
        if value:
            return value
    return "unknown"


def extract_call_id(payload: dict[str, Any], call_obj: dict[str, Any]) -> str:
    candidates = (
        payload.get("call_id"),
        payload.get("callId"),
        payload.get("id"),
        call_obj.get("call_id"),
        call_obj.get("callId"),
        call_obj.get("id"),
    )
    for candidate in candidates:
        value = ensure_string(candidate)
        if value:
            return value
    return f"unknown_{uuid.uuid4().hex[:10]}"


def extract_agent_id(payload: dict[str, Any], call_obj: dict[str, Any]) -> str:
    candidates = (
        payload.get("agent_id"),
        payload.get("agentId"),
        call_obj.get("agent_id"),
        call_obj.get("agentId"),
        call_obj.get("agent_name"),
        call_obj.get("agentName"),
    )
    for candidate in candidates:
        value = ensure_string(candidate)
        if value:
            return value
    return ""


def parse_signature(signature_header: str) -> tuple[int, str] | None:
    match = SIG_PATTERN.match(signature_header.strip())
    if not match:
        return None
    return int(match.group(1)), match.group(2).lower()


def verify_signature(body_text: str, signature_header: str, secret: str) -> tuple[bool, str]:
    if not secret:
        return True, "skipped_no_secret"
    if not signature_header:
        return False, "missing_signature_header"

    parsed = parse_signature(signature_header)
    if parsed is None:
        return False, "invalid_signature_format"

    timestamp_ms, digest_hex = parsed
    now_ms = int(utc_now().timestamp() * 1000)
    if abs(now_ms - timestamp_ms) > DEFAULT_SIGNATURE_MAX_AGE_SECONDS * 1000:
        return False, "signature_timed_out"

    expected = hmac.new(
        secret.encode("utf-8"),
        (body_text + str(timestamp_ms)).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, digest_hex):
        return False, "signature_mismatch"
    return True, "verified"


def compact_payload_preview(payload: dict[str, Any]) -> dict[str, Any]:
    call_obj = extract_call_object(payload)
    transcript = ensure_string(call_obj.get("transcript"))
    transcript_tool_calls = ensure_string(call_obj.get("transcript_with_tool_calls"))
    preview = {
        "event": extract_event_name(payload),
        "call_id": extract_call_id(payload, call_obj),
        "agent_id": extract_agent_id(payload, call_obj),
        "call_status": ensure_string(call_obj.get("call_status")),
        "direction": ensure_string(call_obj.get("direction")),
        "start_timestamp": call_obj.get("start_timestamp"),
        "end_timestamp": call_obj.get("end_timestamp"),
        "recording_url": ensure_string(call_obj.get("recording_url")),
        "recording_multi_channel_url": ensure_string(call_obj.get("recording_multi_channel_url")),
        "disconnection_reason": ensure_string(call_obj.get("disconnection_reason")),
        "transcript_chars": len(transcript),
        "transcript_with_tool_calls_chars": len(transcript_tool_calls),
    }
    if isinstance(call_obj.get("call_analysis"), dict):
        preview["has_call_analysis"] = True
    return preview


def coalesce_field(existing: Any, new_value: Any) -> Any:
    if isinstance(new_value, dict):
        if new_value:
            return new_value
        return existing
    if isinstance(new_value, list):
        if new_value:
            return new_value
        return existing
    if isinstance(new_value, str):
        if ensure_string(new_value):
            return new_value
        return existing
    if new_value is None:
        return existing
    return new_value


def merge_call_state(previous: dict[str, Any] | None, payload: dict[str, Any]) -> dict[str, Any]:
    call_obj = extract_call_object(payload)
    merged: dict[str, Any] = dict(previous or {})
    for field in TRACKED_CALL_FIELDS:
        current_value = call_obj.get(field)
        if current_value is None and field in payload:
            current_value = payload.get(field)
        merged[field] = coalesce_field(merged.get(field), current_value)

    for field in ("agent_id", "agent_name", "call_id", "call_status"):
        merged[field] = coalesce_field(merged.get(field), call_obj.get(field))

    if not merged.get("call_id"):
        merged["call_id"] = extract_call_id(payload, call_obj)

    for field in ("transcript", "transcript_with_tool_calls"):
        merged[field] = ensure_string(merged.get(field))

    if isinstance(merged.get("metadata"), dict) is False:
        merged["metadata"] = {}
    if isinstance(merged.get("retell_llm_dynamic_variables"), dict) is False:
        merged["retell_llm_dynamic_variables"] = {}

    if isinstance(merged.get("call_analysis"), dict) is False:
        merged["call_analysis"] = {}

    start_ts = merged.get("start_timestamp")
    end_ts = merged.get("end_timestamp")
    duration_ms = derive_duration_ms(start_ts, end_ts)
    if duration_ms is not None:
        merged["duration_ms"] = duration_ms

    return merged


def to_int_timestamp(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    value_str = ensure_string(value)
    if not value_str:
        return None
    if value_str.isdigit():
        return int(value_str)
    try:
        return int(float(value_str))
    except ValueError:
        return None


def derive_duration_ms(start_value: Any, end_value: Any) -> int | None:
    start_ts = to_int_timestamp(start_value)
    end_ts = to_int_timestamp(end_value)
    if start_ts is None or end_ts is None or end_ts < start_ts:
        return None
    return end_ts - start_ts


def summarize_event(
    event_id: str,
    event_name: str,
    call_id: str,
    agent_id: str,
    received_at: str,
    signature_status: str,
    raw_size: int,
    payload: dict[str, Any],
) -> dict[str, Any]:
    call_obj = extract_call_object(payload)
    transcript = ensure_string(call_obj.get("transcript"))
    transcript_tool_calls = ensure_string(call_obj.get("transcript_with_tool_calls"))
    return {
        "event_id": event_id,
        "event": event_name,
        "call_id": call_id,
        "agent_id": agent_id,
        "received_at": received_at,
        "signature_status": signature_status,
        "raw_body_bytes": raw_size,
        "call_status": ensure_string(call_obj.get("call_status")),
        "direction": ensure_string(call_obj.get("direction")),
        "transcript_chars": len(transcript),
        "transcript_with_tool_calls_chars": len(transcript_tool_calls),
        "has_call_analysis": isinstance(call_obj.get("call_analysis"), dict) and bool(call_obj.get("call_analysis")),
        "has_recording_url": bool(ensure_string(call_obj.get("recording_url"))),
    }


def build_snapshot_summary(snapshot: dict[str, Any]) -> dict[str, Any]:
    call_state = snapshot.get("call_state") if isinstance(snapshot.get("call_state"), dict) else {}
    transcript = ensure_string(call_state.get("transcript"))
    return {
        "call_id": snapshot.get("call_id", ""),
        "agent_id": snapshot.get("agent_id", ""),
        "latest_event": snapshot.get("latest_event", ""),
        "last_received_at": snapshot.get("last_received_at", ""),
        "call_status": ensure_string(call_state.get("call_status")),
        "direction": ensure_string(call_state.get("direction")),
        "from_number": ensure_string(call_state.get("from_number")),
        "to_number": ensure_string(call_state.get("to_number")),
        "start_timestamp": call_state.get("start_timestamp"),
        "end_timestamp": call_state.get("end_timestamp"),
        "duration_ms": call_state.get("duration_ms"),
        "recording_url": ensure_string(call_state.get("recording_url")),
        "recording_multi_channel_url": ensure_string(call_state.get("recording_multi_channel_url")),
        "disconnection_reason": ensure_string(call_state.get("disconnection_reason")),
        "payload_count": snapshot.get("payload_count", 0),
        "event_counts": snapshot.get("event_counts", {}),
        "transcript_preview": transcript[:140],
    }


def load_existing_snapshots() -> dict[str, dict[str, Any]]:
    ensure_dirs()
    snapshots: dict[str, dict[str, Any]] = {}
    for path in sorted(SNAPSHOT_DIR.glob("*.json")):
        loaded = load_json_file(path)
        if not loaded:
            continue
        call_id = ensure_string(loaded.get("call_id"))
        if call_id:
            snapshots[call_id] = loaded
    return snapshots


CALL_SNAPSHOTS = load_existing_snapshots()


def save_snapshot(snapshot: dict[str, Any]) -> None:
    call_id = ensure_string(snapshot.get("call_id"))
    if not call_id:
        return
    snapshot_path = SNAPSHOT_DIR / f"{safe_filename(call_id)}.json"
    write_json_file(snapshot_path, snapshot)
    CALL_SNAPSHOTS[call_id] = snapshot


def update_snapshot(
    payload: dict[str, Any],
    event_name: str,
    received_at: str,
    event_id: str,
    signature_status: str,
    signature_valid: bool,
    raw_size: int,
) -> dict[str, Any]:
    call_obj = extract_call_object(payload)
    call_id = extract_call_id(payload, call_obj)
    agent_id = extract_agent_id(payload, call_obj)

    previous = CALL_SNAPSHOTS.get(call_id)
    if previous is None and call_id.startswith("unknown_"):
        previous = None

    merged_call_state = merge_call_state(previous.get("call_state") if isinstance(previous, dict) else None, payload)
    merged_call_state["call_id"] = call_id
    if agent_id:
        merged_call_state["agent_id"] = agent_id

    history = []
    event_counts: dict[str, int] = {}
    first_received_at = received_at
    if isinstance(previous, dict):
        history = list(previous.get("recent_events", []))
        event_counts = dict(previous.get("event_counts", {}))
        first_received_at = ensure_string(previous.get("first_received_at")) or received_at

    event_counts[event_name] = int(event_counts.get(event_name, 0)) + 1

    event_summary = summarize_event(
        event_id=event_id,
        event_name=event_name,
        call_id=call_id,
        agent_id=agent_id,
        received_at=received_at,
        signature_status=signature_status,
        raw_size=raw_size,
        payload=payload,
    )

    history.append(event_summary)
    history = history[-100:]

    snapshot = {
        "call_id": call_id,
        "agent_id": agent_id,
        "first_received_at": first_received_at,
        "last_received_at": received_at,
        "latest_event": event_name,
        "last_event_id": event_id,
        "signature_status": signature_status,
        "signature_valid": signature_valid,
        "payload_count": int(previous.get("payload_count", 0)) + 1 if isinstance(previous, dict) else 1,
        "event_counts": event_counts,
        "recent_events": history,
        "call_state": merged_call_state,
        "call_status": ensure_string(merged_call_state.get("call_status")),
        "direction": ensure_string(merged_call_state.get("direction")),
        "from_number": ensure_string(merged_call_state.get("from_number")),
        "to_number": ensure_string(merged_call_state.get("to_number")),
        "start_timestamp": merged_call_state.get("start_timestamp"),
        "end_timestamp": merged_call_state.get("end_timestamp"),
        "duration_ms": merged_call_state.get("duration_ms"),
        "recording_url": ensure_string(merged_call_state.get("recording_url")),
        "recording_multi_channel_url": ensure_string(merged_call_state.get("recording_multi_channel_url")),
        "disconnection_reason": ensure_string(merged_call_state.get("disconnection_reason")),
        "transcript": ensure_string(merged_call_state.get("transcript")),
        "transcript_with_tool_calls": ensure_string(merged_call_state.get("transcript_with_tool_calls")),
        "metadata": merged_call_state.get("metadata") if isinstance(merged_call_state.get("metadata"), dict) else {},
        "retell_llm_dynamic_variables": merged_call_state.get("retell_llm_dynamic_variables")
        if isinstance(merged_call_state.get("retell_llm_dynamic_variables"), dict)
        else {},
        "call_analysis": merged_call_state.get("call_analysis") if isinstance(merged_call_state.get("call_analysis"), dict) else {},
        "summary": build_snapshot_summary(
            {
                "call_id": call_id,
                "agent_id": agent_id,
                "latest_event": event_name,
                "last_received_at": received_at,
                "payload_count": int(previous.get("payload_count", 0)) + 1 if isinstance(previous, dict) else 1,
                "event_counts": event_counts,
                "call_state": merged_call_state,
            }
        ),
    }

    save_snapshot(snapshot)
    return snapshot


def event_route_allowed(path: str) -> bool:
    return path in EVENT_ROUTES


def record_error(reason: str, body_text: str, remote_addr: str, request_path: str) -> None:
    record = {
        "timestamp": iso_now(),
        "reason": reason,
        "remote_addr": remote_addr,
        "path": request_path,
        "body_preview": compact_whitespace(body_text)[:500],
    }
    append_jsonl(current_error_log_path(), record)


def list_snapshots(limit: int | None = None) -> list[dict[str, Any]]:
    snapshots = sorted(
        (build_snapshot_summary(snapshot) for snapshot in CALL_SNAPSHOTS.values()),
        key=lambda item: item.get("last_received_at", ""),
        reverse=True,
    )
    if limit is not None:
        return snapshots[:limit]
    return snapshots


def get_snapshot(call_id: str) -> dict[str, Any] | None:
    return CALL_SNAPSHOTS.get(call_id)


def get_recent_events(call_id: str, limit: int = 50) -> list[dict[str, Any]]:
    snapshot = CALL_SNAPSHOTS.get(call_id)
    if not snapshot:
        return []
    events = snapshot.get("recent_events", [])
    if not isinstance(events, list):
        return []
    return events[-limit:]


def process_webhook(raw_body: bytes, headers: Any, remote_addr: str, request_path: str) -> tuple[int, dict[str, Any]]:
    body_text = raw_body.decode("utf-8", errors="replace") if raw_body else "{}"
    signature_header = headers.get("x-retell-signature") or headers.get("X-Retell-Signature") or ""
    is_valid, signature_status = verify_signature(body_text, signature_header, WEBHOOK_SECRET)
    if not is_valid:
        record_error(signature_status, body_text, remote_addr, request_path)
        return 401, {"success": False, "message": f"Invalid Retell signature: {signature_status}"}

    try:
        payload = json.loads(body_text or "{}")
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
    except Exception as exc:  # noqa: BLE001
        record_error(f"invalid_json:{exc}", body_text, remote_addr, request_path)
        return 400, {"success": False, "message": f"Invalid JSON body: {exc}"}

    event_name = extract_event_name(payload)
    call_obj = extract_call_object(payload)
    call_id = extract_call_id(payload, call_obj)
    agent_id = extract_agent_id(payload, call_obj)
    received_at = iso_now()
    event_id = f"evt_{uuid.uuid4().hex[:10]}"

    event_record = {
        "timestamp": received_at,
        "event_id": event_id,
        "event": event_name,
        "call_id": call_id,
        "agent_id": agent_id,
        "remote_addr": remote_addr,
        "request_path": request_path,
        "signature_status": signature_status,
        "raw_body_bytes": len(raw_body),
        "payload": payload,
    }

    with CALL_SNAPSHOT_LOCK:
        append_jsonl(current_event_log_path(), event_record)
        snapshot = update_snapshot(
            payload=payload,
            event_name=event_name,
            received_at=received_at,
            event_id=event_id,
            signature_status=signature_status,
            signature_valid=is_valid,
            raw_size=len(raw_body),
        )

    log_debug(f"retell webhook stored: {event_name} {call_id}")
    return 200, {
        "success": True,
        "event": event_name,
        "call_id": call_id,
        "agent_id": agent_id,
        "event_id": event_id,
        "received_at": received_at,
        "snapshot_path": str((SNAPSHOT_DIR / f"{safe_filename(call_id)}.json").resolve()),
    }


class CallLoggingWebhookHandler(BaseHTTPRequestHandler):
    server_version = "MEEMAHCallLoggingWebhook/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_empty(self, status_code: int) -> None:
        self.send_response(status_code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed_url = urlparse(self.path)
        path = parsed_url.path.rstrip("/") or "/"

        if path == "/health":
            self._send_json(
                200,
                {
                    "success": True,
                    "status": "ok",
                    "timestamp": iso_now(),
                    "host": DEFAULT_HOST,
                    "port": DEFAULT_PORT,
                    "path": DEFAULT_PATH,
                    "signature_enabled": bool(WEBHOOK_SECRET),
                    "signature_max_age_seconds": DEFAULT_SIGNATURE_MAX_AGE_SECONDS,
                    "call_count": len(CALL_SNAPSHOTS),
                    "storage_root": str(CALL_LOG_ROOT),
                },
            )
            return

        if path == "/calls":
            query = parse_qs(parsed_url.query)
            limit_value = query.get("limit", ["0"])[0]
            limit = int(limit_value) if limit_value.isdigit() and int(limit_value) > 0 else None
            event_filter = ensure_string(query.get("event", [""])[0])
            records = list_snapshots(limit=None)
            if event_filter:
                records = [record for record in records if record.get("latest_event") == event_filter]
            if limit is not None:
                records = records[:limit]
            self._send_json(200, {"success": True, "calls": records, "count": len(records)})
            return

        if path.startswith("/calls/") and path.endswith("/events"):
            call_id = path[len("/calls/") : -len("/events")].strip("/")
            snapshot = get_snapshot(call_id)
            if snapshot is None:
                self._send_json(404, {"success": False, "message": f"Call not found: {call_id}"})
                return
            self._send_json(
                200,
                {
                    "success": True,
                    "call_id": call_id,
                    "events": get_recent_events(call_id),
                    "count": len(get_recent_events(call_id)),
                },
            )
            return

        if path.startswith("/calls/"):
            call_id = path[len("/calls/") :].strip("/")
            snapshot = get_snapshot(call_id)
            if snapshot is None:
                self._send_json(404, {"success": False, "message": f"Call not found: {call_id}"})
                return
            self._send_json(200, {"success": True, "snapshot": snapshot})
            return

        self._send_json(404, {"success": False, "message": "Not found"})

    def do_POST(self) -> None:  # noqa: N802
        parsed_url = urlparse(self.path)
        path = parsed_url.path.rstrip("/") or "/"
        if not event_route_allowed(path):
            self._send_json(404, {"success": False, "message": "Not found"})
            return

        content_length = int(self.headers.get("Content-Length", "0") or "0")
        raw_body = self.rfile.read(content_length) if content_length else b"{}"
        status_code, response_payload = process_webhook(
            raw_body=raw_body,
            headers=self.headers,
            remote_addr=self.client_address[0] if self.client_address else "",
            request_path=path,
        )
        self._send_json(status_code, response_payload)


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    ensure_dirs()
    server = ThreadingHTTPServer((host, port), CallLoggingWebhookHandler)
    print(f"Call logging webhook server listening on http://{host}:{port}{DEFAULT_PATH}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
