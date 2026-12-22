#!/usr/bin/env python3
"""Rewrite the guarded DDL in a goose migration into plain single statements.

The migrations use the classic MySQL idempotency guard

    set @ddl = (select if(<cond>, '<ddl>', 'do 0'));
    prepare stmt from @ddl;
    execute stmt;
    deallocate prepare stmt;

which goose cannot run: it sends one Exec per `-- +goose StatementBegin`
block and the connection has no `multiStatements`, so the three statements
after the SET are rejected.  Since goose itself guarantees that a migration
runs exactly once, the guard is not needed: this script replaces the block by
the DDL it would have executed.

Usage:
    python3 rewrite_guards.py --check migrations/*.sql
    python3 rewrite_guards.py --write migrations/*.sql
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

START = "set @ddl = (select if("
NOOP = ("do 0", "select 1")


def parse_args_list(text: str, open_paren: int) -> list[str]:
    """Split the argument list of if(...) starting at the '(' index."""
    depth = 0
    args: list[str] = []
    current: list[str] = []
    i = open_paren
    quote = None
    while i < len(text):
        ch = text[i]
        if quote:
            current.append(ch)
            if ch == "\\":
                if i + 1 < len(text):
                    current.append(text[i + 1])
                    i += 2
                    continue
            elif ch == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
                    current.append(text[i + 1])
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in "'\"":
            quote = ch
            current.append(ch)
        elif ch == "(":
            depth += 1
            if depth > 1:
                current.append(ch)
        elif ch == ")":
            depth -= 1
            if depth == 0:
                args.append("".join(current).strip())
                return args
            current.append(ch)
        elif ch == "," and depth == 1:
            args.append("".join(current).strip())
            current = []
        else:
            current.append(ch)
        i += 1
    raise ValueError("unbalanced if()")


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        inner = value[1:-1]
        return inner.replace(value[0] * 2, value[0]).replace("\\'", "'")
    return value


def convert(text: str) -> tuple[str, int]:
    out = []
    pos = 0
    converted = 0
    while True:
        start = text.find(START, pos)
        if start < 0:
            out.append(text[pos:])
            break
        out.append(text[pos:start])
        paren = text.index("(", start + len("set @ddl = (select if"))
        args = parse_args_list(text, paren)
        if len(args) != 3:
            raise ValueError(f"unexpected if() arity at {start}: {args}")
        options = [unquote(args[1]), unquote(args[2])]
        ddl = next((o for o in options if o.strip().lower() not in NOOP), options[0])
        # find the end of the SET statement: the value is one parenthesised
        # expression starting right after "set @ddl = "
        value_start = start + len("set @ddl = ")
        depth = 0
        i = value_start
        quote = None
        while i < len(text):
            ch = text[i]
            if quote:
                if ch == quote:
                    quote = None
            elif ch in "'\"":
                quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        set_end = i + 1
        if text[set_end] == ";":
            set_end += 1
        rest = text[set_end:]
        m = re.match(r"\s*prepare \w+ from @ddl;\s*execute \w+;\s*deallocate prepare \w+;", rest)
        if not m:
            raise ValueError(f"guard not followed by prepare/execute at {start}")
        out.append(ddl.rstrip().rstrip(";") + ";\n")
        pos = set_end + m.end()
        converted += 1
    return "".join(out), converted


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()

    total = 0
    for name in args.files:
        path = Path(name)
        text = path.read_text(encoding="utf-8")
        if START not in text:
            continue
        new, count = convert(text)
        total += count
        print(f"{path.name}: {count} guard(s)")
        if args.write:
            path.write_text(new, encoding="utf-8")
    print(f"total: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
