"""Shared MySQL access helpers for the crawler data producers.

The crawler database lives in the `dht-crawler-mysql` container.  We talk to it
through the `mysql` CLI (the same way `dht-classification` does) instead of a
driver, so the producers have no third-party dependency.

Bulk loading uses the server-side `LOAD DATA INFILE` path (the server runs with
`local_infile=0` and `secure_file_priv=/var/lib/mysql-files`), therefore a
local file has to be copied into the container first.
"""
from __future__ import annotations

import csv
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Iterable, Sequence

CONTAINER = os.environ.get("DHT_MYSQL_CONTAINER", "dht-crawler-mysql")
DATABASE = os.environ.get("DHT_MYSQL_DATABASE", "dhtcrawler")
REMOTE_DIR = "/var/lib/mysql-files"
ROOT_PASSWORD = os.environ.get("DHT_MYSQL_ROOT_PASSWORD", "bfae91cdfd27ee555fb555ffaccf7fa2")


def _mysql_cmd(database: bool = True) -> list[str]:
    cmd = [
        "docker", "exec", "-i", CONTAINER, "sh", "-c",
        'mysql --default-character-set=utf8mb4 -uroot -p"$MYSQL_ROOT_PASSWORD"'
        + (f" {DATABASE}" if database else "")
        + " -B --raw",
    ]
    return cmd


def query(sql: str, database: bool = True) -> list[dict[str, str]]:
    """Run a SELECT and return rows as dicts (column names as keys)."""
    out = subprocess.run(
        _mysql_cmd(database), input=sql, capture_output=True, text=True, encoding="utf-8",
        errors="replace",
    )
    if out.returncode != 0:
        raise RuntimeError(f"mysql failed: {out.stderr.strip()[:500]}")
    lines = out.stdout.splitlines()
    if not lines:
        return []
    header = lines[0].split("\t")
    return [dict(zip(header, line.split("\t"))) for line in lines[1:] if line != ""]


def query_rows(sql: str) -> list[list[str]]:
    """Run a SELECT and return rows as lists of strings."""
    out = subprocess.run(
        _mysql_cmd(), input=sql, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if out.returncode != 0:
        raise RuntimeError(f"mysql failed: {out.stderr.strip()[:500]}")
    lines = out.stdout.splitlines()
    return [line.split("\t") for line in lines[1:] if line != ""] if lines else []


def execute(sql: str) -> None:
    """Run arbitrary statements (DML/DDL)."""
    last = ""
    for attempt in range(12):
        out = subprocess.run(
            _mysql_cmd(), input=sql, capture_output=True, text=True, encoding="utf-8",
            errors="replace",
        )
        if out.returncode == 0:
            return
        last = out.stderr.strip()[:500]
        # 1213 deadlock / 1205 lock wait timeout: the statements are written so
        # that a retry is idempotent, so back off and try again.
        if "ERROR 1213" in last or "ERROR 1205" in last:
            time.sleep(min(30, 2 * (attempt + 1)))
            continue
        break
    raise RuntimeError(f"mysql failed: {last}")


def _escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\t", "\\t")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\0", "")
    )


def load_tsv(table: str, columns: Sequence[str], rows: Iterable[Sequence[str]]) -> int:
    """Bulk load rows into `table` via server-side LOAD DATA INFILE.

    `table` must be a staging table; rows are inserted verbatim.
    """
    rows = list(rows)
    if not rows:
        return 0
    fd, local_path = tempfile.mkstemp(suffix=".tsv", dir="/tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            writer = csv.writer(fh, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE,
                                escapechar="\\")
            for row in rows:
                writer.writerow([_escape(str(c)) for c in row])
        remote = f"{REMOTE_DIR}/{Path(local_path).name}"
        subprocess.run(["docker", "cp", local_path, f"{CONTAINER}:{remote}"], check=True)
        subprocess.run(
            ["docker", "exec", CONTAINER, "sh", "-c",
             f'chown mysql:mysql {remote} && chmod 644 {remote}'],
            check=True,
        )
        collist = ", ".join(f"`{c}`" for c in columns)
        sql = (
            f"LOAD DATA INFILE '{remote}' REPLACE INTO TABLE `{table}` "
            f"CHARACTER SET utf8mb4 FIELDS TERMINATED BY '\\t' ESCAPED BY '\\\\' "
            f"LINES TERMINATED BY '\\n' ({collist});"
        )
        execute(sql)
        return len(rows)
    finally:
        try:
            os.unlink(local_path)
        except OSError:
            pass
        subprocess.run(["docker", "exec", CONTAINER, "rm", "-f", f"{REMOTE_DIR}/{Path(local_path).name}"],
                       check=False, capture_output=True)
