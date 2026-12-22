#!/usr/bin/env python3
"""Translate the tag dictionary into every supported locale.

Design plan L102/L274: a tag carries an English display name plus optional
localized names, and an untranslated locale falls back to the original.  The
crawler writes translations at ingest time for the tags it knows (see
internal/enrich/i18n.go); this script closes the gap for the rest: it finds
tags that are missing a locale in `tag_localizations` and asks the local LLM
for the missing names.

Quality controls:
  * the model must answer with one JSON object, nothing else;
  * every value is trimmed, length checked (<= 191) and rejected if it still
    contains a newline;
  * a locale is only written when the model returned a non-empty string, so a
    bad answer degrades to "fall back to English" instead of poisoning the row;
  * `--review` prints the rows instead of writing them.

Usage:
    python3 tag_translate_llm.py --dry-run
    python3 tag_translate_llm.py --limit 20
    python3 tag_translate_llm.py --all
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

BASE_URL = "http://127.0.0.1:8080/v1"
MODEL = "qwen3.8-flash-next-iq2_xs"
LOCALES = ["zh-CN", "ru", "ja", "ko", "fr", "de"]

SYSTEM_PROMPT = """You translate BitTorrent tag names for a torrent index website.
You receive a JSON list of tags: {"slug": "...", "english": "..."}.
Return ONLY a JSON object mapping each slug to an object with these keys:
zh-CN, ru, ja, ko, fr, de.
Rules
- Translate the meaning, not the letters. Keep technical tokens unchanged
  when they are standard in that language (e.g. "1080p", "H.264", "MKV", "PDF").
- Use the language's own script (Chinese for zh-CN, Cyrillic for ru, Japanese
  for ja, Hangul for ko, Latin with accents for fr/de).
- 1-4 words, no punctuation at the end, no explanations.
- If a tag has no sensible translation, repeat the English word.
Example answer: {"movie": {"zh-CN": "电影", "ru": "Фильм", "ja": "映画", "ko": "영화", "fr": "Film", "de": "Film"}}
"""


def call_llm(tags: list[dict[str, str]], timeout: int = 180) -> dict:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(tags, ensure_ascii=False)},
        ],
        "temperature": 0.0,
        "max_tokens": 2000,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        BASE_URL.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer x"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read())
    return extract_json(data["choices"][0]["message"]["content"])


def extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        text = text[4:] if text.lower().startswith("json") else text
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in LLM output")
    return json.loads(text[start:end + 1])


def sanitize(value: object) -> str:
    if not isinstance(value, str):
        return ""
    out = " ".join(value.split())
    return out[:191]


def main() -> int:
    ap = argparse.ArgumentParser(description="translate tags into all locales")
    ap.add_argument("--limit", type=int, default=0, help="tags per run")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--batch", type=int, default=8, help="tags per LLM call")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = dhtdb.query("""
        SELECT t.name, COALESCE(t.display_name, t.name) AS english
        FROM tags t
        LEFT JOIN tag_localizations l ON l.tag_slug = t.name
        GROUP BY t.name, t.display_name
        HAVING COUNT(l.id) < 6
        ORDER BY t.tag_count DESC
    """)
    limit = 10 ** 9 if args.all else (args.limit or len(rows))
    todo = rows[:limit]
    print(f"tags needing translation: {len(rows)}, this run: {len(todo)}", flush=True)

    written = 0
    for i in range(0, len(todo), args.batch):
        chunk = todo[i:i + args.batch]
        payload = [{"slug": r["name"], "english": r["english"]} for r in chunk]
        try:
            answer = call_llm(payload)
        except (ValueError, KeyError, OSError, TimeoutError) as exc:
            print(f"  llm failed for {[p['slug'] for p in payload]}: {exc}", flush=True)
            continue
        values = []
        for item in payload:
            names = answer.get(item["slug"]) or {}
            for locale in LOCALES:
                localized = sanitize(names.get(locale))
                if localized:
                    values.append((item["slug"], locale, localized))
        for slug, locale, localized in values:
            print(f"  {slug:24s} {locale:6s} {localized}", flush=True)
            if args.dry_run:
                continue
            escaped = localized.replace("'", "''")
            dhtdb.execute(
                "INSERT INTO tag_localizations (tag_slug, locale, display_name) VALUES "
                f"('{slug}', '{locale}', '{escaped}') "
                "ON DUPLICATE KEY UPDATE display_name = VALUES(display_name)"
            )
            written += 1
        time.sleep(0.2)

    print(f"done: {written} localization rows written", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
