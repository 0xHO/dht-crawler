#!/usr/bin/env python3
"""Match torrent titles to IMDb ids by direct title lookup.

Why this exists: `external_id_enricher.py` asks the local LLM for a candidate
id and then verifies it.  Measured yield is very low (the small local model
invents ids: 17 examined seeds produced 1 verified match), because the model,
not the data, proposes the id.

This script removes the LLM from the loop.  It derives the title and the year
from the torrent name with deterministic rules, asks the public IMDb
suggestion endpoint for that title, and accepts a hit only when the returned
title matches the cleaned title and the year agrees.  Every stored field comes
from the fetched response, never from the model.

Writes the same two tables as the enricher:
  work_metadata(source='imdb', external_id, title_en, release_year, work_type,
                imdb_id, poster_url, source_url, enrich_run_id)
  torrent_external_refs(info_hash, source='imdb', external_id, external_url,
                        match_grade, match_method, enrich_run_id)

Usage
-----
    python3 imdb_title_lookup.py --dry-run --limit 20
    python3 imdb_title_lookup.py --limit 500 --run-id 20261221c
    python3 imdb_title_lookup.py --all --state-file tmp/state/imdb_lookup.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

SUGGEST_URL = "https://v2.sg.media-imdb.com/suggestion/x/{query}.json"
USER_AGENT = "Mozilla/5.0 (compatible; dht-crawler-imdb-lookup/1.0)"

# Tokens that are release metadata, not part of the work title.
NOISE = re.compile(
    r"\b(?:"
    r"1080p|720p|2160p|480p|4k|uhd|hdr|hdr10|dv|dolby\.?vision|sdr|"
    r"x264|x265|h\.?264|h\.?265|hevc|avc|av1|10bit|8bit|"
    r"bluray|blu-ray|bdrip|brrip|bdremux|remux|web-?dl|web-?rip|webrip|hdtv|dvdrip|dvdscr|dvd|hdrip|"
    r"aac|ac3|eac3|dts(?:-hd)?|truehd|ddp?5?\.?1|flac|mp3|opus|"
    r"xvid|divx|proper|repack|extended|uncut|unrated|internal|limited|"
    r"multi|dual\.?audio|subbed|dubbed|hardsub|softsub|"
    r"complete|season|s\d{1,2}|e\d{1,2}|s\d{1,2}e\d{1,2}|ep\d{1,3}|"
    r"eng|chs|cht|jpn|kor|rus|chi|zh|ja|en"
    r")\b",
    re.I,
)
BRACKETS = re.compile(r"[\[\(\{][^\]\)\}]*[\]\)\}]")
YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
SITE = re.compile(r"[-–—_ ]*(?:www\.[^\s]+|[a-z0-9-]+\.(?:com|net|org|cc|to|me|tv|info|xyz))\s*$", re.I)
GROUP = re.compile(r"[-–—_ ]{1,3}[A-Za-z][A-Za-z0-9]{1,14}$")
SEPARATORS = re.compile(r"[._]+")
SPACES = re.compile(r"\s+")


def clean_title(name: str) -> tuple[str, int | None]:
    """Return (title, year) derived from a torrent name."""
    text = unicodedata.normalize("NFKC", name or "")
    # A year inside brackets is usually the release year.
    year_match = YEAR.search(text)
    year = int(year_match.group(1)) if year_match else None
    text = BRACKETS.sub(" ", text)
    text = SITE.sub("", text)
    text = SEPARATORS.sub(" ", text)
    text = NOISE.sub(" ", text)
    text = GROUP.sub("", text)
    text = YEAR.sub(" ", text)
    text = re.sub(r"[^\w\s\-']", " ", text)
    text = SPACES.sub(" ", text).strip(" -")
    return text, year


def normalize_title(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "").lower()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return SPACES.sub(" ", value).strip()


def fetch_suggestions(query: str, timeout: int = 20) -> list[dict]:
    url = SUGGEST_URL.format(query=urllib.parse.quote(query))
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return []
    items = payload.get("d") or []
    out = []
    for item in items:
        if not str(item.get("id", "")).startswith("tt"):
            continue
        out.append({
            "id": item["id"],
            "title": item.get("l") or "",
            "year": item.get("y"),
            "type": item.get("q") or item.get("qid") or "",
            "type_id": (item.get("qid") or "").lower(),
            "image": item.get("i", {}).get("imageUrl") if isinstance(item.get("i"), dict) else None,
        })
    return out


EPISODIC = re.compile(r"\b(?:s\d{1,2}(?:e\d{1,3})?|season[ ._-]?\d{1,2}|\d{1,2}x\d{1,3})\b", re.I)
SERIES_TYPES = {"tvseries", "tvminiseries", "tvepisode", "tvspecial", "tvshort"}


def looks_episodic(name: str) -> bool:
    """True when the torrent name carries a season/episode marker."""
    return bool(EPISODIC.search(name or ""))


def pick(candidates: list[dict], title: str, year: int | None,
         episodic: bool = False) -> tuple[dict, str] | None:
    """Choose the best candidate; return (candidate, grade) or None."""
    want = normalize_title(title)
    if not want:
        return None
    best = None
    for cand in candidates:
        have = normalize_title(cand["title"])
        if not have:
            continue
        # A season/episode seed must not resolve to a feature film: that is how
        # "Day.of.the.Dead.S01" got attached to the 1985 movie.
        if episodic and (cand.get("type_id") or "") not in SERIES_TYPES:
            continue
        if have == want:
            match = 1.0
        elif have.startswith(want) or want.startswith(have):
            match = 0.8
        else:
            continue
        cand_year = cand.get("year")
        if year and cand_year:
            delta = abs(int(cand_year) - year)
            if delta == 0:
                grade = "A"
            elif delta == 1:
                grade = "B"
            else:
                continue
        else:
            grade = "B"
        score = match - (0.1 if grade == "B" else 0)
        if best is None or score > best[0]:
            best = (score, cand, grade)
    if best is None:
        return None
    return best[1], best[2]


SCAN_SQL = """
SELECT HEX(t.info_hash) AS info_hash, t.name AS name
FROM torrents t
JOIN torrent_classifications c ON c.info_hash = t.info_hash
LEFT JOIN torrent_external_refs r ON r.info_hash = t.info_hash AND r.source = 'imdb'
WHERE c.content_class = 0
  AND c.non_adult_type IN (1, 2, 3, 4, 6, 7)
  AND r.info_hash IS NULL
  AND t.info_hash > UNHEX('{after}')
