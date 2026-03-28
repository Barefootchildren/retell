from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib import error, request

try:
    from menu_match_helpers import normalize, normalize_alias_key, search_menu_items
except ImportError:
    from mock_tools_server import normalize, normalize_alias_key, search_menu_items  # type: ignore

try:
    from call_logging_helpers import get_runtime_config as get_call_logging_runtime_config, process_retell_call_webhook
except ImportError:
    from scripts.call_logging_helpers import (  # type: ignore
        get_runtime_config as get_call_logging_runtime_config,
        process_retell_call_webhook,
    )


ROOT = Path(__file__).resolve().parents[1]
PROMPT_PATH = ROOT / "prompts" / "normalize_user_utterance_system.txt"
LOG_DIR = ROOT / "runtime" / "normalization_logs"

def normalize_provider_name(raw_provider: str) -> str:
    lowered = str(raw_provider or "").strip().lower().replace("-", "_")
    if lowered in {"openai"}:
        return "openai"
    if lowered in {"doubao_las", "las"}:
        return "doubao_las"
    return "doubao"


DEFAULT_PROVIDER = normalize_provider_name(os.environ.get("NORMALIZATION_PROVIDER", "doubao"))
DEFAULT_HOST = os.environ.get("NORMALIZATION_HOST", "127.0.0.1")
DEFAULT_PORT = int(os.environ.get("NORMALIZATION_PORT", "8788"))
DEFAULT_TIMEOUT_SECONDS = int(os.environ.get("NORMALIZATION_OPENAI_TIMEOUT_SECONDS", "12"))
DEFAULT_LOG_LEVEL = os.environ.get("NORMALIZATION_LOG_LEVEL", "info").lower()

PROVIDER_DEFAULTS = {
    "openai": {
        "model": "gpt-4.1-mini",
        "base_url": "https://api.openai.com/v1",
    },
    "doubao": {
        "model": "doubao-seed-1-8-251228",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
    },
    "doubao_las": {
        "model": "doubao-seed-1-8-251228",
        "base_url": "https://operator.las.cn-beijing.volces.com/api/v1",
    },
}

if DEFAULT_PROVIDER not in PROVIDER_DEFAULTS:
    DEFAULT_PROVIDER = "doubao"

def resolve_model(provider: str) -> str:
    explicit_model = ensure_string(os.environ.get("NORMALIZATION_MODEL"))
    if explicit_model:
        return explicit_model
    if provider == "doubao":
        return (
            ensure_string(os.environ.get("NORMALIZATION_ARK_ENDPOINT_ID"))
            or ensure_string(os.environ.get("ARK_ENDPOINT_ID"))
            or ensure_string(os.environ.get("DOUBAO_ENDPOINT_ID"))
            or PROVIDER_DEFAULTS[provider]["model"]
        )
    return PROVIDER_DEFAULTS[provider]["model"]


def resolve_base_url(provider: str) -> str:
    explicit_base_url = ensure_string(os.environ.get("NORMALIZATION_BASE_URL"))
    if explicit_base_url:
        return explicit_base_url.rstrip("/")
    if provider == "openai":
        return ensure_string(os.environ.get("OPENAI_BASE_URL") or PROVIDER_DEFAULTS[provider]["base_url"]).rstrip("/")
    if provider == "doubao":
        return ensure_string(
            os.environ.get("ARK_BASE_URL")
            or os.environ.get("DOUBAO_BASE_URL")
            or PROVIDER_DEFAULTS[provider]["base_url"]
        ).rstrip("/")
    return ensure_string(os.environ.get("DOUBAO_BASE_URL") or PROVIDER_DEFAULTS[provider]["base_url"]).rstrip("/")


def resolve_api_key_and_source(provider: str) -> tuple[str, str]:
    candidates: list[tuple[str, str]] = [("NORMALIZATION_API_KEY", ensure_string(os.environ.get("NORMALIZATION_API_KEY")))]
    if provider in {"doubao", "doubao_las"}:
        candidates.extend(
            [
                ("ARK_API_KEY", ensure_string(os.environ.get("ARK_API_KEY"))),
                ("DOUBAO_API_KEY", ensure_string(os.environ.get("DOUBAO_API_KEY"))),
            ]
        )
    else:
        candidates.append(("OPENAI_API_KEY", ensure_string(os.environ.get("OPENAI_API_KEY"))))

    for source, value in candidates:
        if value:
            return value, source
    return "", ""


