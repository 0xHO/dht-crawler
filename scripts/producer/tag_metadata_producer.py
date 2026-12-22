#!/usr/bin/env python3
"""Fill the tag entity metadata introduced by migration 00008.

The design plan asks every tag to carry a display name, an optional
localised name, aliases, a description, a status and a heat value.  The
crawler only knows the machine tag name (a normalised kebab-case slug), so
this script derives the rest:

* display_name  – the slug turned into a readable title ("4k" -> "4K",
                  "chinese-subtitles" -> "Chinese Subtitles").
* description   – a short English sentence for the well known tags.  A tag
                  without a description must not get a landing page, so the
                  description is only written where it is meaningful.
* aliases       – the spellings a user would type for the same tag.
* heat          – the tag count scaled by the number of seeds, used for the
                  "hot keywords" list on the home page.
* status        – active by default; tags that are known to be unsafe for a
                  public site are marked noindex.

Usage
-----
    python3 tag_metadata_producer.py            # write
    python3 tag_metadata_producer.py --dry-run  # report only
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dhtdb  # noqa: E402

# Tags whose description is worth publishing.  Everything else keeps a null
# description and therefore does not get a landing page.
DESCRIPTIONS: dict[str, str] = {
    "4k": "Ultra high definition video, typically 3840x2160.",
    "1080p": "Full HD video, typically 1920x1080.",
    "720p": "HD video, typically 1280x720.",
    "2160p": "4K video, an alias of the 4K tag.",
    "bluray": "Rip or image from a Blu-ray disc.",
    "web_dl": "Downloaded from a web storefront, usually without retail packaging.",
    "webrip": "Ripped from a streaming web player.",
    "hdtv": "Captured from an over-the-air television broadcast.",
    "dvd": "Rip or image from a DVD release.",
    "remux": "Losslessly remuxed from the original source.",
    "hdtvrip": "Rip from an over-the-air television broadcast.",
    "x264": "Encoded with the x264 encoder.",
    "x265": "Encoded with the x265 encoder.",
    "h264": "Encoded with the H.264 video codec.",
    "h265": "Encoded with the H.265 video codec.",
    "hevc": "High efficiency video coding, the same family as H.265.",
    "av1": "Encoded with the AV1 video codec.",
    "mkv": "Matroska container, the common release format for video.",
    "mp4": "MP4 container.",
    "avi": "Legacy AVI container.",
    "m2ts": "MPEG-2 transport stream, the native format of Blu-ray video.",
    "iso": "Disc image of an optical disc.",
    "img": "Disc image of an optical disc.",
    "pdf": "PDF document.",
    "epub": "EPUB e-book.",
    "mobi": "Mobipocket e-book.",
    "azw3": "Kindle e-book.",
    "djvu": "DjVu scanned document.",
    "zip": "ZIP archive.",
    "rar": "RAR archive.",
    "7z": "7-Zip archive.",
    "tar": "TAR archive.",
    "gz": "Gzip compressed archive.",
    "exe": "Windows executable.",
    "msi": "Windows installer package.",
    "deb": "Debian package.",
    "rpm": "Red Hat package.",
    "apk": "Android application package.",
    "iso_img": "Disc image of an optical disc.",
    "mp3": "MP3 audio file.",
    "flac": "FLAC lossless audio.",
    "aac": "AAC audio track.",
    "ogg": "Ogg container, usually Vorbis audio.",
    "wav": "Uncompressed audio.",
    "m4a": "MPEG-4 audio file.",
    "discography": "A collection of an artist's recordings.",
    "movie": "Feature film.",
    "tv_series": "A television series.",
    "tv_series_pack": "A complete season or series pack.",
    "anime": "Japanese animation.",
    "documentary": "Documentary film or series.",
    "music": "Recorded music.",
    "audiobook": "A narrated book.",
    "ebook": "An electronic book.",
    "comic": "Comic book or manga.",
    "software": "An application or program.",
    "game": "A video game.",
    "course": "Educational material.",
    "images": "A collection of images.",
    "data": "A structured data set.",
    "other": "Content that fits no other category.",
    "chinese_subtitles": "Release with Chinese subtitles.",
    "english_subtitles": "Release with English subtitles.",
    "chinese_audio": "Release with a Chinese audio track.",
    "english_audio": "Release with an English audio track.",
    "dual_audio": "Release with two audio tracks.",
    "multi_audio": "Release with more than one audio track.",
    "chinese": "Chinese language content.",
    "english": "English language content.",
    "japanese": "Japanese language content.",
    "korean": "Korean language content.",
    "russian": "Russian language content.",
    "german": "German language content.",
    "french": "French language content.",
    "spanish": "Spanish language content.",
    "sci_fi": "Science fiction.",
    "action": "Action content.",
    "comedy": "Comedy content.",
    "drama": "Drama content.",
    "horror": "Horror content.",
    "thriller": "Thriller content.",
    "romance": "Romance content.",
    "fantasy": "Fantasy content.",
    "documentary_genre": "Documentary content.",
    "game": "A video game.",
}

# Alternative spellings and hot keywords that map onto the same tag.
ALIASES: dict[str, list[str]] = {
    "4k": ["uhd", "2160p", "4kuhd"],
    "1080p": ["fhd", "fullhd"],
    "720p": ["hd"],
    "bluray": ["bd", "blu-ray", "blurayrip"],
    "web_dl": ["webdl"],
    "webrip": ["web-rip"],
    "x264": ["h.264", "avc"],
    "x265": ["h.265", "hevc"],
    "mkv": ["matroska"],
    "chinese_subtitles": ["中字", "cantonese_subtitles", "zhsub"],
    "chinese": ["中文", "mandarin", "国语"],
    "english": ["eng"],
    "japanese": ["jp", "日文"],
    "korean": ["kr", "韩文"],
    "tv_series": ["tv", "tvshow", "series"],
    "movie": ["film", "movies"],
    "music": ["audio", "专辑"],
    "ebook": ["ebooks", "e-book"],
    "comic": ["manga", "comics"],
    "software": ["app", "application"],
    "iso": ["disc", "discimage"],
    "rar": ["winrar"],
    "7z": ["7zip"],
    "zip": ["zipfile"],
}

# Tags that must never surface on a public site.
NO_INDEX = {
    "adult",
    "porn",
    "xxx",
    "erotica",
    "hentai",
    "camrip",
    "ts",
    "uncensored",
}

# Words that get a capital letter or a special spelling in the display name.
SPECIAL_NAMES: dict[str, str] = {
    "4k": "4K",
    "8k": "8K",
    "1080p": "1080p",
    "720p": "720p",
    "2160p": "2160p",
    "480p": "480p",
    "h264": "H.264",
    "h265": "H.265",
    "av1": "AV1",
    "x264": "x264",
    "x265": "x265",
    "blu_ray": "Blu-ray",
    "mkv": "MKV",
    "mp4": "MP4",
    "avi": "AVI",
    "mp3": "MP3",
    "flac": "FLAC",
    "aac": "AAC",
    "wav": "WAV",
    "ogg": "OGG",
    "m4a": "M4A",
    "pdf": "PDF",
    "epub": "EPUB",
    "mobi": "MOBI",
    "azw3": "AZW3",
    "djvu": "DJVU",
    "iso": "ISO",
    "7z": "7Z",
    "rar": "RAR",
    "zip": "ZIP",
    "exe": "EXE",
    "msi": "MSI",
    "deb": "DEB",
    "rpm": "RPM",
    "apk": "APK",
    "usb": "USB",
    "dvd": "DVD",
    "hd": "HD",
    "uhd": "UHD",
    "web_dl": "WEB-DL",
    "webrip": "WebRip",
    "hdtv": "HDTV",
    "remux": "Remux",
    "sci_fi": "Sci-Fi",
    "tv_series": "TV Series",
    "tv_series_pack": "TV Series Pack",
    "3d": "3D",
    "2d": "2D",
}

# Chinese source tags that are hidden from the public site.
BLOCKED_SUBSTRINGS = ("adult", "porn", "xxx", "hentai", "nsfw", "erotic")


def display_name(slug: str) -> str:
    if slug in SPECIAL_NAMES:
        return SPECIAL_NAMES[slug]
    words = slug.replace("_", " ").split()
    if not words:
        return slug
    out = []
    for word in words:
        if word.isdigit():
            out.append(word)
        elif len(word) <= 4 and word in {"iso", "web", "raw", "iso", "dvd"}:
            out.append(word.upper())
        else:
            out.append(word[0].upper() + word[1:])
    return " ".join(out)


def is_blocked(slug: str) -> bool:
    if slug in NO_INDEX:
        return True
    return any(part in slug for part in BLOCKED_SUBSTRINGS)


def build_rows() -> list[tuple]:
    rows = dhtdb.query("SELECT name, tag_count FROM tags ORDER BY name;")
    out = []
    for row in rows:
        slug = row["name"]
        count = int(row["tag_count"])
        blocked = is_blocked(slug)
        description = None if blocked else DESCRIPTIONS.get(slug)
        aliases = [] if blocked else ALIASES.get(slug, [])
        # Heat grows with the number of tagged seeds, with a mild bonus for
        # the very common tags so the hot list is not a pure size ranking.
        heat = int(count)
        out.append((
            slug,
            display_name(slug),
            json.dumps(aliases, ensure_ascii=False),
            description,
            "noindex" if blocked else "active",
            heat,
        ))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="fill tag entity metadata")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = build_rows()
    print(f"tags: {len(rows)}", flush=True)
    if args.dry_run:
        for row in rows[:40]:
            print(row)
        return 0

    dhtdb.execute("""
        CREATE TABLE IF NOT EXISTS stage_tag_meta (
          name varchar(191) not null,
          display_name varchar(191) null,
          aliases json null,
          description varchar(512) null,
          status enum('active','noindex') not null,
          heat int unsigned not null
        ) engine=InnoDB default charset=utf8mb4;
    """)
    dhtdb.load_tsv(
        "stage_tag_meta",
        ["name", "display_name", "aliases", "description", "status", "heat"],
        rows,
    )
    dhtdb.execute("""
        UPDATE tags t
        JOIN stage_tag_meta s ON s.name = t.name
        SET t.slug = t.name,
            t.display_name = s.display_name,
            t.aliases = s.aliases,
            t.description = s.description,
            t.status = s.status,
            t.heat = s.heat,
            t.updated_at = NOW(6);
        DROP TABLE IF EXISTS stage_tag_meta;
    """)
    stat = dhtdb.query(
        "SELECT status, COUNT(*) AS n, SUM(heat) AS heat FROM tags GROUP BY status;"
    )
    print(stat)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
