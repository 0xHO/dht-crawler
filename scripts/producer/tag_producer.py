#!/usr/bin/env python3
"""Tag producer: writes the `tags` dictionary and the `torrent_tags` table.

Design
------
Tags are produced in two independent layers:

* machine rules (this script) — derived from what the crawler already stores:
  the torrent name, the file extension, the packed file list and the
  classification label (`torrent_classifications`).  Cheap, deterministic,
  re-runnable.
* LLM tags (see `llm_tag_producer.py`) — optional, higher precision, lower
  recall, stored with `source='llm'`.

A tag name is normalised to lower case and trimmed; the dictionary table
`tags` holds one row per distinct name plus a group and a usage counter, the
link table `torrent_tags` holds the (torrent, tag) relation.  The two are
kept apart on purpose: the site needs "which tags exist" and "which torrents
carry a tag" independently, and the covering index on
`(tag_name, info_hash)` is what makes the multi-tag similarity lookup fast.

Usage
-----
    python3 tag_producer.py --limit 20000           # incremental batch
    python3 tag_producer.py --all --batch 5000      # full rebuild (slow)
    python3 tag_producer.py --rebuild --limit 5000  # recompute existing links
    python3 tag_producer.py --dry-run --limit 200    # print only

The script is incremental by default: a torrent that already has at least one
link row is skipped unless `--rebuild` is given.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

# --------------------------------------------------------------------------
# Rule tables
# --------------------------------------------------------------------------

# spec.yml code table `non_adult_type` -> tag (content group)
NON_ADULT_TYPE_TAGS = {
    1: ("anime", "content"),
    2: ("tv_show", "content"),
    3: ("movie", "content"),
    4: ("music", "content"),
    5: ("audiobook", "content"),
    6: ("ebook", "content"),
    7: ("comic", "content"),
    8: ("software", "content"),
    9: ("game", "content"),
    10: ("course", "content"),
    11: ("images", "content"),
    12: ("data", "content"),
    13: ("other", "content"),
}

# spec.yml code table `language` -> tag (language group)
LANGUAGE_TAGS = {
    1: ("english", "language"),
    2: ("chinese", "language"),
    3: ("japanese", "language"),
    4: ("russian", "language"),
    5: ("korean", "language"),
    6: ("spanish", "language"),
    7: ("other_language", "language"),
}

# spec.yml code table `medium` -> tag (content group)
MEDIUM_TAGS = {
    1: ("video", "content"),
    2: ("images", "content"),
    3: ("comic", "content"),
    4: ("mixed_media", "content"),
}

# name patterns -> (tag, group).  Order matters only for readability; every
# match adds a tag, tags are a set.
NAME_RULES: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\b(2160p|4k|uhd)\b", re.I), "4k", "quality"),
    (re.compile(r"\b1080p\b", re.I), "1080p", "quality"),
    (re.compile(r"\b720p\b", re.I), "720p", "quality"),
    (re.compile(r"\b480p\b|\bsd\b", re.I), "sd", "quality"),
    (re.compile(r"\bbd(?:rip)?\b|\bblu-?ray\b", re.I), "bluray", "source"),
    (re.compile(r"\bweb-?dl\b", re.I), "web_dl", "source"),
    (re.compile(r"\bweb-?rip\b|\bwebrip\b", re.I), "web_rip", "source"),
    (re.compile(r"\bhdtv\b", re.I), "hdtv", "source"),
    (re.compile(r"\bdvd(?:rip|scr)?\b", re.I), "dvd", "source"),
    (re.compile(r"\bremux\b", re.I), "remux", "source"),
    (re.compile(r"\bhdr(?:10)?\b|\bdolby ?vision\b", re.I), "hdr", "tech"),
    (re.compile(r"\bh\.?265\b|\bx265\b|\bhevc\b", re.I), "h265", "tech"),
    (re.compile(r"\bh\.?264\b|\bx264\b|\bavc\b", re.I), "h264", "tech"),
    (re.compile(r"\bav1\b", re.I), "av1", "tech"),
    (re.compile(r"\bproper\b|\brepack\b", re.I), "repack", "release"),
    (re.compile(r"\bmulti\b|\bdual\b", re.I), "multi_audio", "release"),
    (re.compile(r"\bfull\s?disc\b", re.I), "full_disc", "release"),
    (re.compile(r"\blossless\b|\bflac\b|\bdts-?hd\b|\bape\b", re.I), "lossless_audio", "quality"),
    (re.compile(r"\bsubbed\b|\bsub\b|\bdual-?audio\b", re.I), "subtitled", "release"),
    (re.compile(r"\b(?:19|20)\d{2}\b"), "has_year", "general"),
    (re.compile(r"\bseason\s*\d+\b|\bs\d{1,2}e\d{1,2}\b|\bcomplete\b", re.I), "tv_series_pack", "general"),
    # subtitle / audio languages
    (re.compile(r"\b(?:chs|cht|zh-?sub|chinese\s*sub(?:s|titles)?|\u4e2d\u5b57|\u7b80\u4e2d|\u7e41\u4e2d)\b", re.I), "chinese_subtitles", "language"),
    (re.compile(r"\b(?:eng?\s*sub(?:s|titles)?|english\s*sub(?:s|titles)?)\b", re.I), "english_subtitles", "language"),
    (re.compile(r"\b(?:jpn?\s*sub(?:s|titles)?|japanese\s*sub(?:s|titles)?)\b", re.I), "japanese_subtitles", "language"),
    (re.compile(r"\b(?:rus\s*sub(?:s|titles)?|russian\s*sub(?:s|titles)?)\b", re.I), "russian_subtitles", "language"),
    # audio codecs
    (re.compile(r"\baac(?:\d(?:\.\d)?)?\b", re.I), "aac", "tech"),
    (re.compile(r"\bac-?3\b|\bdolby\s*digital\b", re.I), "ac3", "tech"),
    (re.compile(r"\bdts(?:-?hd|-?x)?\b", re.I), "dts", "tech"),
    (re.compile(r"\btrue-?hd\b", re.I), "truehd", "tech"),
    (re.compile(r"\bopus\b", re.I), "opus", "tech"),
    (re.compile(r"\bflac\b", re.I), "flac", "tech"),
    # video details
    (re.compile(r"\b10-?bit\b", re.I), "10bit", "tech"),
    (re.compile(r"\b(?:50|60)\s?fps\b", re.I), "high_fps", "tech"),
    (re.compile(r"\bhdr10\+?\b", re.I), "hdr", "tech"),
    # release quality / provenance
    (re.compile(r"\b(?:hd-?cam|cam-?rip|telesync|\bts\b)\b", re.I), "cam", "source"),
    (re.compile(r"\bscreener\b|\bdvdscr\b", re.I), "screener", "source"),
    (re.compile(r"\b(?:dvd-?rip)\b", re.I), "dvd", "source"),
    # streaming platforms
    (re.compile(r"\bnetflix\b|\bnf\b", re.I), "netflix", "source"),
    (re.compile(r"\b(?:amzn|amazon)\b", re.I), "amazon_prime", "source"),
    (re.compile(r"\b(?:dsnp|disney\s*\+?)\b", re.I), "disney_plus", "source"),
    (re.compile(r"\b(?:hmax|hbo(?:\s*max)?)\b", re.I), "hbo_max", "source"),
    (re.compile(r"\b(?:atvp|apple\s*tv)\b", re.I), "apple_tv", "source"),
    # content shapes
    (re.compile(r"\bpodcast\b", re.I), "podcast", "content"),
    (re.compile(r"\btutorial\b|\bcourse\b|\budemy\b", re.I), "course", "content"),
]

# extension -> tag (tech group).  Only distinctive extensions are tagged; a
# generic .txt does not say much about a torrent.
EXTENSION_TAGS = {
    "mkv": ("mkv", "tech"), "mp4": ("mp4", "tech"), "avi": ("avi", "tech"),
    "m2ts": ("m2ts", "tech"), "ts": ("mpeg_ts", "tech"), "mov": ("mov", "tech"),
    "wmv": ("wmv", "tech"), "flv": ("flv", "tech"), "iso": ("disc_image", "tech"),
    "pdf": ("pdf", "tech"), "epub": ("epub", "tech"), "mobi": ("mobi", "tech"),
    "azw3": ("azw3", "tech"), "djvu": ("djvu", "tech"), "cbr": ("comic_archive", "tech"),
    "cbz": ("comic_archive", "tech"), "zip": ("zip", "tech"), "rar": ("rar", "tech"),
    "7z": ("7z", "tech"), "exe": ("executable", "tech"), "msi": ("installer", "tech"),
    "apk": ("apk", "tech"), "img": ("disk_image", "tech"), "iso_img": ("disc_image", "tech"),
}

# A name is often a scene release; the site wants a "clean" title, so the
# trailing site/rarbg noise is stripped for the LLM/enrichment stage.
NOISE_PATTERNS = [
    re.compile(r"[-–—]\s*(?:www\.[^\s]+|RARBG\S*|TGx?|EMBER|SMOKY|YTS(?:[A-Z]{2})?)\s*$", re.I),
]


def normalize_tag(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())[:191]


def extract_tags(name: str, extension: str, non_adult_type: int, language: int,
                 medium: int) -> dict[str, tuple[str, int]]:
    """Return {tag_name: (tag_group, confidence)} for one torrent."""
    out: dict[str, tuple[str, int]] = {}

    def add(tag: str, group: str, confidence: int) -> None:
        tag = normalize_tag(tag)
        if not tag:
            return
        prev = out.get(tag)
        if prev is None or prev[1] < confidence:
            out[tag] = (group, confidence)

    if non_adult_type in NON_ADULT_TYPE_TAGS:
        tag, group = NON_ADULT_TYPE_TAGS[non_adult_type]
        add(tag, group, 95)
    if language in LANGUAGE_TAGS:
        tag, group = LANGUAGE_TAGS[language]
        add(tag, group, 90)
    if medium in MEDIUM_TAGS:
        tag, group = MEDIUM_TAGS[medium]
        add(tag, group, 80)

    for pattern, tag, group in NAME_RULES:
        if pattern.search(name or ""):
            add(tag, group, 75)

    ext = (extension or "").strip().lower().lstrip(".")
    if ext in EXTENSION_TAGS:
        tag, group = EXTENSION_TAGS[ext]
        add(tag, group, 70)

    return out


def clean_title(name: str) -> str:
    """Strip common release-site noise from a torrent name."""
    out = name or ""
    for pattern in NOISE_PATTERNS:
        out = pattern.sub("", out)
    return out.strip(" -–—[]()")


# --------------------------------------------------------------------------
# Producer
# --------------------------------------------------------------------------

SELECT_BATCH = """
SELECT HEX(t.info_hash) AS info_hash,
       HEX(t.name) AS name_hex,
       HEX(COALESCE(t.extension, '')) AS extension_hex,
       COALESCE(c.non_adult_type, 0) AS non_adult_type,
       COALESCE(c.language, 0) AS language,
       COALESCE(c.medium, 0) AS medium,
       COALESCE(t.content_class, 2) AS content_class