def get_runtime_config() -> dict[str, str]:
    provider = DEFAULT_PROVIDER
    api_key, api_key_source = resolve_api_key_and_source(provider)
    return {
        "provider": provider,
        "model": resolve_model(provider),
        "base_url": resolve_base_url(provider),
        "api_key": api_key,
        "api_key_source": api_key_source,
    }

ALLOWED_INTENTS = {"order", "faq", "callback", "business", "staff", "unknown"}
ALLERGY_KEYWORDS = (
    "allergy",
    "allergic",
    "no peanut",
    "no peanuts",
    "peanut",
    "peanuts",
    "nuts",
    "nut allergy",
    "shellfish",
    "shrimp allergy",
    "花生",
    "坚果",
    "过敏",
    "海鲜过敏",
    "虾过敏",
)
BUSINESS_KEYWORDS = ("vendor", "sales", "recruiting", "job", "partnership", "marketing", "platform")
STAFF_KEYWORDS = ("manager", "owner", "staff", "boss", "员工", "老板", "经理")
FAQ_KEYWORDS = ("hours", "open", "close", "address", "location", "营业时间", "地址", "电话", "在哪")
SPICE_PATTERNS = {
    "no spice": ("no spice", "not spicy", "mild no spice", "不要辣", "不辣"),
    "mild": ("mild", "微辣", "少辣"),
    "medium": ("medium", "中辣"),
    "extra spicy": ("extra spicy", "very spicy", "特辣", "很辣"),
}
SIZE_PATTERNS = {
    "small": ("small", "小份", "小"),
    "medium": ("medium", "中份", "中"),
    "large": ("large", "大份", "大"),
}
EN_NUMBER_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "a": 1,
    "an": 1,
}
ZH_NUMBER_CHARS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
ORDER_FILLER_PATTERNS = [
    r"\bi(?: would|\'d)? like\b",
    r"\bi want\b",
    r"\bcan i get\b",
    r"\bgive me\b",
    r"\bplease\b",
    r"\bfor pickup\b",
    r"\bto go\b",
    r"\bwith\b",
    r"我要",
    r"我想要",
    r"给我",
    r"来个",
    r"来一?个",
    r"帮我",
]


def log_debug(message: str) -> None:
    if DEFAULT_LOG_LEVEL == "debug":
        print(message)


def read_system_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


SYSTEM_PROMPT = read_system_prompt()


def iso_now() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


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


def default_response(raw_text: str) -> dict[str, Any]:
    return {
        "normalized_text": raw_text,
        "intent": "unknown",
        "menu_query": "",
        "customer_name": "",
        "phone": "",
        "pickup_time": "",
        "allergy_notes": "",
        "quantity": 0,
        "size": "",
        "spice_level": "",
        "notes": "",
        "confidence": 0.2,
        "needs_confirmation": True,
        "confirmation_prompt": "",
    }


def clamp_confidence(value: Any) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.2
    return max(0.0, min(1.0, numeric))


def normalize_language(language: str, raw_text: str, recent_transcript: str) -> str:
    normalized_language = ensure_string(language).lower()
    if normalized_language.startswith("zh"):
        return "zh-CN"
    if normalized_language.startswith("en"):
        return "en-US"
    sample = f"{raw_text} {recent_transcript}"
    if re.search(r"[\u4e00-\u9fff]", sample):
        return "zh-CN"
    return "en-US"


def normalize_stage(stage: str, order_snapshot: str, raw_text: str, recent_transcript: str) -> str:
    normalized_stage = ensure_string(stage).lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "menu": "menu_search",
        "search": "menu_search",
        "menu_search": "menu_search",
        "order_review": "order_review",
        "review": "order_review",
        "callback": "callback",
    }
    if normalized_stage in aliases:
        return aliases[normalized_stage]
    if ensure_string(order_snapshot):
        return "order_review"
    sample = f"{raw_text} {recent_transcript}".lower()
    if "call me back" in sample or "callback" in sample or "回电" in sample or "回拨" in sample:
        return "callback"
    return "menu_search"


def normalize_speaker(value: str) -> str:
    lowered = ensure_string(value).lower()
    if lowered in {"user", "caller", "customer", "human"}:
        return "user"
    if lowered in {"agent", "assistant", "bot"}:
        return "agent"
    return "unknown"


