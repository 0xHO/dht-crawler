#!/usr/bin/env python3
"""Backfill the columns introduced by migration 00005 / 00006.

The crawler only writes the new counters from the moment the new binary is
running, so the rows that were collected before the migration carry empty
values.  This script fills them with the only honest interpretation of the
historical data:

* torrents.files_count = 1 for rows with files_status = 'single'
  (a single-file torrent has exactly one file; the value was NULL because the
  old writer never set it).
* torrents.discovery_count = 1 and last_seen_at = created_at
  (every stored torrent was observed at least once, by definition).
* torrents_torrent_sources.observation_count = 1 and last_seen_at = updated_at
  (same reasoning, per source).

Usage
-----
    python3 backfill_new_columns.py --dry-run
    python3 backfill_new_columns.py
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

STEPS = [
    (
        "torrents.files_count = 1 (single-file torrents)",
        "select count(*) c from torrents where files_status = 'single' and (files_count is null or files_count = 0)",
        "update torrents set files_count = 1 where files_status = 'single' and (files_count is null or files_count = 0)",
    ),
    (
        "torrents.discovery_count = 1 / last_seen_at = created_at",
        "select count(*) c from torrents where discovery_count = 0",
        "update torrents set discovery_count = 1, last_seen_at = created_at where discovery_count = 0",
    ),
    (
        "torrents_torrent_sources.observation_count = 1 / last_seen_at = updated_at",
        "select count(*) c from torrents_torrent_sources where observation_count = 0",
        "update torrents_torrent_sources set observation_count = 1, last_seen_at = updated_at where observation_count = 0",
    ),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    for title, count_sql, update_sql in STEPS:
        n = int(dhtdb.query(count_sql)[0]["c"])
        print(f"{title}: {n} rows", flush=True)
        if n == 0:
            continue
        if args.dry_run:
            continue
        start = time.time()
        dhtdb.execute(update_sql)
        print(f"  updated {n} rows in {time.time() - start:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
