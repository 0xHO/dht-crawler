"""Materialise the site category (seven-class badge) for every torrent.

The publish site renders a category badge on each card and offers a
`/category/{type}` listing.  The badge vocabulary is fixed:

    Video | Audio | Document | Application | Archive | Image | Other

`torrents.extension` is a generated column that is only populated for
single-file torrents (~35% of the table), so it cannot be used on its own.
This producer resolves the badge with the following priority:

    1. the extension of a single-file torrent (`torrents.extension`)
    2. the extension of the largest file of a multi-file torrent
       (`torrent_file_lists.paths` is stored size-descending, so the first
       path is the largest file)
    3. the media classification (`torrent_classifications.non_adult_type` /
       `medium`) as a fallback
    4. 'Other'

The whole thing runs inside MySQL: the file list is ~1.9M rows with long
packed path strings, shipping them to the client would mean gigabytes of
traffic.  The script therefore builds a small extension lookup as a derived
table and runs one UPDATE per info-hash shard, so a single statement never
locks the whole table.

Usage:
    python3 category_producer.py --all            # full table
    python3 category_producer.py --all --dry-run   # report only
    python3 category_producer.py --limit 10000    # sample
"""
from __future__ import annotations

import argparse
import time

from dhtdb import execute, query, query_rows

# --------------------------------------------------------------------------
# Extension -> category map.  Mirrors the design tile vocabulary and the
# repository's internal/model/file_type.go mapping.
# --------------------------------------------------------------------------
EXT_CATEGORY: dict[str, str] = {}


def _add(category: str, exts: str) -> None:
    for ext in exts.split():
        EXT_CATEGORY[ext] = category


_add("Video", """
    mkv mp4 avi wmv ts mpg mpeg rmvb rm mov m4v flv webm vob m2ts asf f4v divx
    ogv mts mp4v 3gp 3g2 mxf dv amv yuv
""")
_add("Audio", """
    mp3 flac aac m4a wav ape ogg oga wma alac aiff aif dsf dff m4b opus mid midi
    mka ac3 dts amr awb gsm
""")
_add("Document", """
    pdf epub mobi azw azw3 djvu fb2 djv chm cbr cbz txt doc docx xls xlsx ppt
    pptx odt ods odp rtf md markdown html htm xhtml pages numbers key epub2
""")
_add("Application", """
    exe msi apk deb rpm dmg pkg appimage app snap flatpak jar war ear bin run
    com scr vb vbs ps1 bat cmd sh iso img vhd vmdk qcow2 app bundle
""")
_add("Archive", """
    zip rar 7z tar gz bz2 xz zst tgz tbz tbz2 lz lzma cab arj z lz4 br sit
    wim swm esd pkg2 part1 rar2
""")
_add("Image", """
    jpg jpeg png gif bmp webp tif tiff svg heic heif avif ico psd ai eps raw
    cr2 nef arw dng jfif pjpeg exr
""")

# --------------------------------------------------------------------------
# Classification -> category map (fallback when no extension is usable).
# non_adult_type values: 1 anime, 2 tv_show, 3 movie, 4 music, 5 audiobook,
# 6 ebook, 7 comic, 8 software, 9 game, 10 course, 11 images, 12 data,
# 13 other.  medium values: 1 video, 2 images, 3 comic, 4 mixed.
# --------------------------------------------------------------------------
NON_ADULT_TYPE_CATEGORY: dict[int, str] = {
    1: "Video",    # anime
    2: "Video",    # tv_show
    3: "Video",    # movie
    4: "Audio",    # music
    5: "Audio",    # audiobook
    6: "Document",  # ebook
    7: "Document",  # comic
    8: "Application",  # software
    9: "Application",  # game
    10: "Other",   # course
    11: "Image",   # images
    12: "Other",   # data
    13: "Other",   # other
}

MEDIUM_CATEGORY: dict[int, str] = {
    1: "Video",    # video
    2: "Image",    # images
    3: "Document",  # comic
    4: "Other",   # mixed
}


def _ext_lookup_sql() -> str:
    """Derived table mapping a lowercase extension to a category."""
    rows = " union all ".join(
        f"select '{ext}' as ext, '{cat}' as cat"
        for ext, cat in sorted(EXT_CATEGORY.items())
    )
    return f"({rows})"


def _classification_case_sql() -> str:
    """CASE expression mapping the classification columns to a category."""
    branches = []
    for code, cat in sorted(NON_ADULT_TYPE_CATEGORY.items()):
        branches.append(f"when c.non_adult_type = {code} then '{cat}'")
    for code, cat in sorted(MEDIUM_CATEGORY.items()):
        branches.append(f"when c.medium = {code} then '{cat}'")
    return " ".join(branches)


