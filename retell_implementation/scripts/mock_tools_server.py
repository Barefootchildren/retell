from __future__ import annotations

import json
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from menu_match_helpers import (
    ROOT,
    RUNTIME_DIR,
    GROUP_PROTEINS,
    get_raw_items,
    get_structured_items,
    normalize,
    search_menu_items,
)

ORDER_LEADS_DIR = RUNTIME_DIR / "order_leads"
CALLBACK_DIR = RUNTIME_DIR / "callback_requests"
STRUCTURED_ITEMS = get_structured_items()
RAW_ITEMS = get_raw_items()

ORDER_SESSIONS: dict[str, dict[str, Any]] = {}


def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def ensure_runtime_dirs() -> None:
    ORDER_LEADS_DIR.mkdir(parents=True, exist_ok=True)
    CALLBACK_DIR.mkdir(parents=True, exist_ok=True)


def get_item(item_id: str) -> tuple[dict[str, Any] | None, str]:
    if item_id in STRUCTURED_ITEMS:
        return STRUCTURED_ITEMS[item_id], "structured"
    if item_id in RAW_ITEMS:
        return RAW_ITEMS[item_id], "raw_menu"
    return None, "missing"


def get_item_details(item_id: str) -> dict[str, Any]:
    item, source = get_item(item_id)
    if item is None:
        return {"success": False, "message": f"Item not found: {item_id}"}

    details = dict(item)
    details["source"] = source
    if source == "raw_menu":
        details.setdefault("notes", []).append("This item came from raw menu text and may need staff confirmation for exact options.")

    return {"success": True, "item": details}


def protein_matches(variant: dict[str, Any], protein: str | None) -> bool:
    if not protein:
        return True
    normalized_protein = normalize(protein)
    group = variant.get("group")
    label = normalize(variant.get("label", ""))
    if group:
        return normalized_protein in GROUP_PROTEINS.get(group, set())
    if label:
        return normalized_protein in label
    return True


def size_matches(variant: dict[str, Any], size: str | None) -> bool:
    if not size:
        return True
    return normalize(variant.get("size", "")) == normalize(size)


def resolve_price(item: dict[str, Any], size: str | None, protein: str | None) -> float:
    variants = item.get("variants", [])
    if not variants:
        return 0.0

    for variant in variants:
        if size_matches(variant, size) and protein_matches(variant, protein):
            return float(variant.get("price", 0.0))

    for variant in variants:
        if size_matches(variant, size):
            return float(variant.get("price", 0.0))

    return float(variants[0].get("price", 0.0))


def build_order_summary(lines: list[dict[str, Any]]) -> str:
    parts = []
    for line in lines:
        detail_bits = []
        if line.get("size"):
            detail_bits.append(line["size"])
        if line.get("protein"):
            detail_bits.append(line["protein"])
        if line.get("spice_level"):
            detail_bits.append(line["spice_level"])
        if line.get("modifiers"):
            detail_bits.extend(line["modifiers"])
        if line.get("notes"):
            detail_bits.append(line["notes"])

        details = f" ({', '.join(detail_bits)})" if detail_bits else ""
        parts.append(
            f"{line['quantity']} x {line['name']}{details} - ${line['line_total']:.2f}"
        )
    return "; ".join(parts)


def upsert_order_item(payload: dict[str, Any]) -> dict[str, Any]:
    item_id = payload.get("item_id")
    quantity = int(payload.get("quantity", 1))
    item, source = get_item(item_id)
    if item is None:
        return {"success": False, "message": f"Unknown item_id: {item_id}"}

    order_session_id = payload.get("order_session_id") or f"order_{uuid.uuid4().hex[:10]}"
    session = ORDER_SESSIONS.setdefault(order_session_id, {"lines": []})

    unit_price = resolve_price(item, payload.get("size"), payload.get("protein"))
    line_total = unit_price * quantity
    line = {
        "line_id": f"line_{uuid.uuid4().hex[:8]}",
        "item_id": item_id,
        "name": item["name"],
        "source": source,
        "quantity": quantity,
        "size": payload.get("size"),
        "protein": payload.get("protein"),
        "modifiers": payload.get("modifiers") or [],
        "spice_level": payload.get("spice_level"),
        "notes": payload.get("notes"),
        "unit_price": unit_price,
        "line_total": line_total,
    }
    session["lines"].append(line)

    subtotal = sum(entry["line_total"] for entry in session["lines"])
    return {
        "success": True,
        "order_session_id": order_session_id,
        "line_id": line["line_id"],
        "subtotal": round(subtotal, 2),
        "order_summary": build_order_summary(session["lines"]),
        "line": line,
    }


