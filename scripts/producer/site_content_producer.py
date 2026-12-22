#!/usr/bin/env python3
"""Seed the site-side content tables from the tag entities.

Design plan requirements:

* L274  the tag entity carries a slug, an English display name, and a
  localized display name; a locale without a translation falls back to the
  English original.
* L278  the homepage keyword strip is not derived from the raw tag
  frequencies: it is an audited whitelist where every keyword maps to
  exactly one slug.  That whitelist lives in `site_featured_keywords`.

Both tables are content, not derived data, so the seed lists below are
curated by hand.  Re-running the script is idempotent.

Usage:
    python3 site_content_producer.py [--dry-run]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dhtdb import execute, query  # noqa: E402

# slug -> (zh-CN display name, zh-CN short description)
LOCALIZED: dict[str, tuple[str, str]] = {
    "movie": ("电影", "以公开发行的影片为主的种子。"),
    "tv_show": ("电视剧", "单集或连载中的剧集资源。"),
    "tv_series_pack": ("剧集打包", "一次性收录整季或整部剧集的打包资源。"),
    "documentary": ("纪录片", "以真实事件与人物记录为主的影片与资料。"),
    "music": ("音乐", "专辑、单曲与现场录音资源。"),
    "lossless_audio": ("无损音频", "FLAC、APE 等无损格式的音频资源。"),
    "1080p": ("1080P", "分辨率为 1920×1080 的视频资源。"),
    "720p": ("720P", "分辨率为 1280×720 的视频资源。"),
    "4k": ("4K", "分辨率为 3840×2160 的视频资源。"),
    "h264": ("H.264", "使用 H.264 编码的视频资源。"),
    "h265": ("H.265", "使用 H.265 / HEVC 编码的视频资源。"),
    "mkv": ("MKV", "以 Matroska 容器封装的视频资源。"),
    "mp4": ("MP4", "以 MP4 容器封装的视频资源。"),
    "avi": ("AVI", "以 AVI 容器封装的视频资源。"),
    "bluray": ("蓝光原盘", "提取自蓝光原盘的影音资源。"),
    "web_dl": ("WEB-DL", "未经影碟转码的网络发行版本。"),
    "web_rip": ("WEB Rip", "从在线视频站点抓取的资源。"),
    "chinese": ("中文资源", "以中文语言制作或发行的资源。"),
    "english": ("英语资源", "以英语为主语言制作或发行的资源。"),
    "russian": ("俄语资源", "以俄语为主语言制作或发行的资源。"),
    "pdf": ("PDF", "以 PDF 格式封装的文档资源。"),
    "zip": ("ZIP 压缩包", "以 ZIP 压缩包封装的资源。"),
    "data": ("数据包", "以数据集形式分发的资源。"),
    "software": ("软件", "软件安装包与相关文档。"),
    "multi_audio": ("多音轨", "包含多个音轨版本的作品。"),
    "other": ("其他", "暂未归入既有分类的资源。"),
}

# (keyword shown on the homepage, slug it points to, position)
FEATURED: list[tuple[str, str, int]] = [
    ("电影", "movie", 1),
    ("电视剧", "tv_show", 2),
    ("剧集打包", "tv_series_pack", 3),
    ("1080P", "1080p", 4),
    ("4K", "4k", 5),
    ("蓝光原盘", "bluray", 6),
    ("H.264", "h264", 7),
    ("H.265", "h265", 8),
    ("MKV", "mkv", 9),
    ("WEB-DL", "web_dl", 10),
    ("无损音频", "lossless_audio", 11),
    ("中文资源", "chinese", 12),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    known = {r["slug"] for r in query("SELECT slug FROM tags")}

    localizations = []
    for slug, (name, desc) in LOCALIZED.items():
        if slug not in known:
            print(f"skip unknown slug: {slug}")
            continue
        localizations.append((slug, "zh-CN", name, desc))

    featured = [(kw, slug, pos) for kw, slug, pos in FEATURED if slug in known]

    if args.dry_run:
        print("localizations:", len(localizations))
        for row in localizations:
            print("  ", row)
        print("featured:", len(featured))
        for row in featured:
            print("  ", row)
        return 0

    for slug, locale, name, desc in localizations:
        execute(
            "INSERT INTO tag_localizations (tag_slug, locale, display_name, description) VALUES "
            f"('{slug}', '{locale}', '{name}', '{desc}') "
            "ON DUPLICATE KEY UPDATE display_name = VALUES(display_name), "
            "description = VALUES(description)"
        )

    for keyword, slug, position in featured:
        execute(
            "INSERT INTO site_featured_keywords (keyword, slug, locale, position, enabled) VALUES "
            f"('{keyword}', '{slug}', 'zh-CN', {position}, 1) "
            "ON DUPLICATE KEY UPDATE slug = VALUES(slug), position = VALUES(position), "
            "enabled = VALUES(enabled)"
        )

    print(f"wrote {len(localizations)} localizations, {len(featured)} featured keywords")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