def extract_transcript_entries(value: Any) -> list[dict[str, str]]:
    entries: list[dict[str, str]] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
            return

        if isinstance(node, dict):
            speaker = normalize_speaker(
                node.get("speaker")
                or node.get("role")
                or node.get("participant")
                or node.get("author")
                or ""
            )
            text = ensure_string(
                node.get("text")
                or node.get("transcript")
                or node.get("utterance")
                or node.get("message")
                or node.get("content")
                or ""
            )
            if text:
                entries.append({"speaker": speaker, "text": text})
                return
            for child in node.values():
                walk(child)

    walk(value)
    return entries


def build_recent_transcript(entries: list[dict[str, str]], fallback: str = "") -> str:
    if not entries:
        return compact_whitespace(fallback)
    lines = [f"{entry['speaker']}: {entry['text']}" for entry in entries[-6:] if entry.get("text")]
    return compact_whitespace(" | ".join(lines))


def extract_last_user_utterance(entries: list[dict[str, str]]) -> str:
    for entry in reversed(entries):
        if entry.get("speaker") == "user" and entry.get("text"):
            return entry["text"]
    if entries:
        return entries[-1].get("text", "")
    return ""


def parse_payload(payload: dict[str, Any]) -> dict[str, Any]:
    args = payload.get("args")
    if not isinstance(args, dict):
        args = payload
    call = payload.get("call")
    if not isinstance(call, dict):
        call = {}

    transcript_entries = extract_transcript_entries(call.get("transcript_object"))
    recent_transcript = ensure_string(args.get("recent_transcript")) or ensure_string(call.get("transcript"))
    recent_transcript = recent_transcript or build_recent_transcript(transcript_entries)
    raw_utterance = ensure_string(args.get("raw_utterance")) or extract_last_user_utterance(transcript_entries)
    if not raw_utterance and recent_transcript:
        raw_utterance = recent_transcript.split("|")[-1].split(":", 1)[-1].strip()

    order_snapshot = ensure_string(args.get("order_snapshot"))
    candidate_hint = ensure_string(args.get("candidate_hint"))

    language = normalize_language(ensure_string(args.get("language")), raw_utterance, recent_transcript)
    stage = normalize_stage(ensure_string(args.get("stage")), order_snapshot, raw_utterance, recent_transcript)

    return {
        "language": language,
        "stage": stage,
        "raw_utterance": compact_whitespace(raw_utterance),
        "recent_transcript": compact_whitespace(recent_transcript),
        "order_snapshot": order_snapshot,
        "candidate_hint": candidate_hint,
        "call": call,
    }


def zh_number_to_int(token: str) -> int | None:
    if not token:
        return None
    if token.isdigit():
        return int(token)
    if token == "十":
        return 10
    if len(token) == 1 and token in ZH_NUMBER_CHARS:
        return ZH_NUMBER_CHARS[token]
    if "十" in token:
        left, _, right = token.partition("十")
        left_value = 1 if left == "" else ZH_NUMBER_CHARS.get(left)
        right_value = 0 if right == "" else ZH_NUMBER_CHARS.get(right)
        if left_value is None or right_value is None:
            return None
        return left_value * 10 + right_value
    total = 0
    for char in token:
        if char not in ZH_NUMBER_CHARS:
            return None
        total = total * 10 + ZH_NUMBER_CHARS[char]
    return total


def extract_quantity(text: str, language: str) -> int:
    lowered = ensure_string(text).lower()
    digit_match = re.search(r"\b(\d{1,2})\s*(?:x|orders?|order|items?)?\b", lowered)
    if digit_match:
        value = int(digit_match.group(1))
        if 1 <= value <= 20:
            return value

    if language == "zh-CN":
        zh_match = re.search(r"([零一二两三四五六七八九十\d]{1,3})\s*(?:个|份|碗|盒|单)", text)
        if zh_match:
            parsed = zh_number_to_int(zh_match.group(1))
            if parsed and 1 <= parsed <= 20:
                return parsed

    for word, value in EN_NUMBER_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", lowered):
            return value
    return 0


def digitize_text(text: str) -> str:
    value = f" {ensure_string(text).lower()} "
    for word, digit in {
        "zero": "0",
        "oh": "0",
        "one": "1",
        "two": "2",
        "three": "3",
        "four": "4",
        "five": "5",
        "six": "6",
        "seven": "7",
        "eight": "8",
        "nine": "9",
    }.items():
        value = re.sub(rf"\b{re.escape(word)}\b", f" {digit} ", value)
    for char, digit in ZH_NUMBER_CHARS.items():
        value = value.replace(char, str(digit))
    return compact_whitespace(value)