def remove_order_item(payload: dict[str, Any]) -> dict[str, Any]:
    order_session_id = payload.get("order_session_id")
    line_id = payload.get("line_id")
    session = ORDER_SESSIONS.get(order_session_id)
    if session is None:
        return {"success": False, "message": "Order session not found."}

    before = len(session["lines"])
    session["lines"] = [line for line in session["lines"] if line["line_id"] != line_id]
    if len(session["lines"]) == before:
        return {"success": False, "message": "Line item not found."}

    subtotal = sum(entry["line_total"] for entry in session["lines"])
    return {
        "success": True,
        "order_session_id": order_session_id,
        "subtotal": round(subtotal, 2),
        "order_summary": build_order_summary(session["lines"]),
    }


def quote_order(payload: dict[str, Any]) -> dict[str, Any]:
    order_session_id = payload.get("order_session_id")
    session = ORDER_SESSIONS.get(order_session_id)
    if session is None:
        return {"success": False, "message": "Order session not found."}

    subtotal = sum(entry["line_total"] for entry in session["lines"])
    return {
        "success": True,
        "order_session_id": order_session_id,
        "order_type": payload.get("order_type", "pickup"),
        "item_count": len(session["lines"]),
        "subtotal": round(subtotal, 2),
        "order_summary": build_order_summary(session["lines"]),
        "lines": session["lines"],
    }


def save_json_record(directory: Path, prefix: str, id_field: str, payload: dict[str, Any]) -> str:
    ensure_runtime_dirs()
    record_id = f"{prefix}_{uuid.uuid4().hex[:10]}"
    payload_to_write = dict(payload)
    payload_to_write[id_field] = record_id
    output_path = directory / f"{now_stamp()}_{record_id}.json"
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(payload_to_write, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return record_id


def save_order_lead(payload: dict[str, Any]) -> dict[str, Any]:
    record = {
        "lead_id": "",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "customer_name": payload.get("customer_name"),
        "phone": payload.get("phone"),
        "order_summary": payload.get("order_summary"),
        "pickup_time": payload.get("pickup_time"),
        "special_notes": payload.get("special_notes"),
    }
    lead_id = save_json_record(ORDER_LEADS_DIR, "lead", "lead_id", record)
    record["lead_id"] = lead_id
    return {"success": True, **record}


def save_callback_request(payload: dict[str, Any]) -> dict[str, Any]:
    record = {
        "callback_id": "",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "reason": payload.get("reason"),
        "customer_name": payload.get("customer_name"),
        "phone": payload.get("phone"),
        "summary": payload.get("summary"),
    }
    callback_id = save_json_record(CALLBACK_DIR, "callback", "callback_id", record)
    record["callback_id"] = callback_id
    return {"success": True, **record}


ROUTES = {
    "/search-menu-items": search_menu_items,
    "/get-item-details": get_item_details,
    "/upsert-order-item": upsert_order_item,
    "/remove-order-item": remove_order_item,
    "/quote-order": quote_order,
    "/save-order-lead": save_order_lead,
    "/save-callback-request": save_callback_request,
}


class MockToolHandler(BaseHTTPRequestHandler):
    server_version = "MEEMAHMockTools/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _extract_tool_args(self, payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return {}
        args = payload.get("args")
        if isinstance(args, dict):
            return args
        return payload

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "structured_items": len(STRUCTURED_ITEMS),
                    "raw_items": len(RAW_ITEMS),
                },
            )
            return
        self._send_json(404, {"success": False, "message": "Not found."})

    def do_POST(self) -> None:
        route = self.path.rstrip("/")
        handler = ROUTES.get(route)
        if handler is None:
            self._send_json(404, {"success": False, "message": f"Unknown route: {self.path}"})
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(content_length) if content_length else b"{}"
        try:
            payload = json.loads(raw_body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._send_json(400, {"success": False, "message": "Invalid JSON body."})
            return

        tool_args = self._extract_tool_args(payload)

        try:
            if route == "/search-menu-items":
                result = handler(tool_args.get("query", ""), tool_args.get("category"))
            elif route == "/get-item-details":
                result = handler(tool_args.get("item_id", ""))
            else:
                result = handler(tool_args)
        except Exception as exc:  # pragma: no cover - safety net for manual runs
            self._send_json(500, {"success": False, "message": str(exc)})
            return

        self._send_json(200, result)


def main() -> None:
    ensure_runtime_dirs()
    host = "127.0.0.1"
    port = 8787
    server = ThreadingHTTPServer((host, port), MockToolHandler)
    print(f"MEEMAH mock tool server listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
