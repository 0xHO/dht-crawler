"""Refresh `tags.tag_count` from `torrent_tags`.

`tag_producer.py` shards run in parallel and all write into the shared
`tags` table.  Updating `tag_count` from every shard produced deadlocks on
the hot tag rows, so the count is refreshed here by a single writer after the
shards are done.
"""
from __future__ import annotations

import argparse

import dhtdb


def main() -> int:
    ap = argparse.ArgumentParser(description="recompute tags.tag_count")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.dry_run:
        rows = dhtdb.query(
            "SELECT t.name, t.tag_count AS old_count, x.c AS new_count "
            "FROM tags t JOIN (SELECT tag_name, COUNT(*) AS c FROM torrent_tags "
            "GROUP BY tag_name) x ON x.tag_name = t.name "
            "WHERE t.tag_count <> x.c ORDER BY x.c DESC LIMIT 20;"
        )
        for row in rows:
            print(row)
        return 0
    dhtdb.execute("""
        UPDATE tags t
        JOIN (SELECT tag_name, COUNT(*) AS c FROM torrent_tags
              GROUP BY tag_name) x ON x.tag_name = t.name
        SET t.tag_count = x.c, t.updated_at = NOW(6);
    """)
    rows = dhtdb.query("SELECT COUNT(*) AS tags, SUM(tag_count) AS links FROM tags;")
    print(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