def extract_phone(text: str) -> str:
    digitish = digitize_text(text)
    candidates = re.findall(r"(?:\+?\d[\s().-]*){7,15}", digitish)
    cleaned_candidates = []
    for candidate in candidates:
        digits = re.sub(r"\D", "", candidate)
        if 7 <= len(digits) <= 15:
            cleaned_candidates.append(digits)
    if not cleaned_candidates:
        return ""
    return max(cleaned_candidates, key=len)


def format_pickup_time(hour: int, minute: int = 0, meridiem: str = "") -> str:
    meridiem = meridiem.lower()
    if meridiem in {"pm", "p.m."}:
        return f"{hour}:{minute:02d} pm"
    if meridiem in {"am", "a.m."}:
        return f"{hour}:{minute:02d} am"
    return f"{hour}:{minute:02d}"


def extract_pickup_time(text: str, language: str) -> str:
    lowered = ensure_string(text).lower()
    digit_match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", lowered)
    if digit_match:
        hour = int(digit_match.group(1))
        minute = int(digit_match.group(2) or "0")
        if 0 <= hour <= 12 and 0 <= minute <= 59:
            return format_pickup_time(hour, minute, digit_match.group(3) or "")

    if language == "zh-CN":
        zh_match = re.search(r"([零一二两三四五六七八九十\d]{1,3})点(?:(半)|([零一二两三四五六七八九十\d]{1,3})分?)?", text)
        if zh_match:
            hour = zh_number_to_int(zh_match.group(1))
            if hour is not None:
                if zh_match.group(2):
                    return f"{hour}:30"
                minute_token = zh_match.group(3)
                minute = zh_number_to_int(minute_token) if minute_token else 0
                if minute is not None:
                    return f"{hour}:{minute:02d}"
    return ""


def detect_spice_level(text: str) -> str:
    lowered = ensure_string(text).lower()
    for label, patterns in SPICE_PATTERNS.items():
        if any(pattern in lowered for pattern in patterns):
            return label
    return ""


def detect_size(text: str) -> str:
    lowered = ensure_string(text).lower()
    for label, patterns in SIZE_PATTERNS.items():
        if any(pattern in lowered for pattern in patterns):
            return label
    return ""


def extract_allergy_notes(text: str) -> str:
    lowered = ensure_string(text).lower()
    if "peanut" in lowered or "花生" in text:
        return "no peanuts / peanut allergy"
    if "shellfish" in lowered or "海鲜过敏" in text or "虾过敏" in text:
        return "shellfish allergy"
    if "nut" in lowered or "坚果" in text:
        return "nut allergy"
    if any(keyword in lowered for keyword in ("allergy", "allergic")) or "过敏" in text:
        return compact_whitespace(text)
    return ""


def detect_intent(stage: str, text: str) -> str:
    lowered = ensure_string(text).lower()
    if stage == "callback":
        return "callback"
    if any(keyword in lowered for keyword in BUSINESS_KEYWORDS):
        return "business"
    if any(keyword in lowered for keyword in STAFF_KEYWORDS):
        return "staff"
    if any(keyword in lowered for keyword in FAQ_KEYWORDS):
        return "faq"
    if stage in {"menu_search", "order_review"}:
        return "order"
    return "unknown"


def extract_customer_name(text: str, language: str) -> str:
    compact_text = ensure_string(text)
    if language == "zh-CN":
        match = re.search(r"(?:我姓|名字是|叫)([\u4e00-\u9fffA-Za-z]{1,8})", compact_text)
        if match:
            return match.group(1)
        return ""

    match = re.search(r"(?:name is|this is|i am|i'm)\s+([A-Za-z][A-Za-z\s'-]{0,30})", compact_text, re.IGNORECASE)
    if match:
        candidate = compact_whitespace(match.group(1))
        candidate = re.split(r"\b(?:from|with|calling|about)\b|[,.]", candidate, maxsplit=1, flags=re.IGNORECASE)[0]
        return compact_whitespace(candidate)
    return ""


def strip_non_menu_phrases(text: str) -> str:
    value = ensure_string(text)
    lowered = value.lower()
    for pattern in ORDER_FILLER_PATTERNS:
        lowered = re.sub(pattern, " ", lowered, flags=re.IGNORECASE)
    lowered = re.sub(r"\b\d+\b", " ", lowered)
    lowered = re.sub(r"\b(?:no|without)\s+(?:peanut|peanuts|nuts|nut|spice)\b", " ", lowered)
    lowered = re.sub(r"\b(?:mild|medium|spicy|extra spicy)\b", " ", lowered)
    lowered = re.sub(r"(不要辣|不辣|微辣|中辣|特辣|不要花生|过敏)", " ", lowered)
    return compact_whitespace(lowered)


