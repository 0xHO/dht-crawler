#!/usr/bin/env python3
"""Build the tag co-occurrence matrix (`tag_cooccurrence`).

The tag landing page shows the tags that co-occur most often with the page's
own tag.  The relation is derived from `torrent_tags`; this script
materialises it so the page does not have to run a self join over ~1M rows on
every request.

Pairs are counted in both directions, because "sci-fi co-occurs with 1080p"
is as interesting to the sci-fi page as it is to the 1080p page.

Usage
-----
    python3 tag_cooccurrence_producer.py --dry-run
    python3 tag_cooccurrence_producer.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

# Only the most common tags are useful as landing pages, and a full pair
# matrix over every tag would be huge.  The threshold keeps the matrix to a
# manageable size while still covering every tag that can get a page.
MIN_SHARED = 3


def main() -> int:
    ap = argparse.ArgumentParser(description="build tag_cooccurrence")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--min-shared", type=int, default=MIN_SHARED)
    args = ap.parse_args()

    rows = dhtdb.query("""
        SELECT a.tag_name AS tag_name,
               b.tag_name AS other_name,
               COUNT(*) AS shared_count
        FROM torrent_tags a
        JOIN torrent_tags b
          ON b.info_hash = a.info_hash AND b.tag_name > a.tag_name
        GROUP BY a.tag_name, b.tag_name
        HAVING shared_count >= %d
        ORDER BY shared_count DESC;
    """ % args.min_shared)
    print(f"pairs: {len(rows)}", flush=True)
    if args.dry_run:
        for row in rows[:20]:
            print(row)
        return 0

    # Both directions.
    both = []
    for row in rows:
        both.append((row["tag_name"], row["other_name"], int(row["shared_count"])))
        both.append((row["other_name"], row["tag_name"], int(row["shared_count"])))

    dhtdb.execute("""
        DROP TABLE IF EXISTS stage_cooc;
        CREATE TABLE stage_cooc (
          tag_name varchar(191) not null,
          other_name varchar(191) not null,
          shared_count int unsigned not null,
          primary key (tag_name, other_name)
        ) engine=InnoDB default charset=utf8mb4;
    """)
    dhtdb.load_tsv("stage_cooc", ["tag_name", "other_name", "shared_count"], both)
    dhtdb.execute("""
        INSERT INTO tag_cooccurrence (tag_name, other_name, shared_count, created_at, updated_at)
        SELECT tag_name, other_name, shared_count, NOW(6), NOW(6) FROM stage_cooc
        ON DUPLICATE KEY UPDATE shared_count = VALUES(shared_count), updated_at = NOW(6);
        DROP TABLE IF EXISTS stage_cooc;
    """)
    stat = dhtdb.query("SELECT COUNT(*) AS pairs, MAX(shared_count) AS max_shared FROM tag_cooccurrence;")
    print(stat)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