ORDER BY t.info_hash
LIMIT {limit};
"""


def flush_state(path: str, lines: list[str]) -> None:
    """Append the ledger lines of already committed rows."""
    if not path or not lines:
        return
    with open(path, "a", encoding="utf-8") as fh:
        fh.writelines(lines)


def write_rows(refs: list[tuple], works: list[tuple], run_id: str) -> None:
    if not refs:
        return
    dhtdb.execute("DROP TABLE IF EXISTS stage_refs;"
                  "CREATE TABLE stage_refs (info_hash char(40) not null, external_id varchar(255) not null,"
                  " external_url varchar(1024) not null, match_grade enum('A','B') not null,"
                  " match_method varchar(32) not null, primary key (info_hash, external_id)) "
                  "engine=InnoDB default charset=utf8mb4;")
    dhtdb.load_tsv("stage_refs",
                   ["info_hash", "external_id", "external_url", "match_grade", "match_method"], refs)
    dhtdb.execute(f"""
        INSERT INTO torrent_external_refs (info_hash, source, external_id, external_url,
                                           match_grade, match_method, enrich_run_id)
        SELECT UNHEX(s.info_hash), 'imdb', s.external_id, s.external_url, s.match_grade,
               s.match_method, '{run_id}'
        FROM stage_refs s
        ON DUPLICATE KEY UPDATE external_url = VALUES(external_url),
                                match_grade = VALUES(match_grade),
                                enrich_run_id = VALUES(enrich_run_id);
        DROP TABLE IF EXISTS stage_refs;
    """)
    if works:
        dhtdb.execute("DROP TABLE IF EXISTS stage_works;"
                      "CREATE TABLE stage_works (external_id varchar(255) not null, title_en varchar(512),"
                      " release_year varchar(8) null, work_type varchar(32), imdb_id varchar(32),"
                      " poster_url varchar(1024), source_url varchar(1024) not null,"
                      " primary key (external_id)) engine=InnoDB default charset=utf8mb4;")
        dhtdb.load_tsv("stage_works",
                       ["external_id", "title_en", "release_year", "work_type", "imdb_id",
                        "poster_url", "source_url"], works)
        dhtdb.execute(f"""
            INSERT INTO work_metadata (source, external_id, title_en, release_year, work_type,
                                       imdb_id, poster_url, source_url, enrich_run_id)
            SELECT 'imdb', s.external_id, s.title_en, NULLIF(s.release_year, ''), s.work_type, s.imdb_id,
                   s.poster_url, s.source_url, '{run_id}'
            FROM stage_works s
            ON DUPLICATE KEY UPDATE title_en = VALUES(title_en),
                                    release_year = VALUES(release_year),
                                    work_type = VALUES(work_type),
                                    imdb_id = VALUES(imdb_id),
                                    poster_url = VALUES(poster_url),
                                    enrich_run_id = VALUES(enrich_run_id);
            DROP TABLE IF EXISTS stage_works;
        """)


def main() -> int:
    ap = argparse.ArgumentParser(description="match torrent titles to IMDb ids")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--batch", type=int, default=200)
    ap.add_argument("--run-id", default=time.strftime("%Y%m%dT%H%M%S"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.4, help="seconds between IMDb requests")
    ap.add_argument("--state-file", default="", help="JSONL ledger of examined hashes")
    args = ap.parse_args()
    limit = 10 ** 9 if args.all else args.limit

    state_hashes: set[str] = set()
    if args.state_file and Path(args.state_file).exists():
        for line in Path(args.state_file).read_text(encoding="utf-8").splitlines():
            try:
                state_hashes.add(json.loads(line)["info_hash"])
            except (ValueError, KeyError):
                continue

    after = ""
    examined = matched = 0
    grade_a = grade_b = 0
    refs: list[tuple] = []
    works: list[tuple] = []
    work_ids: set[str] = set()
    state_lines: list[str] = []

    while examined < limit:
        rows = dhtdb.query(SCAN_SQL.format(after=after, limit=args.batch))
        if not rows:
            break
        for row in rows:
            after = row["info_hash"]
            if after in state_hashes:
                continue
            examined += 1
            title, year = clean_title(row["name"])
            if not title or len(title) < 3:
                continue
            candidates = fetch_suggestions(title)
            time.sleep(args.sleep)
            picked = pick(candidates, title, year, looks_episodic(row["name"]))
            if not picked:
                continue
            cand, grade = picked
            matched += 1
            if grade == "A":
                grade_a += 1
            else:
                grade_b += 1
            url = f"https://www.imdb.com/title/{cand['id']}/"
            refs.append((row["info_hash"], cand["id"], url, grade, "title_lookup"))
            if cand["id"] not in work_ids:
                work_ids.add(cand["id"])
                works.append((
                    cand["id"],
                    cand["title"][:512],
                    cand.get("year") or "",
                    (cand.get("type") or "")[:32],
                    cand["id"],
                    (cand.get("image") or "")[:1024],
                    url,
                ))
            if args.state_file:
                # Recorded only after the rows are committed (see below): a
                # state line written before the flush would make a rerun skip
                # seeds whose refs were never stored.
                state_lines.append(json.dumps({"info_hash": row["info_hash"], "grade": grade,
                                               "imdb": cand["id"]}, ensure_ascii=False) + "\n")
            if examined >= limit:
                break
        print(f"examined {examined}, matched {matched} (A {grade_a} / B {grade_b})", flush=True)
        if args.dry_run:
            for r in refs[:20]:
                print(r)
            break
        if len(refs) >= 500:
            write_rows(refs, works, args.run_id)
            flush_state(args.state_file, state_lines)
            refs, works, work_ids, state_lines = [], [], set(), []

    if not args.dry_run and refs:
        write_rows(refs, works, args.run_id)
    flush_state(args.state_file, state_lines)
    print(f"done: examined {examined}, matched {matched} (A {grade_a} / B {grade_b})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
