from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
MENU_JSON_PATH = ROOT / "data" / "meemah_menu.mock.json"
RAW_MENU_PATH = ROOT.parent / "菜单.txt"
RUNTIME_DIR = ROOT / "runtime"

__all__ = [
    "ROOT",
    "MENU_JSON_PATH",
    "RAW_MENU_PATH",
    "RUNTIME_DIR",
    "load_menu",
    "normalize",
    "normalize_alias_key",
    "expand_query_variants",
    "build_price_preview",
    "item_search_text",
    "item_name_match_boost",
    "best_match_score",
    "parse_raw_menu_entries",
    "search_menu_items",
    "get_structured_items",
    "get_raw_items",
]

KNOWN_SECTIONS = {
    "LUNCHEON SPECIALS",
    "NOODLE",
    "NOODLE SOUP",
    "RICE",
    "CHOW MEIN",
    "SPECIAL DIET MENU",
    "FISH",
    "VEGETABLE/TOFU",
    "SIZZLING PLATTER",
    "BEEF",
    "PORK",
    "SEAFOOD",
    "APPETIZERS",
    "SOUP",
    "POULTRY",
}

SECTION_TO_CATEGORY = {
    "LUNCHEON SPECIALS": "lunch_special",
    "NOODLE": "noodles",
    "NOODLE SOUP": "noodle_soup",
    "RICE": "rice",
    "CHOW MEIN": "chow_mein",
    "SPECIAL DIET MENU": "special_diet",
    "FISH": "fish",
    "VEGETABLE/TOFU": "vegetable_tofu",
    "SIZZLING PLATTER": "sizzling_platter",
    "BEEF": "beef",
    "PORK": "pork",
    "SEAFOOD": "seafood",
    "APPETIZERS": "appetizers",
    "SOUP": "soup",
    "POULTRY": "poultry",
}

GROUP_PROTEINS = {
    "chicken_pork_vegetables": {"chicken", "pork", "roast pork", "vegetables", "vegetable"},
    "beef_shrimp": {"beef", "shrimp"},
    "chicken_roast_pork": {"chicken", "roast pork", "pork"},
}

QUERY_ALIAS_MAP = {
    "peptide": "pad thai",
    "pet thai": "pad thai",
    "pat thai": "pad thai",
    "pad tie": "pad thai",
    "padtai": "pad thai",
    "padtaih": "pad thai",
    "tom young": "tom yum",
    "tom yam": "tom yum",
    "tum yum": "tom yum",
    "may fun": "mei fun",
    "main fun": "mei fun",
    "mee fun": "mei fun",
    "cow fun": "chow fun",
    "chao fun": "chow fun",
    "low mein": "lo mein",
    "loh mein": "lo mein",
    "chow main": "chow mein",
    "moo shoe": "moo shu",
    "moo shoo": "moo shu",
    "mushu": "moo shu",
    "kway teo": "kway teow",
    "kuay teow": "kway teow",
    "bellican": "belacan",
    "belacan shrimp paste": "belacan",
    "sate": "satay",
}