FROM torrents t
LEFT JOIN torrent_classifications c ON c.info_hash = t.info_hash
{where}
ORDER BY t.info_hash
LIMIT {limit};
"""


def fetch_batch(after: str, limit: int, rebuild: bool,
                start: str = "", until: str = "") -> list[dict[str, str]]:
    clauses = []
    if start:
        clauses.append(f"t.info_hash >= UNHEX('{start}')")
    if until:
        clauses.append(f"t.info_hash < UNHEX('{until}')")
    if after:
        clauses.append(f"t.info_hash > UNHEX('{after}')")
    if not rebuild:
        clauses.append("NOT EXISTS (SELECT 1 FROM torrent_tags l WHERE l.info_hash = t.info_hash)")
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = SELECT_BATCH.format(where=where, limit=limit)
    rows = dhtdb.query_rows(sql)
    keys = ["info_hash", "name_hex", "extension_hex", "non_adult_type", "language",
            "medium", "content_class"]
    out = []
    for row in rows:
        if len(row) != len(keys):
            # A name that still contains a control character broke the
            # column alignment of the batch output; skip that row.
            continue
        out.append(dict(zip(keys, row)))
    return out


def decode_text(value: str) -> str:
    """Decode a HEX() transported UTF-8 value.

    HEX() is used because the batch output of the mysql client cannot carry
    control characters inside a value safely: a name that still contains a
    tab or newline would break the column alignment of the output.
    """
    try:
        return bytes.fromhex(value).decode("utf-8", errors="replace")
    except ValueError:
        return ""

def main() -> int:
    ap = argparse.ArgumentParser(description="produce tags + torrent_tags")
    ap.add_argument("--limit", type=int, default=20000, help="max torrents to process")
    ap.add_argument("--batch", type=int, default=5000, help="rows per DB round trip")
    ap.add_argument("--all", action="store_true", help="process every torrent")
    ap.add_argument("--rebuild", action="store_true",
                    help="recompute links for torrents that already have them")
    ap.add_argument("--dry-run", action="store_true", help="do not write")
    ap.add_argument("--skip-content-class", type=int, default=1,
                    help="skip torrents whose content_class equals this value (1=adult)")
    ap.add_argument("--start", default="", help="lower info_hash bound (inclusive, 40 hex)")
    ap.add_argument("--until", default="", help="upper info_hash bound (exclusive, 40 hex)")
    args = ap.parse_args()
    if args.all and args.limit == 20000:
        args.limit = 10 ** 9

    total = 0
    after = ""
    tag_rows: list[tuple[str, str]] = []
    link_rows: list[tuple[str, str, str, int]] = []
    processed = 0

    while processed < args.limit:
        want = min(args.batch, args.limit - processed)
        rows = fetch_batch(after, want, args.rebuild, args.start, args.until)
        if not rows:
            break
        for row in rows:
            after = row["info_hash"]
            processed += 1
            if int(row.get("content_class", 2)) == args.skip_content_class:
                continue
            name = decode_text(row["name_hex"])
            extension = decode_text(row["extension_hex"])
            tags = extract_tags(name, extension, int(row["non_adult_type"]),
                                int(row["language"]), int(row["medium"]))
            for tag, (group, conf) in tags.items():
                tag_rows.append((tag, group))
                link_rows.append((row["info_hash"], tag, "machine", conf))
        if args.dry_run:
            for row in link_rows[:20]:
                print(row)
            break
        if len(link_rows) >= 200000:
            flush(tag_rows, link_rows)
            tag_rows, link_rows = [], []
        if processed % 5000 == 0:
            print(f"processed {processed}", flush=True)

    if not args.dry_run:
        flush(tag_rows, link_rows)
    total = processed
    print(f"done: {total} torrents scanned")
    return 0


def flush(tag_rows: list[tuple[str, str]], link_rows: list[tuple[str, str, str, int]]) -> None:
    if not tag_rows and not link_rows:
        return
    # Staging tables are per-process so that parallel shards never collide.
    suffix = str(os.getpid())
    stage_tags = f"stage_tags_{suffix}"
    stage_links = f"stage_links_{suffix}"
    # LOAD DATA INFILE runs in its own session, so staging must be real tables.
    dhtdb.execute(f"DROP TABLE IF EXISTS {stage_tags};"
                  f"CREATE TABLE {stage_tags} (name varchar(191) not null, tag_group varchar(64) not null) "
                  "engine=InnoDB default charset=utf8mb4;"
                  f"DROP TABLE IF EXISTS {stage_links};"
                  f"CREATE TABLE {stage_links} (info_hash char(40) not null, tag_name varchar(191) not null,"
                  " source enum('machine','llm','manual') not null, confidence tinyint unsigned not null,"
                  " primary key (info_hash, tag_name)) engine=InnoDB default charset=utf8mb4;")
    if tag_rows:
        dhtdb.load_tsv(stage_tags, ["name", "tag_group"], tag_rows)
    if link_rows:
        # Insert in a deterministic primary-key order.  Random order across
        # concurrent shards makes InnoDB take gap locks in different
        # sequences, which is what produced the 1213 deadlocks.
        link_rows = sorted(link_rows, key=lambda r: (r[0], r[1]))
        dhtdb.load_tsv(stage_links, ["info_hash", "tag_name", "source", "confidence"], link_rows)
    # `tags` is shared by every shard, so this statement must not take row
    # locks on it: INSERT IGNORE only inserts missing names and never updates
    # an existing row.  The tag_count refresh is a separate single-writer
    # step (recount_tags.py) run after all shards are done.
    dhtdb.execute(f"""
        INSERT IGNORE INTO tags (name, tag_group, tag_count, created_at, updated_at)
        SELECT s.name,
               MIN(s.tag_group),
               0,
               NOW(6),
               NOW(6)
        FROM {stage_tags} s
        GROUP BY s.name
        ;
        INSERT INTO torrent_tags (info_hash, tag_name, source, confidence, created_at, updated_at)
        SELECT UNHEX(l.info_hash), l.tag_name, l.source, l.confidence, NOW(6), NOW(6)
        FROM {stage_links} l
        ON DUPLICATE KEY UPDATE source = VALUES(source),
                                confidence = GREATEST(torrent_tags.confidence, VALUES(confidence)),
                                updated_at = NOW(6);
        DROP TABLE IF EXISTS {stage_tags};
        DROP TABLE IF EXISTS {stage_links};
    """)
    print(f"flushed {len(tag_rows)} tag rows / {len(link_rows)} link rows", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