def collect_menu_candidates(raw_text: str, candidate_hint: str) -> list[dict[str, Any]]:
    queries: list[str] = []
    seen_queries: set[str] = set()
    for query in (raw_text, strip_non_menu_phrases(raw_text), candidate_hint):
        normalized_query = ensure_string(query)
        if normalized_query and normalized_query not in seen_queries:
            queries.append(normalized_query)
            seen_queries.add(normalized_query)

    merged: dict[str, dict[str, Any]] = {}
    for query in queries:
        result = search_menu_items(query)
        for index, match in enumerate(result.get("matches", [])[:5]):
            key = ensure_string(match.get("item_id")) or ensure_string(match.get("name"))
            if not key:
                continue
            bucket = merged.setdefault(
                key,
                {
                    "item_id": match.get("item_id", ""),
                    "name": match.get("name", ""),
                    "category": match.get("category", ""),
                    "section": match.get("section", ""),
                    "matched_query_variant": match.get("matched_query_variant", ""),
                    "seen_count": 0,
                    "best_rank": 99,
                },
            )
            bucket["seen_count"] += 1
            bucket["best_rank"] = min(bucket["best_rank"], index)

    candidates = sorted(
        merged.values(),
        key=lambda item: (-int(item.get("seen_count", 0)), int(item.get("best_rank", 99)), ensure_string(item.get("name"))),
    )
    return candidates[:5]


def build_confirmation_prompt(language: str, stage: str, menu_query: str = "") -> str:
    if language == "zh-CN":
        if stage == "menu_search" and menu_query:
            return f"我听到的是 {menu_query}，对吗？"
        if stage == "order_review":
            return "我再跟您确认一下姓名、电话、取餐时间和过敏备注。"
        if stage == "callback":
            return "我再确认一下您的姓名、电话和回电原因。"
        return "我可能刚才听得不太准，我跟您确认一下。"

    if stage == "menu_search" and menu_query:
        return f"I heard {menu_query}. Is that right?"
    if stage == "order_review":
        return "Let me confirm the name, phone number, pickup time, and allergy notes."
    if stage == "callback":
        return "Let me confirm your name, phone number, and callback reason."
    return "I may have heard that incorrectly. Let me confirm that with you."


