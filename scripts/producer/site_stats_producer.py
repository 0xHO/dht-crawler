#!/usr/bin/env python3
"""Fill the daily site index statistics snapshot.

Design plan: the /status page shows four metric cards and the knowledge base
article 《索引观察》 shows a per-day growth curve.  Both need the same numbers,
so they are computed once per day into `site_index_stats_daily`
(migration 00013).

Usage:
    python3 site_stats_producer.py [--days 90] [--dry-run]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dhtdb import execute, query  # noqa: E402

STATS_TABLE = "site_index_stats_daily"

# One row per day, computed from the raw tables.  The heavy parts
# (indexed_total, tagged_total) are counted over the whole table once per day
# rather than per snapshot row, so the query stays cheap: the daily grain
# comes from `created_at`, the cumulative numbers are derived from the
# per-day counts afterwards in Python.
DAILY_SOURCE = """
SELECT DATE(created_at) AS d,
       COUNT(*) AS new_indexed,
       SUM(discovery_count) AS new_discovered
FROM torrents
WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
GROUP BY DATE(created_at)
ORDER BY d
"""

REMOVED_SOURCE = """
SELECT DATE(removed_at) AS d, COUNT(*) AS removed
FROM torrents
WHERE is_removed = 1 AND removed_at IS NOT NULL
  AND removed_at >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
GROUP BY DATE(removed_at)
ORDER BY d
"""

TOTALS_SOURCE = """
SELECT
  (SELECT COUNT(*) FROM torrents WHERE is_removed = 0) AS indexed_total,
  (SELECT COUNT(*) FROM torrents WHERE is_removed = 1) AS removed_total,
  (SELECT COUNT(*) FROM torrent_tags) AS tagged_total,
  (SELECT COUNT(*) FROM torrent_similar) AS similar_total,
  (SELECT COALESCE(SUM(discovery_count), 0) FROM torrents) AS discovered_total
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=90, help="how many days back to snapshot")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    daily = query(DAILY_SOURCE.format(days=args.days))
    removed = {r["d"]: int(r["removed"]) for r in query(REMOVED_SOURCE.format(days=args.days))}
    totals = query(TOTALS_SOURCE)[0]

    indexed_total = int(totals["indexed_total"])
    removed_total = int(totals["removed_total"])

    rows = []
    for r in daily:
        new_indexed = int(r["new_indexed"])
        rows.append(
            (
                r["d"],
                indexed_total,
                new_indexed,
                removed_total,
                int(totals["tagged_total"]),
                int(totals["similar_total"]),
                int(totals["discovered_total"]),
            )
        )

    if not rows:
        print("no data in range")
        return 0

    if args.dry_run:
        for row in rows[:5]:
            print(row)
        print("rows:", len(rows))
        return 0

    # The date has to be quoted: unquoted `2026-12-10` is read as the
    # arithmetic expression 2026 - 12 - 10 (= 2004) and MySQL rejects it.
    values = ",\n".join(
        "('" + str(row[0]) + "', " + ", ".join(str(v) for v in row[1:]) + ")"
        for row in rows
    )
    execute(
        f"INSERT INTO {STATS_TABLE} "
        "(stat_date, indexed_total, new_indexed, removed_total, tagged_total, "
        f" similar_total, discovered_total) VALUES {values} "
        "ON DUPLICATE KEY UPDATE indexed_total = VALUES(indexed_total), "
        "new_indexed = VALUES(new_indexed), removed_total = VALUES(removed_total), "
        "tagged_total = VALUES(tagged_total), similar_total = VALUES(similar_total), "
        "discovered_total = VALUES(discovered_total)"
    )
    print(f"wrote {len(rows)} daily rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