RAW_QUERY_ALIAS_MAP = {
    "左宗鸡": "general tso's chicken",
    "左宗棠鸡": "general tso's chicken",
    "左公鸡": "general tso's chicken",
    "白肉左宗鸡": "general tso's chicken white meat",
    "左宗鸡午餐": "general tso's chicken lunch special",
    "芝麻鸡": "sesame chicken",
    "白肉芝麻鸡": "sesame chicken white meat",
    "什锦蔬菜": "sauteed mixed vegetables",
    "清炒杂菜": "sauteed mixed vegetables",
    "午餐什锦蔬菜": "sauteed mixed vegetables lunch special",
    "午餐": "lunch special",
    "午餐特价": "lunch special",
    "午餐套餐": "lunch special",
    "午餐米粉": "mei fun lunch special",
    "午餐河粉": "chow fun lunch special",
    "午餐捞面": "lo mein lunch special",
    "捞面": "lo mein",
    "撈麵": "lo mein",
    "换面": "lo mein",
    "牛肉捞面": "lo mein",
    "鸡肉捞面": "lo mein",
    "猪肉捞面": "lo mein",
    "虾捞面": "lo mein",
    "菜捞面": "lo mein",
    "牛肉炒面": "chow mein",
    "虾炒面": "chow mein",
    "炒河粉": "chow fun",
    "河粉": "chow fun",
    "牛肉河粉": "chow fun",
    "鸡肉河粉": "chow fun",
    "虾河粉": "chow fun",
    "米粉": "mei fun",
    "牛肉米粉": "mei fun",
    "鸡肉米粉": "mei fun",
    "虾米粉": "mei fun",
    "星洲炒米粉": "singapore chow mei fun",
    "星洲炒米": "singapore chow mei fun",
    "星洲米粉": "singapore chow mei fun",
    "泰式炒河粉": "pad thai",
    "泰式炒粉": "pad thai",
    "泰国炒粉": "pad thai",
    "帕泰": "pad thai",
    "冬阴功海鲜米粉汤": "tom yum seafood mei fun soup",
    "冬阴功海鲜汤": "tom yum seafood mei fun soup",
    "冬阴功": "tom yum",
    "东炎功": "tom yum",
    "酸辣汤": "hot and sour soup",
    "蒸饺汤面": "steamed dumpling noodle soup",
    "饺子汤面": "steamed dumpling noodle soup",
    "炒粿条": "fried kway teow",
    "粿条": "kway teow",
    "马来炒粿条": "fried kway teow",
    "招牌炒饭": "house special fried rice",
    "本楼炒饭": "house special fried rice",
    "炒饭": "fried rice",
    "鸡肉炒饭": "fried rice",
    "牛肉炒饭": "fried rice",
    "虾炒饭": "fried rice",
    "猪肉炒饭": "fried rice",
    "鸡肉炒面": "chicken chow mein",
    "牛肉西兰花": "beef with broccoli",
    "西兰花牛肉": "beef with broccoli",
    "泰式鱼片": "fish fillets thai style",
    "鱼片泰式": "fish fillets thai style",
    "虾酱茄子": "chinese eggplant belacan",
    "马来虾酱茄子": "chinese eggplant belacan",
    "马来茄子": "chinese eggplant belacan",
    "罗汉斋": "malaysian buddhist delight",
    "马来素斋": "malaysian buddhist delight",
    "家常豆腐": "tofu home style",
    "铁板豆腐": "tofu with vegetables",
    "豆腐时菜": "tofu with vegetables",
    "木须肉": "moo shu pork",
    "木须猪肉": "moo shu pork",
    "姜葱大虾": "golden ginger prawns",
    "姜葱虾": "golden ginger prawns",
    "黄金姜虾": "golden ginger prawns",
    "蒜蓉虾": "shrimp with garlic sauce",
    "蛋卷": "egg roll",
    "春卷": "egg roll",
    "沙爹": "satay",
    "沙嗲": "satay",
    "马来沙爹": "malaysian satay",
    "沙爹鸡": "malaysian satay",
    "沙爹牛": "malaysian satay",
    "椰香虾": "coconut prawns",
    "椰子虾": "coconut prawns",
    "咖喱鸡": "curry chicken",
    "白咖喱鸡": "curry chicken",
    "白肉鸡西兰花花菜": "steamed white meat chicken with broccoli and cauliflower",
    "清蒸白肉鸡西兰花花菜": "steamed white meat chicken with broccoli and cauliflower",
}

RAW_SUBSTRING_ALIAS_MAP = {
    "左宗": "general tso",
    "左宗棠": "general tso",
    "左公": "general tso",
    "芝麻鸡": "sesame chicken",
    "午餐": "lunch special",
    "套餐": "lunch special",
    "捞面": "lo mein",
    "撈麵": "lo mein",
    "换面": "lo mein",
    "炒面": "chow mein",
    "米粉": "mei fun",
    "河粉": "chow fun",
    "炒饭": "fried rice",
    "粿条": "kway teow",
    "冬阴功": "tom yum",
    "东炎": "tom yum",
    "沙爹": "satay",
    "沙嗲": "satay",
    "木须": "moo shu",
    "蛋卷": "egg roll",
    "春卷": "egg roll",
    "豆腐": "tofu",
    "茄子": "eggplant",
    "牛肉": "beef",
    "鸡肉": "chicken",
    "白肉": "white meat",
    "猪肉": "pork",
    "虾": "shrimp",
    "海鲜": "seafood",
    "蔬菜": "vegetables",
    "素": "vegetable",
    "咖喱": "curry",
    "姜葱": "ginger",
    "蒜蓉": "garlic sauce",
    "招牌": "house special",
    "西兰花": "broccoli",
}

TOKEN_ALIAS_MAP = {
    "peptide": "pad thai",
    "padtie": "pad thai",
    "padtai": "pad thai",
    "tomyum": "tom yum",
    "main": "mei",
    "mee": "mei",
    "low": "lo",
    "loh": "lo",
    "cow": "chow",
    "shoe": "shu",
    "shoo": "shu",
    "mushu": "moo shu",
    "teo": "teow",
    "kuay": "kway",
    "sate": "satay",
}