def build_heuristic_response(parsed: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    language = parsed["language"]
    stage = parsed["stage"]
    raw_text = parsed["raw_utterance"]
    recent_transcript = parsed["recent_transcript"]
    order_snapshot = parsed["order_snapshot"]
    candidate_hint = parsed["candidate_hint"]
    combined_text = compact_whitespace(f"{raw_text} {recent_transcript}")

    result = default_response(raw_text)
    result["intent"] = detect_intent(stage, combined_text)
    result["normalized_text"] = raw_text
    result["quantity"] = extract_quantity(raw_text, language) if stage == "menu_search" else 0
    result["size"] = detect_size(raw_text)
    result["spice_level"] = detect_spice_level(raw_text)
    result["allergy_notes"] = extract_allergy_notes(combined_text)
    result["customer_name"] = extract_customer_name(combined_text, language)
    result["phone"] = extract_phone(combined_text)
    result["pickup_time"] = extract_pickup_time(combined_text, language)

    candidates: list[dict[str, Any]] = []
    if stage == "menu_search":
        candidates = collect_menu_candidates(raw_text, candidate_hint)
        if candidates:
            top_candidate = candidates[0]
            second_candidate = candidates[1] if len(candidates) > 1 else None
            result["menu_query"] = ensure_string(top_candidate.get("name"))
            strong_match = int(top_candidate.get("seen_count", 0)) >= 2 or len(candidates) == 1
            clearly_ahead = second_candidate is None or int(top_candidate.get("seen_count", 0)) > int(second_candidate.get("seen_count", 0))
            if strong_match and clearly_ahead:
                result["confidence"] = 0.82
                result["needs_confirmation"] = False
            else:
                result["confidence"] = 0.58
                result["needs_confirmation"] = True
            if result["needs_confirmation"]:
                result["confirmation_prompt"] = build_confirmation_prompt(language, stage, result["menu_query"])
        else:
            result["confidence"] = 0.3
            result["needs_confirmation"] = True
            result["confirmation_prompt"] = build_confirmation_prompt(language, stage)
    elif stage == "order_review":
        result["intent"] = "order"
        result["notes"] = order_snapshot or raw_text
        result["confidence"] = 0.55 if any((result["phone"], result["pickup_time"], result["customer_name"])) else 0.3
        result["needs_confirmation"] = True
        result["confirmation_prompt"] = build_confirmation_prompt(language, stage)
    else:
        result["intent"] = "callback"
        result["notes"] = raw_text[:200]
        result["confidence"] = 0.5 if result["phone"] else 0.3
        result["needs_confirmation"] = True
        result["confirmation_prompt"] = build_confirmation_prompt(language, stage)

    if result["allergy_notes"]:
        result["needs_confirmation"] = True
        result["confirmation_prompt"] = build_confirmation_prompt(language, stage, result.get("menu_query", ""))
        if result["confidence"] > 0.74:
            result["confidence"] = 0.74

    return result, candidates


def build_model_payload(parsed: dict[str, Any], heuristic: dict[str, Any], candidates: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "language": parsed["language"],
        "stage": parsed["stage"],
        "raw_utterance": parsed["raw_utterance"],
        "recent_transcript": parsed["recent_transcript"],
        "order_snapshot": parsed["order_snapshot"],
        "candidate_hint": parsed["candidate_hint"],
        "heuristic_guess": heuristic,
        "menu_candidates": candidates,
        "policy": {
            "keep_high_risk_fields_conservative": True,
            "phone_time_name_allergy_need_confirmation_when_uncertain": True,
            "confidence_below_threshold_requires_confirmation": True,
        },
    }


def parse_json_from_text(content: str) -> dict[str, Any]:
    cleaned = ensure_string(content)
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        parsed = json.loads(cleaned[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("model response does not contain a JSON object")


def call_llm(model_input: dict[str, Any]) -> tuple[dict[str, Any] | None, str, dict[str, str]]:
    runtime_config = get_runtime_config()
    provider = runtime_config["provider"]
    model = runtime_config["model"]
    base_url = runtime_config["base_url"]
    api_key = runtime_config["api_key"]

    if not api_key:
        return None, f"missing_api_key:{provider}", runtime_config

    payload = {
        "model": model,
        "temperature": 0.1,
        "max_tokens": 400,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(model_input, ensure_ascii=False)},
        ],
    }
    if provider == "openai":
        payload["response_format"] = {"type": "json_object"}
    if provider in {"doubao", "doubao_las"}:
        payload["thinking"] = {"type": "disabled"}

    http_request = request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with request.urlopen(http_request, timeout=DEFAULT_TIMEOUT_SECONDS) as response:
            body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        return None, f"http_error:{exc.code}:{detail[:200]}", runtime_config
    except Exception as exc:  # noqa: BLE001
        return None, f"request_failed:{exc}", runtime_config

    try:
        parsed = json.loads(body)
        content = parsed["choices"][0]["message"]["content"]
        model_response = parse_json_from_text(content)
        if not isinstance(model_response, dict):
            return None, "model_response_not_object", runtime_config
        return model_response, "", runtime_config
    except Exception as exc:  # noqa: BLE001
        return None, f"parse_failed:{exc}", runtime_config


def validate_menu_query(menu_query: str, candidates: list[dict[str, Any]]) -> str:
    candidate_names = [ensure_string(candidate.get("name")) for candidate in candidates if candidate.get("name")]
    normalized_candidate_names = {normalize(name): name for name in candidate_names}
    normalized_query = normalize(menu_query)
    if normalized_query in normalized_candidate_names:
        return normalized_candidate_names[normalized_query]

    if candidate_names:
        search_result = search_menu_items(menu_query)
        search_matches = search_result.get("matches", [])
        if search_matches:
            top_name = ensure_string(search_matches[0].get("name"))
            if top_name in candidate_names:
                return top_name
        return ""

    search_result = search_menu_items(menu_query)
    if search_result.get("matches"):
        return ensure_string(search_result["matches"][0].get("name"))
    return ""


def validate_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", ensure_string(phone))
    if 7 <= len(digits) <= 15:
        return digits
    return ""


def validate_pickup_time(pickup_time: str, language: str) -> str:
    validated = extract_pickup_time(pickup_time, language)
    return validated or ensure_string(pickup_time)


def merge_model_response(
    parsed: dict[str, Any],
    heuristic: dict[str, Any],
    candidates: list[dict[str, Any]],
    model_response: dict[str, Any] | None,
) -> dict[str, Any]:
    result = dict(heuristic)
    if not model_response:
        return finalize_response(parsed, result, candidates)

    normalized_text = ensure_string(model_response.get("normalized_text"))
    if normalized_text:
        result["normalized_text"] = normalized_text

    intent = ensure_string(model_response.get("intent"))
    if intent in ALLOWED_INTENTS:
        result["intent"] = intent

    if parsed["stage"] == "menu_search":
        validated_menu_query = validate_menu_query(ensure_string(model_response.get("menu_query")), candidates)
        if validated_menu_query:
            result["menu_query"] = validated_menu_query

    customer_name = ensure_string(model_response.get("customer_name"))
    if customer_name:
        result["customer_name"] = customer_name[:64]

    validated_phone = validate_phone(ensure_string(model_response.get("phone")))
    if validated_phone:
        result["phone"] = validated_phone

    validated_time = validate_pickup_time(ensure_string(model_response.get("pickup_time")), parsed["language"])
    if validated_time:
        result["pickup_time"] = validated_time

    allergy_notes = ensure_string(model_response.get("allergy_notes"))
    if allergy_notes:
        result["allergy_notes"] = allergy_notes[:240]

    quantity = model_response.get("quantity")
    if isinstance(quantity, int) and 0 <= quantity <= 20:
        result["quantity"] = quantity

    size = ensure_string(model_response.get("size"))
    if size:
        result["size"] = size[:32]

    spice_level = ensure_string(model_response.get("spice_level"))
    if spice_level:
        result["spice_level"] = spice_level[:32]

    notes = ensure_string(model_response.get("notes"))
    if notes:
        result["notes"] = notes[:300]

    model_confidence = clamp_confidence(model_response.get("confidence"))
    result["confidence"] = max(clamp_confidence(result.get("confidence")), model_confidence)

    needs_confirmation = model_response.get("needs_confirmation")
    if isinstance(needs_confirmation, bool):
        result["needs_confirmation"] = result["needs_confirmation"] or needs_confirmation

    confirmation_prompt = ensure_string(model_response.get("confirmation_prompt"))
    if confirmation_prompt:
        result["confirmation_prompt"] = confirmation_prompt[:240]

    return finalize_response(parsed, result, candidates)


def finalize_response(parsed: dict[str, Any], result: dict[str, Any], candidates: list[dict[str, Any]]) -> dict[str, Any]:
    result["normalized_text"] = ensure_string(result.get("normalized_text")) or parsed["raw_utterance"]
    result["intent"] = ensure_string(result.get("intent"))
    if result["intent"] not in ALLOWED_INTENTS:
        result["intent"] = detect_intent(parsed["stage"], parsed["raw_utterance"])

    result["menu_query"] = ensure_string(result.get("menu_query"))
    result["customer_name"] = ensure_string(result.get("customer_name"))
    result["phone"] = validate_phone(ensure_string(result.get("phone")))
    result["pickup_time"] = validate_pickup_time(ensure_string(result.get("pickup_time")), parsed["language"])
    result["allergy_notes"] = ensure_string(result.get("allergy_notes"))
    result["quantity"] = int(result.get("quantity") or 0)
    if not 0 <= result["quantity"] <= 20:
        result["quantity"] = 0
    result["size"] = ensure_string(result.get("size"))
    result["spice_level"] = ensure_string(result.get("spice_level"))
    result["notes"] = ensure_string(result.get("notes"))
    result["confidence"] = clamp_confidence(result.get("confidence"))
    result["needs_confirmation"] = bool(result.get("needs_confirmation"))
    result["confirmation_prompt"] = ensure_string(result.get("confirmation_prompt"))

    if parsed["stage"] == "menu_search":
        if candidates and not result["menu_query"]:
            result["menu_query"] = ensure_string(candidates[0].get("name"))
        ambiguous = len(candidates) > 1 and int(candidates[0].get("seen_count", 0)) == int(candidates[1].get("seen_count", 0))
        if not result["menu_query"]:
            result["confidence"] = min(result["confidence"], 0.35)
            result["needs_confirmation"] = True
        elif ambiguous:
            result["confidence"] = min(result["confidence"], 0.7)
            result["needs_confirmation"] = True

    if parsed["stage"] in {"order_review", "callback"}:
        if any((result["phone"], result["pickup_time"], result["customer_name"], result["allergy_notes"])):
            result["needs_confirmation"] = True

    if result["allergy_notes"]:
        result["needs_confirmation"] = True
        result["confidence"] = min(result["confidence"], 0.74)

    if result["confidence"] < 0.75:
        result["needs_confirmation"] = True

    if result["needs_confirmation"] and not result["confirmation_prompt"]:
        result["confirmation_prompt"] = build_confirmation_prompt(parsed["language"], parsed["stage"], result["menu_query"])

    if parsed["stage"] == "callback" and not result["notes"]:
        result["notes"] = parsed["raw_utterance"][:200]

    return result


def mask_phone(value: str) -> str:
    digits = validate_phone(value)
    if len(digits) < 4:
        return digits
    return "*" * max(0, len(digits) - 4) + digits[-4:]


def write_log(record: dict[str, Any]) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / f"{datetime.utcnow().strftime('%Y%m%d')}.jsonl"
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def process_normalization(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    parsed = parse_payload(payload)
    if not parsed["raw_utterance"]:
        return 400, {"success": False, "message": "Missing raw_utterance or equivalent transcript content."}

    heuristic, candidates = build_heuristic_response(parsed)
    model_input = build_model_payload(parsed, heuristic, candidates)
    model_response, model_error, runtime_config = call_llm(model_input)
    result = merge_model_response(parsed, heuristic, candidates, model_response)

    write_log(
        {
            "timestamp": iso_now(),
            "request_id": str(uuid.uuid4()),
            "language": parsed["language"],
            "stage": parsed["stage"],
            "raw_utterance": parsed["raw_utterance"],
            "recent_transcript": parsed["recent_transcript"],
            "candidate_hint": parsed["candidate_hint"],
            "candidate_names": [candidate.get("name", "") for candidate in candidates],
            "model_provider": runtime_config["provider"],
            "model_name": runtime_config["model"],
            "model_base_url": runtime_config["base_url"],
            "model_api_key_source": runtime_config["api_key_source"],
            "model_enabled": bool(runtime_config["api_key"]),
            "model_error": model_error,
            "result": {
                **result,
                "phone": mask_phone(result.get("phone", "")),
            },
        }
    )

    if model_error:
        log_debug(f"normalize fallback path: {model_error}")

    return 200, result


class NormalizationHandler(BaseHTTPRequestHandler):
    server_version = "MEEMAHNormalization/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/health":
            self._send_json(404, {"success": False, "message": "Not found"})
            return
        runtime_config = get_runtime_config()
        call_logging_config = get_call_logging_runtime_config()
        self._send_json(
            200,
            {
                "success": True,
                "status": "ok",
                "timestamp": iso_now(),
                "provider": runtime_config["provider"],
                "model": runtime_config["model"],
                "base_url": runtime_config["base_url"],
                "llm_enabled": bool(runtime_config["api_key"]),
                "api_key_source": runtime_config["api_key_source"] or "missing",
                "provider_mode": "ark_trial_friendly" if runtime_config["provider"] == "doubao" else runtime_config["provider"],
                "setup_hint": "For Doubao trial, prefer ARK_API_KEY and optionally ARK_ENDPOINT_ID.",
                "call_logging": {
                    "route": "/retell-call-webhook",
                    "retell_base_url": call_logging_config["retell_base_url"],
                    "verify_signature": call_logging_config["verify_signature"],
                    "fetch_full_call": call_logging_config["fetch_full_call"],
                    "retell_api_key_source": call_logging_config["retell_api_key_source"] or "missing",
                },
                "prompt_path": str(PROMPT_PATH),
            },
        )

    def do_POST(self) -> None:  # noqa: N802
        content_length = int(self.headers.get("Content-Length", "0") or "0")
        raw_body = self.rfile.read(content_length)

        if self.path == "/retell-call-webhook":
            status_code, response_payload = process_retell_call_webhook(raw_body, self.headers)
            self._send_json(status_code, response_payload)
            return

        if self.path == "/normalize-user-utterance":
            try:
                payload = json.loads(raw_body.decode("utf-8") or "{}")
                if not isinstance(payload, dict):
                    raise ValueError("JSON body must be an object")
            except Exception as exc:  # noqa: BLE001
                self._send_json(400, {"success": False, "message": f"Invalid JSON body: {exc}"})
                return

            status_code, response_payload = process_normalization(payload)
            self._send_json(status_code, response_payload)
            return

        self._send_json(404, {"success": False, "message": "Not found"})


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((host, port), NormalizationHandler)
    print(f"Normalization server listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
