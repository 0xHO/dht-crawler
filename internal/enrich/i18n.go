package enrich

// Tag display names per interface language.  A locale that is missing
// falls back to the English name, and an unknown tag falls back to its
// slug (design plan L102/L274).
var tagI18n = map[string]map[string]string{
	"1080p":             {"de": "1080p", "en": "1080p", "fr": "1080p", "ja": "1080p", "ko": "1080p", "ru": "1080p", "zh-CN": "1080P"},
	"4k":                {"de": "4K", "en": "4K", "fr": "4K", "ja": "4K", "ko": "4K", "ru": "4K", "zh-CN": "4K"},
	"720p":              {"de": "720p", "en": "720p", "fr": "720p", "ja": "720p", "ko": "720p", "ru": "720p", "zh-CN": "720P"},
	"anime":             {"de": "Anime", "en": "Anime", "fr": "Anime", "ja": "アニメ", "ko": "애니메이션", "ru": "Аниме", "zh-CN": "动画"},
	"audiobook":         {"de": "Hörbuch", "en": "Audiobook", "fr": "Livre audio", "ja": "オーディオブック", "ko": "오디오북", "ru": "Аудиокнига", "zh-CN": "有声书"},
	"bluray":            {"de": "Blu-ray", "en": "Blu-ray", "fr": "Blu-ray", "ja": "ブルーレイ", "ko": "블루레이", "ru": "Blu-ray", "zh-CN": "蓝光"},
	"chinese":           {"de": "Chinesisch", "en": "Chinese", "fr": "Chinois", "ja": "中国語", "ko": "중국어", "ru": "Китайский", "zh-CN": "中文"},
	"chinese_subtitles": {"de": "Chinesische Untertitel", "en": "Chinese subtitles", "fr": "Sous-titres chinois", "ja": "中国語字幕", "ko": "중국어 자막", "ru": "Китайские субтитры", "zh-CN": "中文字幕"},
	"comic":             {"de": "Comic", "en": "Comic", "fr": "BD", "ja": "コミック", "ko": "만화", "ru": "Комикс", "zh-CN": "漫画"},
	"data":              {"de": "Daten", "en": "Data", "fr": "Données", "ja": "データ", "ko": "데이터", "ru": "Данные", "zh-CN": "数据"},
	"ebook":             {"de": "E-Book", "en": "E-book", "fr": "Livre numérique", "ja": "電子書", "ko": "전자책", "ru": "Электронная книга", "zh-CN": "电子书"},
	"english":           {"de": "Englisch", "en": "English", "fr": "Anglais", "ja": "英語", "ko": "영어", "ru": "Английский", "zh-CN": "英语"},
	"english_subtitles": {"de": "Englische Untertitel", "en": "English subtitles", "fr": "Sous-titres anglais", "ja": "英語字幕", "ko": "영어 자막", "ru": "Английские субтитры", "zh-CN": "英文字幕"},
	"game":              {"de": "Spiel", "en": "Game", "fr": "Jeu", "ja": "ゲーム", "ko": "게임", "ru": "Игра", "zh-CN": "游戏"},
	"h264":              {"de": "H.264", "en": "H.264", "fr": "H.264", "ja": "H.264", "ko": "H.264", "ru": "H.264", "zh-CN": "H.264"},
	"h265":              {"de": "H.265", "en": "H.265", "fr": "H.265", "ja": "H.265", "ko": "H.265", "ru": "H.265", "zh-CN": "H.265"},
	"images":            {"de": "Bilder", "en": "Images", "fr": "Images", "ja": "画像", "ko": "이미지", "ru": "Изображения", "zh-CN": "图片"},
	"japanese":          {"de": "Japanisch", "en": "Japanese", "fr": "Japonais", "ja": "日本語", "ko": "일본어", "ru": "Японский", "zh-CN": "日语"},
	"korean":            {"de": "Koreanisch", "en": "Korean", "fr": "Coréen", "ja": "韓国語", "ko": "한국어", "ru": "Корейский", "zh-CN": "韩语"},
	"lossless_audio":    {"de": "Verlustfreies Audio", "en": "Lossless audio", "fr": "Audio sans perte", "ja": "ロスレス音声", "ko": "무손실 오디오", "ru": "Lossless-аудио", "zh-CN": "无损音频"},
	"mkv":               {"de": "MKV", "en": "MKV", "fr": "MKV", "ja": "MKV", "ko": "MKV", "ru": "MKV", "zh-CN": "MKV"},
	"movie":             {"de": "Film", "en": "Movie", "fr": "Film", "ja": "映画", "ko": "영화", "ru": "Фильм", "zh-CN": "电影"},
	"mp4":               {"de": "MP4", "en": "MP4", "fr": "MP4", "ja": "MP4", "ko": "MP4", "ru": "MP4", "zh-CN": "MP4"},
	"multi_audio":       {"de": "Mehrsprachige Tonspur", "en": "Multi-audio", "fr": "Multi-audio", "ja": "マルチ音声", "ko": "다중 오디오", "ru": "Несколько дорожек", "zh-CN": "多音轨"},
	"music":             {"de": "Musik", "en": "Music", "fr": "Musique", "ja": "音楽", "ko": "음악", "ru": "Музыка", "zh-CN": "音乐"},
	"other":             {"de": "Andere", "en": "Other", "fr": "Autre", "ja": "その他", "ko": "기타", "ru": "Другое", "zh-CN": "其他"},
	"pdf":               {"de": "PDF", "en": "PDF", "fr": "PDF", "ja": "PDF", "ko": "PDF", "ru": "PDF", "zh-CN": "PDF"},
	"russian":           {"de": "Russisch", "en": "Russian", "fr": "Russe", "ja": "ロシア語", "ko": "러시아어", "ru": "Русский", "zh-CN": "俄语"},
	"software":          {"de": "Software", "en": "Software", "fr": "Logiciel", "ja": "ソフトウェア", "ko": "소프트웨어", "ru": "Программа", "zh-CN": "软件"},
	"tv_series_pack":    {"de": "Serienpaket", "en": "TV Series Pack", "fr": "Pack série TV", "ja": "シリーズ一括", "ko": "시리즈 모음", "ru": "Сборник сериала", "zh-CN": "剧集打包"},
	"tv_show":           {"de": "Fernsehserie", "en": "TV Show", "fr": "Série TV", "ja": "テレビ番組", "ko": "TV 프로그램", "ru": "Сериал", "zh-CN": "电视剧"},
	"web_dl":            {"de": "WEB-DL", "en": "WEB-DL", "fr": "WEB-DL", "ja": "WEB-DL", "ko": "WEB-DL", "ru": "WEB-DL", "zh-CN": "WEB-DL"},
	"zip":               {"de": "ZIP-Archiv", "en": "ZIP", "fr": "Archive ZIP", "ja": "ZIP アーカイブ", "ko": "ZIP 압축", "ru": "ZIP-архив", "zh-CN": "ZIP 压缩包"},
}