def load_menu() -> dict[str, Any]:
    with MENU_JSON_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def normalize(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_alias_key(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\u4e00-\u9fff\s]+", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def expand_query_variants(query: str) -> list[str]:
    raw_query = normalize_alias_key(query)
    normalized_query = normalize(query)
    variants: list[str] = []

    def add_variant(value: str) -> None:
        cleaned = normalize(value)
        if cleaned and cleaned not in variants:
            variants.append(cleaned)

    add_variant(normalized_query)

    direct_raw_alias = RAW_QUERY_ALIAS_MAP.get(raw_query)
    if direct_raw_alias:
        add_variant(direct_raw_alias)

    raw_replaced_query = raw_query
    for wrong, corrected in RAW_SUBSTRING_ALIAS_MAP.items():
        if wrong in raw_replaced_query:
            raw_replaced_query = raw_replaced_query.replace(wrong, f" {corrected} ")
    if raw_replaced_query != raw_query:
        add_variant(raw_replaced_query)

    direct_alias = QUERY_ALIAS_MAP.get(normalized_query)
    if direct_alias:
        add_variant(direct_alias)

    compact_query = normalized_query.replace(" ", "")
    compact_alias = TOKEN_ALIAS_MAP.get(compact_query)
    if compact_alias:
        add_variant(compact_alias)

    tokens = normalized_query.split()
    if tokens:
        replaced_tokens = [TOKEN_ALIAS_MAP.get(token, token) for token in tokens]
        add_variant(" ".join(replaced_tokens))

    for wrong, corrected in QUERY_ALIAS_MAP.items():
        if wrong in normalized_query:
            add_variant(normalized_query.replace(wrong, corrected))

    return variants


def build_price_preview(item: dict[str, Any]) -> str:
    prices = [variant.get("price", 0) for variant in item.get("variants", []) if "price" in variant]
    if not prices:
        return "Unknown"
    low = min(prices)
    high = max(prices)
    return f"${low:.2f}" if low == high else f"${low:.2f}-${high:.2f}"


def item_search_text(item: dict[str, Any]) -> str:
    parts = [
        item.get("name", ""),
        item.get("section", ""),
        item.get("category", ""),
        " ".join(item.get("protein_choices", [])),
        " ".join(item.get("notes", [])),
        " ".join(item.get("allergen_hints", [])),
        " ".join(item.get("dietary_hints", [])),
    ]
    return normalize(" ".join(parts))


def item_name_match_boost(query_variants: list[str], item_name: str) -> tuple[float, str]:
    normalized_name = normalize(item_name)
    best_boost = 0.0
    best_query = ""

    for variant in query_variants:
        if not variant:
            continue
        if variant == normalized_name:
            return 40.0, variant
        if variant in normalized_name:
            if best_boost < 20.0:
                best_boost = 20.0
                best_query = variant
            continue

        ratio = SequenceMatcher(None, variant, normalized_name).ratio()
        if ratio >= 0.88 and best_boost < 12.0:
            best_boost = 12.0
            best_query = variant

    return best_boost, best_query


def match_score(query: str, haystack: str) -> float:
    if not query or not haystack:
        return 0.0
    if query in haystack:
        return 100.0

    query_tokens = set(query.split())
    haystack_tokens = set(haystack.split())
    overlap = len(query_tokens & haystack_tokens) / max(1, len(query_tokens))
    ratio = SequenceMatcher(None, query, haystack).ratio()
    return overlap * 60 + ratio * 40


def best_match_score(query_variants: list[str], haystack: str) -> tuple[float, str]:
    best_score = 0.0
    best_query = ""
    for variant in query_variants:
        score = match_score(variant, haystack)
        if score > best_score:
            best_score = score
            best_query = variant
    return best_score, best_query


def parse_raw_menu_entries() -> list[dict[str, Any]]:
    if not RAW_MENU_PATH.exists():
        return []

    entries: list[dict[str, Any]] = []
    current_section = ""
    last_entry: dict[str, Any] | None = None

    with RAW_MENU_PATH.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue

            if line in KNOWN_SECTIONS:
                current_section = line
                last_entry = None
                continue

            if not current_section:
                continue

            if line.startswith("Choice of") or line.startswith("Served ") or line.startswith("Sauteed ") or line.startswith("Stir fried ") or line.startswith("Fresh ") or line.startswith("Crispy ") or line.startswith("Marinated ") or line.startswith("Seafood and ") or line.startswith("Boneless ") or line.startswith("Small chunks ") or line.startswith("Jumbo ") or line.startswith("Upon Request"):
                if last_entry is not None:
                    last_entry.setdefault("notes", []).append(line)
                continue

            if not re.search(r"[A-Za-z]", line):
                continue

            price_matches = re.findall(r"\d+\.\d+", line)
            seasonal = "Seasonal" in line
            if not price_matches and not seasonal:
                continue

            spicy_marked = "🌶" in line or "馃" in line
            cleaned_name = line.replace("🌶", " ").replace("馃尪", " ")
            cleaned_name = re.sub(r"\.{2,}", " ", cleaned_name)
            cleaned_name = re.sub(r"\bWhite Meat\s+\d+\.\d+\b", " ", cleaned_name)
            cleaned_name = re.sub(r"\bSm\.\s*\d+\.\d+\b", " ", cleaned_name)
            cleaned_name = re.sub(r"\bLg\.\s*\d+\.\d+\b", " ", cleaned_name)
            cleaned_name = re.sub(r"\bSeasonal\b", " ", cleaned_name)
            cleaned_name = re.sub(r"\b\d+\.\d+\b", " ", cleaned_name)
            cleaned_name = re.sub(r"^\d+\.\s*", "", cleaned_name)
            cleaned_name = re.sub(r"\s+", " ", cleaned_name).strip(" .-")

            entry = {
                "id": f"RAW-{len(entries) + 1:03d}",
                "section": current_section.title(),
                "category": SECTION_TO_CATEGORY.get(current_section, "unknown"),
                "name": cleaned_name,
                "spicy_marked": spicy_marked,
                "price_preview": "Seasonal" if seasonal else ", ".join(price_matches),
                "notes": [],
                "raw_line": line,
            }
            entries.append(entry)
            last_entry = entry

    return entries


MENU_DATA = load_menu()
STRUCTURED_ITEMS = {item["id"]: item for item in MENU_DATA.get("items", [])}
RAW_ITEMS = {item["id"]: item for item in parse_raw_menu_entries()}


def get_structured_items() -> dict[str, Any]:
    return STRUCTURED_ITEMS


def get_raw_items() -> dict[str, Any]:
    return RAW_ITEMS


def search_menu_items(query: str, category: str | None = None) -> dict[str, Any]:
    query_variants = expand_query_variants(query)
    normalized_query = query_variants[0] if query_variants else normalize(query)
    results: list[tuple[float, dict[str, Any]]] = []

    for item in STRUCTURED_ITEMS.values():
        if category and item.get("category") != category:
            continue
        score, matched_variant = best_match_score(query_variants, item_search_text(item))
        boost, boosted_variant = item_name_match_boost(query_variants, item.get("name", ""))
        score += boost
        if boosted_variant:
            matched_variant = boosted_variant
        if score >= 20:
            results.append(
                (
                    score,
                    {
                        "item_id": item["id"],
                        "name": item["name"],
                        "section": item["section"],
                        "category": item["category"],
                        "spicy_marked": item.get("spicy_marked", False),
                        "price_preview": build_price_preview(item),
                        "protein_choices": item.get("protein_choices", []),
                        "size_options": item.get("size_options", []),
                        "notes": item.get("notes", []),
                        "source": "structured",
                        "matched_query_variant": matched_variant or normalized_query,
                    },
                )
            )

    if len(results) < 8:
        for item in RAW_ITEMS.values():
            if category and item.get("category") != category:
                continue
            haystack = normalize(f"{item['name']} {item['section']} {' '.join(item.get('notes', []))}")
            score, matched_variant = best_match_score(query_variants, haystack)
            boost, boosted_variant = item_name_match_boost(query_variants, item.get("name", ""))
            score += boost
            if boosted_variant:
                matched_variant = boosted_variant
            if score >= 28:
                results.append(
                    (
                        score,
                        {
                            "item_id": item["id"],
                            "name": item["name"],
                            "section": item["section"],
                            "category": item["category"],
                            "spicy_marked": item.get("spicy_marked", False),
                            "price_preview": item.get("price_preview", "Unknown"),
                            "protein_choices": [],
                            "size_options": [],
                            "notes": item.get("notes", []),
                            "source": "raw_menu",
                            "matched_query_variant": matched_variant or normalized_query,
                        },
                    )
                )

    results.sort(key=lambda entry: entry[0], reverse=True)
    top_matches = [entry for _, entry in results[:8]]
    summary = "No close matches found." if not top_matches else "; ".join(
        f"{match['name']} ({match['price_preview']})" for match in top_matches[:4]
    )
    return {
        "success": True,
        "query": query,
        "normalized_query": normalized_query,
        "query_variants": query_variants,
        "correction_applied": len(query_variants) > 1,
        "total_matches": len(top_matches),
        "summary": summary,
        "matches": top_matches,
    }
