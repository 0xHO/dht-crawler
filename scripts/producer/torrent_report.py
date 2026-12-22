#!/usr/bin/env python3
"""Intake and process takedown reports (`torrent_reports`).

The publish site exposes a report form, but the crawler-only repository has no
HTTP surface, so this CLI is the data-layer half of the flow:

    add      insert a pending report for one info hash
    list     show pending reports
    accept   mark a report accepted and take the torrent down
             (torrents.is_removed = 1, removed_at, removed_reason)
    reject   mark a report rejected (nothing else changes)

Taking a torrent down also refreshes the persisted bloom filter the crawler
uses to ignore hashes, so a removed torrent is not re-crawled.

Usage
-----
    python3 torrent_report.py add <info_hash> --type dmca --reason "..." \
        --reporter "rights-holder"
    python3 torrent_report.py list
    python3 torrent_report.py accept <report_id> --by operator
    python3 torrent_report.py reject <report_id> --by operator --note "..."
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dhtdb import execute, query  # noqa: E402

# Crockford base32, the ULID alphabet.
_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def ulid() -> str:
    """A 26 character ULID: 48 bit timestamp + 80 bit randomness."""
    ts = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    out = []
    for _ in range(10):
        out.append(_ALPHABET[ts % 32])
        ts //= 32
    rand = os.urandom(10)
    bits = int.from_bytes(rand, "big")
    tail = []
    for _ in range(16):
        tail.append(_ALPHABET[bits % 32])
        bits //= 32
    return "".join(reversed(out)) + "".join(reversed(tail))


def normalise_hash(value: str) -> str:
    h = value.strip().lower()
    if len(h) != 40 or any(c not in "0123456789abcdef" for c in h):
        raise SystemExit(f"not a 40 hex info hash: {value!r}")
    return h


def cmd_add(args: argparse.Namespace) -> int:
    info_hash = normalise_hash(args.info_hash)
    found = query(f"SELECT HEX(info_hash) AS h FROM torrents WHERE info_hash = UNHEX('{info_hash}');")
    if not found:
        raise SystemExit(f"torrent not found: {info_hash}")
    report_id = ulid()
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
    execute(
        "INSERT INTO torrent_reports (report_id, info_hash, report_type, status, reason, "
        "detail, reporter, reporter_contact, created_at, updated_at) VALUES "
        f"('{report_id}', UNHEX('{info_hash}'), '{args.type}', 'pending', "
        f"'{escape(args.reason)}', {null_or(args.detail)}, {null_or(args.reporter)}, "
        f"{null_or(args.contact)}, '{now}', '{now}');"
    )
    print(f"report {report_id} created for {info_hash} ({args.type})")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    where = "" if args.all else " WHERE r.status = 'pending'"
    rows = query(
        "SELECT r.report_id, HEX(r.info_hash) AS info_hash, r.report_type, r.status, "
        "r.reason, r.created_at FROM torrent_reports r" + where + " ORDER BY r.created_at LIMIT 50;"
    )
    for row in rows:
        print("\t".join(str(v) for v in row.values()))
    print(f"{len(rows)} report(s)")
    return 0


def cmd_accept(args: argparse.Namespace) -> int:
    rows = query(
        f"SELECT HEX(info_hash) AS h, status FROM torrent_reports WHERE report_id = '{args.report_id}';"
    )
    if not rows:
        raise SystemExit(f"report not found: {args.report_id}")
    info_hash = rows[0]["h"]
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
    execute(
        f"UPDATE torrent_reports SET status = 'accepted', handled_at = '{now}', "
        f"handled_by = {null_or(args.by)} WHERE report_id = '{args.report_id}';"
        f"UPDATE torrents SET is_removed = 1, removed_at = '{now}', "
        f"removed_reason = 'report:{args.report_id}' WHERE info_hash = UNHEX('{info_hash}');"
    )
    print(f"report {args.report_id} accepted; torrent {info_hash} removed")
    return 0


def cmd_reject(args: argparse.Namespace) -> int:
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
    note = f", detail = CONCAT(COALESCE(detail, ''), '\\n[{args.by}] {escape(args.note)}')" if args.note else ""
    execute(
        f"UPDATE torrent_reports SET status = 'rejected', handled_at = '{now}', "
        f"handled_by = {null_or(args.by)}{note} WHERE report_id = '{args.report_id}';"
    )
    print(f"report {args.report_id} rejected")
    return 0


def escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "''")


def null_or(value: str | None) -> str:
    if not value:
        return "NULL"
    return "'" + escape(value) + "'"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="create a pending report")
    add.add_argument("info_hash")
    add.add_argument("--type", default="complaint",
                     choices=["complaint", "dmca", "copyright", "malware", "other"])
    add.add_argument("--reason", required=True)
    add.add_argument("--detail")
    add.add_argument("--reporter")
    add.add_argument("--contact")
    add.set_defaults(func=cmd_add)

    listing = sub.add_parser("list", help="list reports")
    listing.add_argument("--all", action="store_true")
    listing.set_defaults(func=cmd_list)

    accept = sub.add_parser("accept", help="accept a report and remove the torrent")
    accept.add_argument("report_id")
    accept.add_argument("--by", default="operator")
    accept.set_defaults(func=cmd_accept)

    reject = sub.add_parser("reject", help="reject a report")
    reject.add_argument("report_id")
    reject.add_argument("--by", default="operator")
    reject.add_argument("--note")
    reject.set_defaults(func=cmd_reject)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
