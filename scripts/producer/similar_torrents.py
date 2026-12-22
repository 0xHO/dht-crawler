#!/usr/bin/env python3
"""Compute the "more like this" table (`torrent_similar`).

Scoring
-------
For every anchor torrent the script looks for candidates that share tags with
it and combines three normalised components:

* tag_score   – IDF weighted tag overlap.  A tag's IDF is
                log(total_tagged_torrents / tag_count), so a rare tag such as
                "ubuntu" or "sci-fi" carries far more signal than "mp4".
                The overlap is divided by the sum of the IDF weights of the
                union of both tag sets, which keeps the score in 0..1 and
                penalises candidates that only match on generic tags.
* class_score – 0.5 * same non_adult_type + 0.3 * same medium
                + 0.2 * same language.
* fresh_score – exp(-age_days / half_life), half life 180 days.

final = 0.6 * tag_score + 0.25 * class_score + 0.15 * fresh_score

Only the top N candidates per anchor are stored (default 20).

Strategy
--------
Candidates are found through the rare-tag anchor: the two rarest tags of the
anchor are used to pull a candidate pool from `torrent_tags` (the
covering index on (tag_name, info_hash) makes this a cheap index scan), and
the full score is then computed against that pool.  This avoids the quadratic
all-pairs scan the table size would otherwise require.

Usage
-----
    python3 similar_torrents.py --limit 5000          # incremental batch
    python3 similar_torrents.py --all --top 20        # full recompute
    python3 similar_torrents.py --rebuild --limit 1000
    python3 similar_torrents.py --dry-run --limit 50
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

WEIGHT_TAG = 0.60
WEIGHT_CLASS = 0.25
WEIGHT_FRESH = 0.15
FRESH_HALF_LIFE_DAYS = 180.0

ANCHORS_SQL = """
SELECT HEX(t.info_hash) AS info_hash,
       t.created_at AS created_at,
       COALESCE(c.non_adult_type, 0) AS non_adult_type,
       COALESCE(c.medium, 0) AS medium,
       COALESCE(c.language, 0) AS language
FROM torrents t
LEFT JOIN torrent_classifications c ON c.info_hash = t.info_hash
JOIN torrent_tags l ON l.info_hash = t.info_hash
{where}
GROUP BY t.info_hash, t.created_at, c.non_adult_type, c.medium, c.language
ORDER BY t.info_hash
LIMIT {limit};
"""

WHERE_NEW = "WHERE NOT EXISTS (SELECT 1 FROM torrent_similar s WHERE s.info_hash = t.info_hash)"
WHERE_REBUILD = ""

TAGS_SQL = """
SELECT HEX(l.info_hash) AS info_hash, l.tag_name, g.tag_count
FROM torrent_tags l
JOIN tags g ON g.name = l.tag_name
WHERE l.info_hash IN ({hashes})
"""

CANDIDATE_SQL = """
SELECT HEX(l2.info_hash) AS info_hash, l2.tag_name
FROM torrent_tags l2
WHERE l2.tag_name IN ({tags})
LIMIT {limit};
"""

CANDIDATE_META_SQL = """
SELECT HEX(t.info_hash) AS info_hash,
       t.created_at AS created_at,
       COALESCE(c.non_adult_type, 0) AS non_adult_type,
       COALESCE(c.medium, 0) AS medium,
       COALESCE(c.language, 0) AS language
