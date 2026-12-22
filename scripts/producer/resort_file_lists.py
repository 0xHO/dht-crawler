#!/usr/bin/env python3
"""Re-sort the stored torrent file lists by file size (largest first).

The crawler now sorts `info.Files` by size before it packs them into
`torrent_file_lists` (see internal/dhtcrawler/persist.go), but the rows that
were collected before that change still keep the order in which the metainfo
happened to list the files.  The site sorts the file table by size, so the
stored order should match.

Packed format (see migrations/00003_torrent_file_lists.sql)
----------------------------------------------------------
    paths  – newline separated; inside a path "\" -> "\\" and newline -> "\\n"
    sizes  – comma separated plain integers, same order as paths

The values are transported base64 encoded because the packed paths contain
real newlines and backslashes, which the mysql batch output cannot carry
safely.

Usage
-----
    python3 resort_file_lists.py --dry-run --limit 1000
    python3 resort_file_lists.py --all
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

SELECT_BATCH = """
SELECT HEX(info_hash) AS info_hash,
       HEX(sizes) AS sizes_hex
FROM torrent_file_lists
{where}
ORDER BY info_hash
LIMIT {limit};
"""

SELECT_PATHS = """
SELECT HEX(info_hash) AS info_hash, HEX(paths) AS paths_hex
FROM torrent_file_lists
WHERE info_hash IN ({hashes});
"""


def decode(value: str) -> str:
    """Decode a HEX() transported UTF-8 value.

    HEX() is used instead of TO_BASE64() because MySQL wraps base64 output
    at 76 characters, which breaks the line based parsing of the batch
    output.
    """
    return bytes.fromhex(value).decode("utf-8", errors="replace")


def unescape(path: str) -> str:
    """Undo the packing escapes of a single path segment."""
    out: list[str] = []
    i = 0
    while i < len(path):
        ch = path[i]
        if ch == "\\" and i + 1 < len(path):
            nxt = path[i + 1]
            if nxt == "\\":
                out.append("\\")
                i += 2
                continue
            if nxt == "n":
                out.append("\n")
                i += 2
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def escape(path: str) -> str:
    """Apply the packing escapes of a single path segment."""
    return path.replace("\\", "\\\\").replace("\n", "\\n")


def hex_literal(text: str) -> str:
    """MySQL expression for an exact UTF-8 string literal.

    The packed paths contain backslashes, which MySQL would interpret as
    escape characters inside a quoted literal, so the value is passed as a
    hex blob and converted instead.
    """
    return "CONVERT(0x" + text.encode("utf-8").hex() + " USING utf8mb4)"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=10000)
    ap.add_argument("--batch", type=int, default=500)
    ap.add_argument("--flush", type=int, default=200,
                    help="number of UPDATE statements sent to the server at once")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--start-after", default="",
                    help="resume after this hex info hash")
    ap.add_argument("--until", default="",
                     help="exclusive upper bound on the hex info hash; used to "
                          "split the table into parallel shards")
    ap.add_argument("--start", default="",
                     help="inclusive lower bound on the hex info hash; used to "
                          "split the table into parallel shards")
    ap.add_argument("--resume-file", default="",
                    help="file that stores the last processed info hash, so a "
                         "shard can be restarted where it stopped")
    args = ap.parse_args()
    limit = 10 ** 9 if args.all and args.limit == 10000 else args.limit

    processed = updated = skipped = changed = 0
    after = args.start_after
    pending: list[str] = []

    if args.resume_file and not args.start_after:
        resume_path = Path(args.resume_file)
        if resume_path.exists():
            saved = resume_path.read_text(encoding="utf-8").strip()
            if saved:
                after = saved
                print(f"resuming after {after}", flush=True)

    def save_resume() -> None:
        if not args.resume_file or not after:
            return
        path = Path(args.resume_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(after, encoding="utf-8")
        tmp.replace(path)

    def flush() -> None:
        if not pending:
            return
        dhtdb.execute("".join(pending))
        pending.clear()

    while processed < limit:
        want = min(args.batch, limit - processed)
        clauses = []
        if args.start:
            clauses.append(f"info_hash >= UNHEX('{args.start}')")
        if after:
            clauses.append(f"info_hash > UNHEX('{after}')")
        if args.until:
            clauses.append(f"info_hash < UNHEX('{args.until}')")
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = dhtdb.query(SELECT_BATCH.format(where=where, limit=want))
        if not rows:
            break
        # Phase one: only the sizes travel over the wire.  The packed paths are
        # by far the largest part of the table, and a row whose sizes are
        # already in descending order is already in the wanted order, so the
        # paths of such a row never have to be fetched at all.
        need_paths: list[str] = []
        sizes_by_hash: dict[str, str] = {}
        for row in rows:
            sizes = decode(row["sizes_hex"])
            sizes_by_hash[row["info_hash"]] = sizes
            values = [int(v) for v in sizes.split(",") if v != ""]
            if len(values) > 1 and values != sorted(values, reverse=True):
                need_paths.append(row["info_hash"])
        paths_by_hash: dict[str, str] = {}
        if need_paths:
            for i in range(0, len(need_paths), 200):
                chunk = need_paths[i:i + 200]
                hashes = ", ".join(f"UNHEX('{h}')" for h in chunk)
                for row in dhtdb.query(SELECT_PATHS.format(hashes=hashes)):
                    paths_by_hash[row["info_hash"]] = decode(row["paths_hex"])
        for row in rows:
            after = row["info_hash"]
            processed += 1
            sizes = sizes_by_hash[row["info_hash"]].split(",")
            packed_paths = paths_by_hash.get(row["info_hash"])
            if packed_paths is None:
                # Already sorted by size; nothing to rewrite.
                continue
            paths = packed_paths.split("\n")
            if len(paths) != len(sizes) or not paths:
                skipped += 1
                continue
            decoded = [unescape(p) for p in paths]
            pairs = sorted(zip(decoded, sizes), key=lambda p: int(p[1]), reverse=True)
            new_paths = "\n".join(escape(p) for p, _ in pairs)
            new_sizes = ",".join(s for _, s in pairs)
            if new_paths == packed_paths and new_sizes == sizes_by_hash[row["info_hash"]]:
                continue
            changed += 1
            if args.dry_run:
                continue
            pending.append(
                "UPDATE torrent_file_lists SET paths = "
                f"{hex_literal(new_paths)}, sizes = "
                f"{hex_literal(new_sizes)} "
                f"WHERE info_hash = UNHEX('{row['info_hash']}');\n")
            updated += 1
            if len(pending) >= args.flush:
                flush()
        if processed % 5000 == 0:
            print(f"processed {processed}, updated {updated}, skipped {skipped}", flush=True)
            save_resume()
    flush()
    print(f"done: processed {processed}, changed {changed}, updated {updated}, skipped {skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