// Locales lists the supported interface languages, most complete first.
var Locales = []string{"en", "zh-CN", "ru", "ja", "ko", "fr", "de"}

// DisplayName returns the English display name of a tag.
func DisplayName(tag string) string {
	if names, ok := tagI18n[tag]; ok {
		if name, ok := names["en"]; ok {
			return name
		}
	}
	return tag
}

// Translations returns the localized names of a tag (locale -> name).
func Translations(tag string) map[string]string {
	return tagI18n[tag]
}

// TagGroup returns the dictionary group of a tag.
func TagGroup(tag string) string {
	if group, ok := tagGroups[tag]; ok {
		return group
	}
	return "general"
}

var tagGroups = map[string]string{
	"anime":              "content",
	"tv_show":            "content",
	"movie":              "content",
	"music":              "content",
	"audiobook":          "content",
	"ebook":              "content",
	"comic":              "content",
	"software":           "content",
	"game":               "content",
	"course":             "content",
	"images":             "content",
	"data":               "content",
	"other":              "content",
	"video":              "content",
	"mixed_media":        "content",
	"podcast":            "content",
	"english":            "language",
	"chinese":            "language",
	"japanese":           "language",
	"russian":            "language",
	"korean":             "language",
	"spanish":            "language",
	"other_language":     "language",
	"chinese_subtitles":  "language",
	"english_subtitles":  "language",
	"japanese_subtitles": "language",
	"russian_subtitles":  "language",
	"4k":                 "quality",
	"1080p":              "quality",
	"720p":               "quality",
	"sd":                 "quality",
	"lossless_audio":     "quality",
	"h264":               "tech",
	"h265":               "tech",
	"av1":                "tech",
	"hdr":                "tech",
	"mkv":                "tech",
	"mp4":                "tech",
	"avi":                "tech",
	"m2ts":               "tech",
	"mpeg_ts":            "tech",
	"mov":                "tech",
	"wmv":                "tech",
	"flv":                "tech",
	"aac":                "tech",
	"ac3":                "tech",
	"dts":                "tech",
	"truehd":             "tech",
	"opus":               "tech",
	"flac":               "tech",
	"10bit":              "tech",
	"high_fps":           "tech",
	"bluray":             "source",
	"web_dl":             "source",
	"web_rip":            "source",
	"hdtv":               "source",
	"dvd":                "source",
	"remux":              "source",
	"cam":                "source",
	"screener":           "source",
	"netflix":            "source",
	"amazon_prime":       "source",
	"disney_plus":        "source",
	"hbo_max":            "source",
	"apple_tv":           "source",
	"repack":             "release",
	"multi_audio":        "release",
	"subtitled":          "release",
	"has_year":           "general",
	"tv_series_pack":     "general",
}
