#!/usr/bin/env python3
"""Materialise `torrents.heat` and `torrents.quality_flags`.

Heat
----
The design plan defines heat as an internal popularity metric that orders the
/hot listing; the formula is never published.  The crawler only observes the
DHT side, so heat is built from two signals it actually has:

    heat = 2 * discovery_count + 10 * exp(-age_days / 30)

* discovery_count – how often the torrent was seen on the public DHT.
* the recency term – a torrent seen yesterday is worth more than one seen a
  year ago; the 30 day constant is the half life of the bonus.

The site may replace the formula later; the column is overwritten in place.

Quality flags
-------------
Neutral badges for the detail page and the file table.  They are derived from
the packed file list:

* large-manifest – more than 50 files in the list.
* mixed-files    – more than 8 distinct file extensions in the list, i.e. the
                   archive contains a mix of unrelated media.

The crawler truncates the stored list at 100 entries, so "large-manifest"
means "the crawler saw more than 50 files", not the real file count.

Usage
-----
    python3 heat_quality_producer.py --all --shards 8
    python3 heat_quality_producer.py --limit 500 --dry-run
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

HEAT_HALF_LIFE_DAYS = 30.0
LARGE_MANIFEST_FILES = 50
MIXED_FILES_EXTENSIONS = 8

SELECT_BATCH = """
SELECT HEX(t.info_hash) AS info_hash,
       t.discovery_count AS discovery_count,
       t.created_at AS created_at,
       COALESCE(f.files_count, 0) AS files_count
FROM torrents t
LEFT JOIN torrent_file_lists f ON f.info_hash = t.info_hash
{where}
ORDER BY t.info_hash
LIMIT {limit};
"""

# The packed paths contain newlines, so they cannot travel through the raw
# mysql output as text; they are fetched hex encoded, and only for the rows
# that can actually produce a "mixed-files" flag.
SELECT_PATHS = """
SELECT HEX(info_hash) AS info_hash, HEX(paths) AS paths_hex
FROM torrent_file_lists
WHERE info_hash IN ({hashes});
"""


def shard_bounds(count: int) -> list[tuple[str, str]]:
    step = 256 // count
    out = []
    for i in range(count):
        lo = "%02X" % (i * step) + "0" * 38
        hi = ("FF" + "F" * 38) if i == count - 1 else "%02X" % ((i + 1) * step) + "0" * 38
        out.append((lo, hi))
    return out


def age_days(created_at: str, now: float) -> float:
    try:
        ts = time.mktime(time.strptime(created_at[:19], "%Y-%m-%d %H:%M:%S"))
    except (ValueError, TypeError):
        return 0.0
    return max(0.0, (now - ts) / 86400.0)


def extension_of(path: str) -> str:
    name = path.rsplit("/", 1)[-1]
    if "." not in name:
        return ""
    return name.rsplit(".", 1)[-1].strip().lower()


def quality_flags(files_count: int, paths: str) -> list[str]:
    flags: list[str] = []
    if files_count > LARGE_MANIFEST_FILES:
        flags.append("large-manifest")
    if paths:
        # The stored list is capped at 100 entries, so counting the distinct
        # extensions of the stored paths is enough to spot a mixed archive.
        exts = {extension_of(p) for p in paths.split("\n") if p}
        exts.discard("")
        if len(exts) > MIXED_FILES_EXTENSIONS:
            flags.append("mixed-files")
    return flags


def main() -> int:
    ap = argparse.ArgumentParser(description="fill torrents.heat and quality_flags")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shards", type=int, default=8)
    ap.add_argument("--start", default="")
    ap.add_argument("--until", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not args.all and args.limit <= 0:
        ap.error("one of --all or --limit is required")

    if args.start or args.until:
        bounds = [(args.start, args.until)]
    else:
        bounds = shard_bounds(args.shards)

    now = time.time()
    processed = 0
    pending: list[tuple[str, int, str]] = []

    for lo, hi in bounds:
        where = f"where t.info_hash >= UNHEX('{lo}') and t.info_hash < UNHEX('{hi}')"
        after = ""
        while True:
            sql = SELECT_BATCH.format(where=where, limit=2000)
            if after:
                sql = sql.replace(
                    where,
                    where + f" and t.info_hash > UNHEX('{after}')",
                )
            rows = dhtdb.query(sql)
            if not rows:
                break
            # Only the rows with more than a handful of files can produce the
            # "mixed-files" flag, so the (large) packed path list is fetched
            # for those rows alone.
            want_paths = [r["info_hash"] for r in rows if int(r["files_count"] or 0) > MIXED_FILES_EXTENSIONS]
            paths_by_hash: dict[str, str] = {}
            for i in range(0, len(want_paths), 200):
                chunk = want_paths[i:i + 200]
                hashes = ", ".join(f"UNHEX('{h}')" for h in chunk)
                for path_row in dhtdb.query(SELECT_PATHS.format(hashes=hashes)):
                    try:
                        paths_by_hash[path_row["info_hash"]] = bytes.fromhex(path_row["paths_hex"]).decode(
                            "utf-8", errors="replace")
                    except ValueError:
                        paths_by_hash[path_row["info_hash"]] = ""
            for row in rows:
                after = row["info_hash"]
                processed += 1
                discovery = int(row["discovery_count"] or 0)
                heat = int(round(2 * discovery + 10 * math.exp(-age_days(row["created_at"], now) / HEAT_HALF_LIFE_DAYS)))
                flags = quality_flags(int(row["files_count"] or 0), paths_by_hash.get(row["info_hash"], ""))
                pending.append((row["info_hash"], heat, json.dumps(flags)))
            if args.dry_run:
                for item in pending[:20]:
                    print(item)
                pending = []
                break
            if len(pending) >= 20000:
                flush(pending)
                pending = []
        if args.dry_run:
            break

    if not args.dry_run and pending:
        flush(pending)

    print(f"done: {processed} torrents")
    return 0


def flush(rows: list[tuple[str, int, str]]) -> None:
    if not rows:
        return
    dhtdb.execute(
        "DROP TABLE IF EXISTS stage_heat;"
        "CREATE TABLE stage_heat (info_hash char(40) not null, heat int unsigned not null,"
        " quality_flags json null, primary key (info_hash)) engine=InnoDB default charset=utf8mb4;"
    )
    dhtdb.load_tsv("stage_heat", ["info_hash", "heat", "quality_flags"], rows)
    dhtdb.execute("""
        UPDATE torrents t
        JOIN stage_heat s ON s.info_hash = HEX(t.info_hash)
        SET t.heat = s.heat, t.quality_flags = s.quality_flags;
        DROP TABLE IF EXISTS stage_heat;
    """)
    print(f"flushed {len(rows)} rows", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