FROM torrents t
LEFT JOIN torrent_classifications c ON c.info_hash = t.info_hash
WHERE t.info_hash IN ({hashes});
"""


def quote_hashes(values: list[str]) -> str:
    return ",".join(f"UNHEX('{v}')" for v in values)


def fetch_anchors(after: str, limit: int, rebuild: bool,
                   start: str = "", until: str = "") -> list[dict[str, str]]:
    clauses = []
    if start:
        clauses.append(f"t.info_hash >= UNHEX('{start}')")
    if until:
        clauses.append(f"t.info_hash < UNHEX('{until}')")
    if after:
        clauses.append(f"t.info_hash > UNHEX('{after}')")
    if not rebuild:
        clauses.append(WHERE_NEW.replace("WHERE ", "", 1))
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = ANCHORS_SQL.format(where=where, limit=limit)
    return dhtdb.query(sql)


def tag_sets(hashes: list[str]) -> dict[str, dict[str, int]]:
    """{info_hash: {tag_name: tag_count}}"""
    out: dict[str, dict[str, int]] = defaultdict(dict)
    if not hashes:
        return out
    rows = dhtdb.query_rows(TAGS_SQL.format(hashes=quote_hashes(hashes)))
    for info_hash, tag_name, tag_count in rows:
        out[info_hash][tag_name] = int(tag_count)
    return out


def idf(tag_count: int, total: int) -> float:
    if tag_count <= 0:
        return 0.0
    return math.log(max(total, tag_count) / tag_count)


def fresh_score(created_at: str, now: float) -> float:
    try:
        ts = time.mktime(time.strptime(created_at[:19], "%Y-%m-%d %H:%M:%S"))
    except (ValueError, TypeError):
        return 0.0
    age_days = max(0.0, (now - ts) / 86400.0)
    return math.exp(-age_days / FRESH_HALF_LIFE_DAYS)


def class_score(anchor: dict[str, str], cand: dict[str, str]) -> float:
    score = 0.0
    if anchor["non_adult_type"] != "0" and anchor["non_adult_type"] == cand["non_adult_type"]:
        score += 0.5
    if anchor["medium"] != "0" and anchor["medium"] == cand["medium"]:
        score += 0.3
    if anchor["language"] != "0" and anchor["language"] == cand["language"]:
        score += 0.2
    return score


def main() -> int:
    ap = argparse.ArgumentParser(description="compute torrent_similar")
    ap.add_argument("--limit", type=int, default=5000, help="anchors to process")
    ap.add_argument("--batch", type=int, default=200, help="anchors per DB round trip")
    ap.add_argument("--top", type=int, default=20, help="candidates kept per anchor")
    ap.add_argument("--pool", type=int, default=400,
                    help="candidate pool size per anchor (rare-tag anchor)")
    ap.add_argument("--all", action="store_true", help="process every anchor")
    ap.add_argument("--rebuild", action="store_true", help="recompute existing rows")
    ap.add_argument("--dry-run", action="store_true", help="do not write")
    ap.add_argument("--start", default="", help="lower info_hash bound (inclusive, 40 hex)")
    ap.add_argument("--until", default="", help="upper info_hash bound (exclusive, 40 hex)")
    args = ap.parse_args()

    total = dhtdb.query("SELECT COUNT(DISTINCT info_hash) AS n FROM torrent_tags")[0]
    total_tagged = int(total["n"])
    total = dhtdb.query("SELECT COUNT(*) AS n FROM torrents")[0]
    total_torrents = int(total["n"])
    print(f"tagged torrents: {total_tagged}, torrents: {total_torrents}", flush=True)

    now = time.time()
    after = ""
    processed = 0
    rows_to_write: list[tuple] = []
    stats = defaultdict(int)

    while processed < args.limit:
        want = min(args.batch, args.limit - processed)
        anchors = fetch_anchors(after, want, args.rebuild, args.start, args.until)
        if not anchors:
            break
        hashes = [a["info_hash"] for a in anchors]
        after = hashes[-1]
        processed += len(anchors)

        tags = tag_sets(hashes)
        # candidates are pulled per anchor using its two rarest tags
        pool: dict[str, set[str]] = defaultdict(set)
        for info_hash, tag_map in tags.items():
            if not tag_map:
                continue
            rare = sorted(tag_map.items(), key=lambda kv: kv[1])[:2]
            if not rare:
                continue
            names = ",".join(f"'{n}'" for n, _ in rare)
            rows = dhtdb.query_rows(
                CANDIDATE_SQL.format(tags=names, limit=args.pool))
            for cand_hash, tag_name in rows:
                if cand_hash != info_hash:
                    pool[info_hash].add(cand_hash)

        cand_hashes = sorted({c for s in pool.values() for c in s})
        meta: dict[str, dict[str, str]] = {}
        for i in range(0, len(cand_hashes), 500):
            chunk = cand_hashes[i:i + 500]
            rows = dhtdb.query(CANDIDATE_META_SQL.format(hashes=quote_hashes(chunk)))
            for row in rows:
                meta[row["info_hash"]] = row
        cand_tags = tag_sets(cand_hashes)

        for anchor in anchors:
            info_hash = anchor["info_hash"]
            anchor_tags = tags.get(info_hash, {})
            if not anchor_tags:
                continue
            anchor_weight = sum(idf(c, total_tagged) for c in anchor_tags.values())
            scored = []
            for cand_hash in pool.get(info_hash, ()):  # noqa: B007
                cand_tag_map = cand_tags.get(cand_hash, {})
                if not cand_tag_map:
                    continue
                shared = set(anchor_tags) & set(cand_tag_map)
                if not shared:
                    continue
                shared_weight = sum(idf(cand_tag_map[t], total_tagged) for t in shared)
                union_weight = anchor_weight + sum(
                    idf(cand_tag_map[t], total_tagged) for t in set(cand_tag_map) - set(anchor_tags))
                tag_score = shared_weight / union_weight if union_weight else 0.0
                cand_meta = meta.get(cand_hash)
                if not cand_meta:
                    continue
                c_score = class_score(anchor, cand_meta)
                f_score = fresh_score(cand_meta["created_at"], now)
                score = WEIGHT_TAG * tag_score + WEIGHT_CLASS * c_score + WEIGHT_FRESH * f_score
                if score <= 0:
                    continue
                scored.append((score, tag_score, c_score, f_score, shared_weight,
                               ",".join(sorted(shared)), cand_hash))
            scored.sort(reverse=True)
            for score, tag_score, c_score, f_score, shared_weight, shared, cand_hash in scored[:args.top]:
                stats["pairs"] += 1
                rows_to_write.append((info_hash, cand_hash, f"{score:.6f}", f"{tag_score:.6f}",
                                      f"{c_score:.6f}", f"{f_score:.6f}", shared[:512],
                                      f"{shared_weight:.6f}"))
        if args.dry_run:
            for row in rows_to_write[:20]:
                print(row)
            break
        if len(rows_to_write) >= 50000:
            write(rows_to_write)
            rows_to_write = []
        if processed % 1000 == 0:
            print(f"processed {processed} anchors, pairs {stats['pairs']}", flush=True)

    if not args.dry_run:
        write(rows_to_write)
    print(f"done: {processed} anchors, {stats['pairs']} pairs")
    return 0


def write(rows: list[tuple]) -> None:
    if not rows:
        return
    # Staging is per-process: parallel shards used to share one table name and
    # raced on CREATE/DROP ("table already exists" / "doesn't exist").
    stage = f"stage_similar_{os.getpid()}"
    dhtdb.execute(
        f"DROP TABLE IF EXISTS {stage};"
        f"CREATE TABLE {stage} (info_hash char(40) not null, similar_info_hash char(40) not null,"
        " score double not null, tag_score double not null, class_score double not null,"
        " fresh_score double not null, shared_tags varchar(512) not null, idf_weight double not null,"
        " primary key (info_hash, similar_info_hash)) engine=InnoDB default charset=utf8mb4;")
    dhtdb.load_tsv(stage,
                   ["info_hash", "similar_info_hash", "score", "tag_score", "class_score",
                    "fresh_score", "shared_tags", "idf_weight"], rows)
    dhtdb.execute(f"""
        INSERT INTO torrent_similar (info_hash, similar_info_hash, score, tag_score, class_score,
                                     fresh_score, shared_tags, idf_weight, computed_at)
        SELECT UNHEX(s.info_hash), UNHEX(s.similar_info_hash), s.score, s.tag_score, s.class_score,
               s.fresh_score, s.shared_tags, s.idf_weight, NOW(6)
        FROM {stage} s
        ON DUPLICATE KEY UPDATE score = VALUES(score), tag_score = VALUES(tag_score),
                                class_score = VALUES(class_score), fresh_score = VALUES(fresh_score),
                                shared_tags = VALUES(shared_tags), idf_weight = VALUES(idf_weight),
                                computed_at = NOW(6);
        DROP TABLE IF EXISTS {stage};
    """)
    print(f"wrote {len(rows)} similar pairs", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
