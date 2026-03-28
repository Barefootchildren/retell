#!/usr/bin/env python3
"""Validate normalize_user_utterance fixtures and optionally hit a local server.

This script is intentionally small and non-destructive:
- It validates the fixture JSON shape.
- If --url is provided, it posts selected cases to the endpoint.
- It never edits files or touches Retell config.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable
from urllib import error, request


REQUIRED_TOP_LEVEL_KEYS = {"schema_version", "suite_name", "cases"}
REQUIRED_CASE_KEYS = {
    "id",
    "language",
    "stage",
    "purpose",
    "raw_utterance",
    "recent_transcript",
    "order_snapshot",
    "candidate_hint",
    "expected",
}
REQUIRED_EXPECTED_KEYS = {"intent", "needs_confirmation", "confidence_floor", "contains"}
ALLOWED_LANGUAGES = {"zh-CN", "en-US"}
ALLOWED_STAGES = {"menu_search", "order_review", "callback"}


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    ok: bool
    detail: str


def load_fixture(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("fixture root must be a JSON object")
    return data


def ensure_string(value: Any, field: str) -> None:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")


def validate_fixture(data: dict[str, Any]) -> list[dict[str, Any]]:
    missing = REQUIRED_TOP_LEVEL_KEYS - set(data)
    if missing:
        raise ValueError(f"fixture missing top-level keys: {sorted(missing)}")

    if not isinstance(data["schema_version"], int):
        raise ValueError("schema_version must be an integer")
    ensure_string(data["suite_name"], "suite_name")

    cases = data["cases"]
    if not isinstance(cases, list) or not cases:
        raise ValueError("cases must be a non-empty array")

    seen_ids: set[str] = set()
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError(f"case #{index} must be an object")
        missing_case = REQUIRED_CASE_KEYS - set(case)
        if missing_case:
            raise ValueError(f"case #{index} missing keys: {sorted(missing_case)}")

        case_id = case["id"]
        ensure_string(case_id, f"cases[{index}].id")
        if case_id in seen_ids:
            raise ValueError(f"duplicate case id: {case_id}")
        seen_ids.add(case_id)

        language = case["language"]
        stage = case["stage"]
        if language not in ALLOWED_LANGUAGES:
            raise ValueError(f"case {case_id}: unsupported language {language!r}")
        if stage not in ALLOWED_STAGES:
            raise ValueError(f"case {case_id}: unsupported stage {stage!r}")

        for field in ["purpose", "raw_utterance", "recent_transcript", "order_snapshot", "candidate_hint"]:
            ensure_string(case[field], f"cases[{index}].{field}")

        expected = case["expected"]
        if not isinstance(expected, dict):
            raise ValueError(f"case {case_id}: expected must be an object")
        missing_expected = REQUIRED_EXPECTED_KEYS - set(expected)
        if missing_expected:
            raise ValueError(f"case {case_id}: expected missing keys {sorted(missing_expected)}")

        if not isinstance(expected["intent"], str):
            raise ValueError(f"case {case_id}: expected.intent must be a string")
        if not isinstance(expected["needs_confirmation"], bool):
            raise ValueError(f"case {case_id}: expected.needs_confirmation must be a boolean")
        if not isinstance(expected["confidence_floor"], (int, float)):
            raise ValueError(f"case {case_id}: expected.confidence_floor must be numeric")

        contains = expected["contains"]
        if not isinstance(contains, dict):
            raise ValueError(f"case {case_id}: expected.contains must be an object")
        for field_name, terms in contains.items():
            if not isinstance(field_name, str):
                raise ValueError(f"case {case_id}: contains key must be a string")
            if not isinstance(terms, list) or not terms:
                raise ValueError(f"case {case_id}: contains[{field_name}] must be a non-empty array")
            for term in terms:
                ensure_string(term, f"case {case_id}: contains[{field_name}] item")

    return cases


def select_cases(cases: list[dict[str, Any]], case_ids: list[str] | None, limit: int | None) -> list[dict[str, Any]]:
    selected = cases
    if case_ids:
        wanted = set(case_ids)
        selected = [case for case in selected if case["id"] in wanted]
        missing = wanted - {case["id"] for case in selected}
        if missing:
            raise ValueError(f"unknown case id(s): {sorted(missing)}")
    if limit is not None:
        selected = selected[:limit]
    return selected


def build_payload(case: dict[str, Any], envelope: str) -> dict[str, Any]:
    payload = {
        "language": case["language"],
        "stage": case["stage"],
        "raw_utterance": case["raw_utterance"],
        "recent_transcript": case["recent_transcript"],
        "order_snapshot": case["order_snapshot"],
        "candidate_hint": case["candidate_hint"],
    }
    if envelope == "retell":
        return {
            "args": payload,
            "call": {
                "transcript": case["recent_transcript"] or case["raw_utterance"],
                "transcript_object": [],
            },
        }
    return payload


def post_json(url: str, payload: dict[str, Any], timeout: float) -> tuple[int, dict[str, Any] | None, str]:
    req = request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            parsed = json.loads(body) if body else None
            if parsed is not None and not isinstance(parsed, dict):
                raise ValueError("response JSON must be an object")
            return resp.status, parsed, body
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return exc.code, None, body


def validate_response_shape(case_id: str, response: dict[str, Any]) -> None:
    required = {"normalized_text", "intent", "confidence", "needs_confirmation", "confirmation_prompt"}
    missing = required - set(response)
    if missing:
        raise ValueError(f"case {case_id}: response missing keys {sorted(missing)}")
    if not isinstance(response["normalized_text"], str):
        raise ValueError(f"case {case_id}: normalized_text must be a string")
    if not isinstance(response["intent"], str):
        raise ValueError(f"case {case_id}: intent must be a string")
    if not isinstance(response["confidence"], (int, float)):
        raise ValueError(f"case {case_id}: confidence must be numeric")
    if not isinstance(response["needs_confirmation"], bool):
        raise ValueError(f"case {case_id}: needs_confirmation must be a boolean")
    if not isinstance(response["confirmation_prompt"], str):
        raise ValueError(f"case {case_id}: confirmation_prompt must be a string")


def run_http_smoke(url: str, cases: list[dict[str, Any]], envelope: str, timeout: float) -> list[CaseResult]:
    results: list[CaseResult] = []
    for case in cases:
        payload = build_payload(case, envelope)
        status, parsed, body = post_json(url, payload, timeout)
        if status >= 400:
            results.append(CaseResult(case["id"], False, f"HTTP {status}: {body[:300]}"))
            continue
        if parsed is None:
            results.append(CaseResult(case["id"], False, "empty or non-JSON response"))
            continue
        try:
            validate_response_shape(case["id"], parsed)
        except ValueError as exc:
            results.append(CaseResult(case["id"], False, str(exc)))
            continue
        results.append(CaseResult(case["id"], True, f"HTTP {status}"))
    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate normalize_user_utterance fixtures and optionally hit a local server.")
    parser.add_argument(
        "--fixture",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "fixtures" / "normalization_cases.json",
        help="Path to normalization_cases.json",
    )
    parser.add_argument("--url", help="Optional endpoint URL, for example http://127.0.0.1:8788/normalize-user-utterance")
    parser.add_argument("--case-id", action="append", dest="case_ids", help="Only run the named case. Can be repeated.")
    parser.add_argument("--limit", type=int, help="Only run the first N selected cases.")
    parser.add_argument("--timeout", type=float, default=5.0, help="HTTP timeout in seconds.")
    parser.add_argument(
        "--envelope",
        choices=("direct", "retell"),
        default="direct",
        help="Send direct JSON or a Retell-like envelope.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    data = load_fixture(args.fixture)
    cases = validate_fixture(data)
    selected = select_cases(cases, args.case_ids, args.limit)

    print(f"Fixture OK: {args.fixture}")
    print(f"Cases loaded: {len(cases)}")
    print(f"Cases selected: {len(selected)}")

    if not args.url:
        for case in selected:
            print(f"- {case['id']}: fixture shape OK")
        return 0

    results = run_http_smoke(args.url, selected, args.envelope, args.timeout)
    failures = [result for result in results if not result.ok]
    for result in results:
        prefix = "OK" if result.ok else "FAIL"
        print(f"{prefix} {result.case_id}: {result.detail}")

    if failures:
        print(f"Smoke test failed: {len(failures)} case(s) did not pass.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
