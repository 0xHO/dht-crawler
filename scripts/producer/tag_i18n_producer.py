#!/usr/bin/env python3
"""Seed localized tag names for the supported interface languages.

Design plan: the tag entity keeps a default English display name plus an
optional localized name per language, and an untranslated language falls back
to the English original (L102, L274).  Migration 00012 created
`tag_localizations` for that; this script fills it.

Languages: en, zh-CN, ru, ja, ko, fr, de (the set requested in the review).
Only the tags listed in TRANSLATIONS get a localized name; every other tag
simply has no row and the site falls back to English, which is the documented
behaviour.  Descriptions are left to the English dictionary row on `tags`.

Usage:
    python3 tag_i18n_producer.py --dry-run
    python3 tag_i18n_producer.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dhtdb import execute, query  # noqa: E402

# slug -> {locale: display name}
TRANSLATIONS: dict[str, dict[str, str]] = {
    "movie": {"en": "Movie", "zh-CN": "电影", "ru": "Фильм", "ja": "映画", "ko": "영화", "fr": "Film", "de": "Film"},
    "tv_show": {"en": "TV Show", "zh-CN": "电视剧", "ru": "Сериал", "ja": "テレビ番組", "ko": "TV 프로그램", "fr": "Série TV", "de": "Fernsehserie"},
    "tv_series_pack": {"en": "TV Series Pack", "zh-CN": "剧集打包", "ru": "Сборник сериала", "ja": "シリーズ一括", "ko": "시리즈 모음", "fr": "Pack série TV", "de": "Serienpaket"},
    "anime": {"en": "Anime", "zh-CN": "动画", "ru": "Аниме", "ja": "アニメ", "ko": "애니메이션", "fr": "Anime", "de": "Anime"},
    "music": {"en": "Music", "zh-CN": "音乐", "ru": "Музыка", "ja": "音楽", "ko": "음악", "fr": "Musique", "de": "Musik"},
    "audiobook": {"en": "Audiobook", "zh-CN": "有声书", "ru": "Аудиокнига", "ja": "オーディオブック", "ko": "오디오북", "fr": "Livre audio", "de": "Hörbuch"},
    "ebook": {"en": "E-book", "zh-CN": "电子书", "ru": "Электронная книга", "ja": "電子書", "ko": "전자책", "fr": "Livre numérique", "de": "E-Book"},
    "comic": {"en": "Comic", "zh-CN": "漫画", "ru": "Комикс", "ja": "コミック", "ko": "만화", "fr": "BD", "de": "Comic"},
    "software": {"en": "Software", "zh-CN": "软件", "ru": "Программа", "ja": "ソフトウェア", "ko": "소프트웨어", "fr": "Logiciel", "de": "Software"},
    "game": {"en": "Game", "zh-CN": "游戏", "ru": "Игра", "ja": "ゲーム", "ko": "게임", "fr": "Jeu", "de": "Spiel"},
    "images": {"en": "Images", "zh-CN": "图片", "ru": "Изображения", "ja": "画像", "ko": "이미지", "fr": "Images", "de": "Bilder"},
    "data": {"en": "Data", "zh-CN": "数据", "ru": "Данные", "ja": "データ", "ko": "데이터", "fr": "Données", "de": "Daten"},
    "other": {"en": "Other", "zh-CN": "其他", "ru": "Другое", "ja": "その他", "ko": "기타", "fr": "Autre", "de": "Andere"},
    "1080p": {"en": "1080p", "zh-CN": "1080P", "ru": "1080p", "ja": "1080p", "ko": "1080p", "fr": "1080p", "de": "1080p"},
    "720p": {"en": "720p", "zh-CN": "720P", "ru": "720p", "ja": "720p", "ko": "720p", "fr": "720p", "de": "720p"},
    "4k": {"en": "4K", "zh-CN": "4K", "ru": "4K", "ja": "4K", "ko": "4K", "fr": "4K", "de": "4K"},
    "bluray": {"en": "Blu-ray", "zh-CN": "蓝光", "ru": "Blu-ray", "ja": "ブルーレイ", "ko": "블루레이", "fr": "Blu-ray", "de": "Blu-ray"},
    "web_dl": {"en": "WEB-DL", "zh-CN": "WEB-DL", "ru": "WEB-DL", "ja": "WEB-DL", "ko": "WEB-DL", "fr": "WEB-DL", "de": "WEB-DL"},
    "h264": {"en": "H.264", "zh-CN": "H.264", "ru": "H.264", "ja": "H.264", "ko": "H.264", "fr": "H.264", "de": "H.264"},
    "h265": {"en": "H.265", "zh-CN": "H.265", "ru": "H.265", "ja": "H.265", "ko": "H.265", "fr": "H.265", "de": "H.265"},
    "mkv": {"en": "MKV", "zh-CN": "MKV", "ru": "MKV", "ja": "MKV", "ko": "MKV", "fr": "MKV", "de": "MKV"},
    "mp4": {"en": "MP4", "zh-CN": "MP4", "ru": "MP4", "ja": "MP4", "ko": "MP4", "fr": "MP4", "de": "MP4"},
    "pdf": {"en": "PDF", "zh-CN": "PDF", "ru": "PDF", "ja": "PDF", "ko": "PDF", "fr": "PDF", "de": "PDF"},
    "zip": {"en": "ZIP", "zh-CN": "ZIP 压缩包", "ru": "ZIP-архив", "ja": "ZIP アーカイブ", "ko": "ZIP 압축", "fr": "Archive ZIP", "de": "ZIP-Archiv"},
    "english": {"en": "English", "zh-CN": "英语", "ru": "Английский", "ja": "英語", "ko": "영어", "fr": "Anglais", "de": "Englisch"},
    "chinese": {"en": "Chinese", "zh-CN": "中文", "ru": "Китайский", "ja": "中国語", "ko": "중국어", "fr": "Chinois", "de": "Chinesisch"},
    "japanese": {"en": "Japanese", "zh-CN": "日语", "ru": "Японский", "ja": "日本語", "ko": "일본어", "fr": "Japonais", "de": "Japanisch"},
    "russian": {"en": "Russian", "zh-CN": "俄语", "ru": "Русский", "ja": "ロシア語", "ko": "러시아어", "fr": "Russe", "de": "Russisch"},
    "korean": {"en": "Korean", "zh-CN": "韩语", "ru": "Корейский", "ja": "韓国語", "ko": "한국어", "fr": "Coréen", "de": "Koreanisch"},
    "chinese_subtitles": {"en": "Chinese subtitles", "zh-CN": "中文字幕", "ru": "Китайские субтитры", "ja": "中国語字幕", "ko": "중국어 자막", "fr": "Sous-titres chinois", "de": "Chinesische Untertitel"},
    "english_subtitles": {"en": "English subtitles", "zh-CN": "英文字幕", "ru": "Английские субтитры", "ja": "英語字幕", "ko": "영어 자막", "fr": "Sous-titres anglais", "de": "Englische Untertitel"},
    "multi_audio": {"en": "Multi-audio", "zh-CN": "多音轨", "ru": "Несколько дорожек", "ja": "マルチ音声", "ko": "다중 오디오", "fr": "Multi-audio", "de": "Mehrsprachige Tonspur"},
    "lossless_audio": {"en": "Lossless audio", "zh-CN": "无损音频", "ru": "Lossless-аудио", "ja": "ロスレス音声", "ko": "무손실 오디오", "fr": "Audio sans perte", "de": "Verlustfreies Audio"},
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    known = {r["slug"] for r in query("SELECT slug FROM tags")}
    rows = []
    for slug, names in TRANSLATIONS.items():
        if slug not in known:
            print(f"skip unknown slug: {slug}")
            continue
        for locale, name in names.items():
            rows.append((slug, locale, name))

    print(f"rows to write: {len(rows)} ({len({r[0] for r in rows})} tags x locales)")
    if args.dry_run:
        for row in rows[:10]:
            print("  ", row)
        return 0

    for slug, locale, name in rows:
        escaped = name.replace("'", "''")
        execute(
            "INSERT INTO tag_localizations (tag_slug, locale, display_name) VALUES "
            f"('{slug}', '{locale}', '{escaped}') "
            "ON DUPLICATE KEY UPDATE display_name = VALUES(display_name)"
        )

    stat = query("SELECT locale, COUNT(*) AS n FROM tag_localizations GROUP BY locale ORDER BY n DESC;")
    print(stat)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