def _update_sql(where_clause: str) -> str:
    """Build the UPDATE that materialises `torrents.category`."""
    # The extension of the largest file of a multi-file torrent.  `paths` is
    # packed with real newlines as the separator (embedded newlines inside a
    # path were escaped as a literal backslash-n), so the first segment is the
    # largest file.  Its extension is the text after the last dot.
    first_path = "substring_index(f.paths, char(10), 1)"
    multi_ext = (
        f"case when locate('.', {first_path}) > 0 "
        f"then lower(substring_index({first_path}, '.', -1)) else '' end"
    )
    single_ext = "lower(coalesce(t.extension, ''))"
    resolved_ext = f"coalesce(nullif({single_ext}, ''), nullif({multi_ext}, ''))"

    return f"""
update `torrents` t
  left join `torrent_file_lists` f on f.info_hash = t.info_hash
  left join `torrent_classifications` c on c.info_hash = t.info_hash
  left join {_ext_lookup_sql()} m on m.ext = {resolved_ext}
  set t.category = coalesce(
        m.cat,
        case {_classification_case_sql()} else null end,
        'Other')
  where {where_clause}
"""


def _stats_sql(where_clause: str) -> str:
    # No joins here on purpose: the counters only read `torrents`, and joining
    # the 1.5 GB file list just to count rows made a single shard take minutes.
    return f"""
select count(*) as total,
       sum(t.category is not null) as categorised
  from `torrents` t
 where {where_clause}
"""


def _shard_bounds(count: int) -> list[tuple[bytes, bytes]]:
    """Split the info_hash space into `count` contiguous byte ranges."""
    step = 256 // count
    bounds: list[tuple[bytes, bytes]] = []
    for i in range(count):
        start = bytes([i * step])
        end = bytes([(i + 1) * step]) if i < count - 1 else bytes([255]) + b"\xff" * 19
        bounds.append((start, end))
    return bounds


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="process the whole table")
    parser.add_argument("--limit", type=int, default=0,
                        help="process at most N rows per shard (sample mode)")
    parser.add_argument("--shards", type=int, default=8, help="number of shards")
    parser.add_argument("--start", default="",
                        help="inclusive lower bound on the hex info hash")
    parser.add_argument("--until", default="",
                        help="exclusive upper bound on the hex info hash")
    parser.add_argument("--dry-run", action="store_true", help="report only, no writes")
    parser.add_argument("--only-null", action="store_true",
                        help="touch only rows whose category is still NULL (cheap re-run)")
    args = parser.parse_args()

    if not args.all and args.limit <= 0:
        parser.error("one of --all or --limit is required")

    if args.start or args.until:
        bounds = [(bytes.fromhex(args.start) if args.start else b"",
                   bytes.fromhex(args.until) if args.until else b"\xff" * 20)]
    else:
        bounds = _shard_bounds(args.shards)

    started = time.time()
    for index, (start, end) in enumerate(bounds):
        lo = "x'" + start.hex() + "'" if start else None
        hi = "x'" + end.hex() + "'" if end else None
        if lo and hi:
            where = f"t.info_hash >= {lo} and t.info_hash < {hi}"
        elif lo:
            where = f"t.info_hash >= {lo}"
        else:
            where = f"t.info_hash < {hi}"
        if args.limit:
            # MySQL rejects LIMIT inside an IN subquery, so the sample hashes
            # are read first and passed inline.
            sample = query_rows(
                f"select hex(info_hash) from `torrents` "
                f"where info_hash >= {lo} and info_hash < {hi} "
                f"order by info_hash limit {args.limit}"
            )
            if not sample:
                print(f"shard {index}: empty, skipped")
                continue
            hashes = ", ".join("x'" + row[0] + "'" for row in sample)
            where = f"t.info_hash in ({hashes})"
        if args.only_null:
            where += " and t.category is null"

        if args.dry_run:
            rows = query(_stats_sql(where))
            print(f"shard {index}: {rows}")
            continue

        execute(_update_sql(where))
        rows = query(_stats_sql(where))
        print(
            f"shard {index} [{start.hex()[:2]}..{end.hex()[:2]}]: "
            f"categorised {rows[0]['categorised']}/{rows[0]['total']} "
            f"({time.time() - started:.0f}s)",
            flush=True,
        )

    print(f"done in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main()
