package enrich

import "strings"

// Tag display names per interface language.  A locale that is missing
// falls back to the English name, and an unknown tag falls back to a
// prettified slug (design plan L102/L274).
//
// The table is generated from the tag_localizations rows so the ingest path
// translates every tag the crawler can produce today.
var tagI18n = map[string]map[string]string{
	"1080p": {
		"en":    "1080p",
		"zh-CN": "1080P",
		"ru":    "1080p",
		"ja":    "1080p",
		"ko":    "1080p",
		"fr":    "1080p",
		"de":    "1080p",
	},
	"10bit": {
		"zh-CN": "10bit",
		"ru":    "10bit",
		"ja":    "10bit",
		"ko":    "10bit",
		"fr":    "10bit",
		"de":    "10bit",
	},
	"1978": {
		"zh-CN": "1978",
		"ru":    "1978",
		"ja":    "1978",
		"ko":    "1978",
		"fr":    "1978",
		"de":    "1978",
	},
	"1993": {
		"zh-CN": "1993",
		"ru":    "1993",
		"ja":    "1993",
		"ko":    "1993",
		"fr":    "1993",
		"de":    "1993",
	},
	"2005": {
		"zh-CN": "2005",
		"ru":    "2005",
		"ja":    "2005",
		"ko":    "2005",
		"fr":    "2005",
		"de":    "2005",
	},
	"2010": {
		"zh-CN": "2010",
		"ru":    "2010",
		"ja":    "2010",
		"ko":    "2010",
		"fr":    "2010",
		"de":    "2010",
	},
	"2012": {
		"zh-CN": "2012",
		"ru":    "2012",
		"ja":    "2012",
		"ko":    "2012",
		"fr":    "2012",
		"de":    "2012",
	},
	"2015": {
		"zh-CN": "2015",
		"ru":    "2015",
		"ja":    "2015",
		"ko":    "2015",
		"fr":    "2015",
		"de":    "2015",
	},
	"2026": {
		"zh-CN": "2026",
		"ru":    "2026",
		"ja":    "2026",
		"ko":    "2026",
		"fr":    "2026",
		"de":    "2026",
	},
	"2027": {
		"zh-CN": "2027",
		"ru":    "2027",
		"ja":    "2027",
		"ko":    "2027",
		"fr":    "2027",
		"de":    "2027",
	},
	"3d-model": {
		"zh-CN": "3D模型",      //nolint:gosmopolitan // localized name
		"ru":    "3D-модель", //nolint:gosmopolitan // localized name
		"ja":    "3Dモデル",     //nolint:gosmopolitan // localized name
		"ko":    "3D 모델",     //nolint:gosmopolitan // localized name
		"fr":    "Modèle 3D", //nolint:gosmopolitan // localized name
		"de":    "3D-Modell",
	},
	"4k": {
		"en":    "4K",
		"zh-CN": "4K",
		"ru":    "4K",
		"ja":    "4K",
		"ko":    "4K",
		"fr":    "4K",
		"de":    "4K",
	},
	"5.1": {
		"zh-CN": "5.1",
		"ru":    "5.1",
		"ja":    "5.1",
		"ko":    "5.1",
		"fr":    "5.1",
		"de":    "5.1",
	},
	"720p": {
		"en":    "720p",
		"zh-CN": "720P",
		"ru":    "720p",
		"ja":    "720p",
		"ko":    "720p",
		"fr":    "720p",
		"de":    "720p",
	},
	"7z": {
		"zh-CN": "7Z",
		"ru":    "7Z",
		"ja":    "7Z",
		"ko":    "7Z",
		"fr":    "7Z",
		"de":    "7Z",
	},
	"aac": {
		"zh-CN": "AAC",
		"ru":    "AAC",
		"ja":    "AAC",
		"ko":    "AAC",
		"fr":    "AAC",
		"de":    "AAC",
	},
	"ac3": {
		"zh-CN": "AC3",
		"ru":    "AC3",
		"ja":    "AC3",
		"ko":    "AC3",
		"fr":    "AC3",
		"de":    "AC3",
	},
	"action": {
		"zh-CN": "动作",     //nolint:gosmopolitan // localized name
		"ru":    "Боевик", //nolint:gosmopolitan // localized name
		"ja":    "アクション",  //nolint:gosmopolitan // localized name
		"ko":    "액션",     //nolint:gosmopolitan // localized name
		"fr":    "Action",
		"de":    "Action",
	},
	"adult": {
		"zh-CN": "成人",       //nolint:gosmopolitan // localized name
		"ru":    "Взрослое", //nolint:gosmopolitan // localized name
		"ja":    "成人",       //nolint:gosmopolitan // localized name
		"ko":    "성인",       //nolint:gosmopolitan // localized name
		"fr":    "Adulte",
		"de":    "Erwachsene",
	},
	"adventure": {
		"zh-CN": "冒险",          //nolint:gosmopolitan // localized name
		"ru":    "Приключения", //nolint:gosmopolitan // localized name
		"ja":    "冒険",          //nolint:gosmopolitan // localized name
		"ko":    "모험",          //nolint:gosmopolitan // localized name
		"fr":    "Aventure",
		"de":    "Abenteuer",
	},
	"album": {
		"zh-CN": "专辑",     //nolint:gosmopolitan // localized name
		"ru":    "Альбом", //nolint:gosmopolitan // localized name
		"ja":    "アルバム",   //nolint:gosmopolitan // localized name
		"ko":    "앨범",     //nolint:gosmopolitan // localized name
		"fr":    "Album",
		"de":    "Album",
	},
	"amazon_prime": {
		"zh-CN": "亚马逊Prime", //nolint:gosmopolitan // localized name
		"ru":    "Amazon Prime",
		"ja":    "Amazon Prime",
		"ko":    "Amazon Prime",
		"fr":    "Amazon Prime",
		"de":    "Amazon Prime",
	},
	"animation": {
		"zh-CN": "动画",       //nolint:gosmopolitan // localized name
		"ru":    "Анимация", //nolint:gosmopolitan // localized name
		"ja":    "アニメ",      //nolint:gosmopolitan // localized name
		"ko":    "애니메이션",    //nolint:gosmopolitan // localized name
		"fr":    "Animation",
		"de":    "Animation",
	},
	"anime": {
		"en":    "Anime",
		"zh-CN": "动画",    //nolint:gosmopolitan // localized name
		"ru":    "Аниме", //nolint:gosmopolitan // localized name
		"ja":    "アニメ",   //nolint:gosmopolitan // localized name
		"ko":    "애니메이션", //nolint:gosmopolitan // localized name
		"fr":    "Anime",
		"de":    "Anime",
	},
	"apk": {
		"zh-CN": "APK",
		"ru":    "APK",
		"ja":    "APK",
		"ko":    "APK",
		"fr":    "APK",
		"de":    "APK",
	},
	"apple_tv": {
		"zh-CN": "Apple TV",
		"ru":    "Apple TV",
		"ja":    "Apple TV",
		"ko":    "Apple TV",
		"fr":    "Apple TV",
		"de":    "Apple TV",
	},
	"audiobook": {
		"en":    "Audiobook",
		"zh-CN": "有声书",        //nolint:gosmopolitan // localized name
		"ru":    "Аудиокнига", //nolint:gosmopolitan // localized name
		"ja":    "オーディオブック",   //nolint:gosmopolitan // localized name
		"ko":    "오디오북",       //nolint:gosmopolitan // localized name
		"fr":    "Livre audio",
		"de":    "Hörbuch", //nolint:gosmopolitan // localized name
	},
	"av1": {
		"zh-CN": "AV1",
		"ru":    "AV1",
		"ja":    "AV1",
		"ko":    "AV1",
		"fr":    "AV1",
		"de":    "AV1",
	},
	"avi": {
		"zh-CN": "AVI",
		"ru":    "AVI",
		"ja":    "AVI",
		"ko":    "AVI",
		"fr":    "AVI",
		"de":    "AVI",
	},
	"azw3": {
		"zh-CN": "AZW3",
		"ru":    "AZW3",
		"ja":    "AZW3",
		"ko":    "AZW3",
		"fr":    "AZW3",
		"de":    "AZW3",
	},
	"bluray": {
		"en":    "Blu-ray",
		"zh-CN": "蓝光", //nolint:gosmopolitan // localized name
		"ru":    "Blu-ray",
		"ja":    "ブルーレイ", //nolint:gosmopolitan // localized name
		"ko":    "블루레이",  //nolint:gosmopolitan // localized name
		"fr":    "Blu-ray",
		"de":    "Blu-ray",
	},
	"cam": {
		"zh-CN": "枪版",   //nolint:gosmopolitan // localized name
		"ru":    "Кам",  //nolint:gosmopolitan // localized name
		"ja":    "カメラ版", //nolint:gosmopolitan // localized name
		"ko":    "캠",    //nolint:gosmopolitan // localized name
		"fr":    "Cam",
		"de":    "Cam",
	},
	"chinese": {
		"en":    "Chinese",
		"zh-CN": "中文",        //nolint:gosmopolitan // localized name
		"ru":    "Китайский", //nolint:gosmopolitan // localized name
		"ja":    "中国語",       //nolint:gosmopolitan // localized name
		"ko":    "중국어",       //nolint:gosmopolitan // localized name
		"fr":    "Chinois",
		"de":    "Chinesisch",
	},
	"chinese_subtitles": {
		"en":    "Chinese subtitles",
		"zh-CN": "中文字幕",               //nolint:gosmopolitan // localized name
		"ru":    "Китайские субтитры", //nolint:gosmopolitan // localized name
		"ja":    "中国語字幕",              //nolint:gosmopolitan // localized name
		"ko":    "중국어 자막",             //nolint:gosmopolitan // localized name
		"fr":    "Sous-titres chinois",
		"de":    "Chinesische Untertitel",
	},
	"comedy": {
		"zh-CN": "喜剧",      //nolint:gosmopolitan // localized name
		"ru":    "Комедия", //nolint:gosmopolitan // localized name
		"ja":    "コメディ",    //nolint:gosmopolitan // localized name
		"ko":    "코미디",     //nolint:gosmopolitan // localized name
		"fr":    "Comédie", //nolint:gosmopolitan // localized name
		"de":    "Komödie", //nolint:gosmopolitan // localized name
	},
	"comic": {
		"en":    "Comic",
		"zh-CN": "漫画",     //nolint:gosmopolitan // localized name
		"ru":    "Комикс", //nolint:gosmopolitan // localized name
		"ja":    "コミック",   //nolint:gosmopolitan // localized name
		"ko":    "만화",     //nolint:gosmopolitan // localized name
		"fr":    "BD",
		"de":    "Comic",
	},
	"comic_archive": {
		"zh-CN": "漫画存档",           //nolint:gosmopolitan // localized name
		"ru":    "Архив комиксов", //nolint:gosmopolitan // localized name
		"ja":    "コミックアーカイブ",      //nolint:gosmopolitan // localized name
		"ko":    "만화 아카이브",        //nolint:gosmopolitan // localized name
		"fr":    "Archive de BD",
		"de":    "Comic-Archiv",
	},
	"compilation": {
		"zh-CN": "合集",       //nolint:gosmopolitan // localized name
		"ru":    "Сборник",  //nolint:gosmopolitan // localized name
		"ja":    "コンピレーション", //nolint:gosmopolitan // localized name
		"ko":    "컴필레이션",    //nolint:gosmopolitan // localized name
		"fr":    "Compilation",
		"de":    "Kompilation",
	},
	"course": {
		"zh-CN": "课程",   //nolint:gosmopolitan // localized name
		"ru":    "Курс", //nolint:gosmopolitan // localized name
		"ja":    "講座",   //nolint:gosmopolitan // localized name
		"ko":    "강좌",   //nolint:gosmopolitan // localized name
		"fr":    "Cours",
		"de":    "Kurs",
	},
	"data": {
		"en":    "Data",
		"zh-CN": "数据",      //nolint:gosmopolitan // localized name
		"ru":    "Данные",  //nolint:gosmopolitan // localized name
		"ja":    "データ",     //nolint:gosmopolitan // localized name
		"ko":    "데이터",     //nolint:gosmopolitan // localized name
		"fr":    "Données", //nolint:gosmopolitan // localized name
		"de":    "Daten",
	},
	"disc_image": {
		"zh-CN": "镜像",          //nolint:gosmopolitan // localized name
		"ru":    "Образ диска", //nolint:gosmopolitan // localized name
		"ja":    "ディスクイメージ",    //nolint:gosmopolitan // localized name
		"ko":    "디스크 이미지",     //nolint:gosmopolitan // localized name
		"fr":    "Image disque",
		"de":    "Disc-Image",
	},
	"disk_image": {
		"zh-CN": "磁盘镜像",        //nolint:gosmopolitan // localized name
		"ru":    "Образ диска", //nolint:gosmopolitan // localized name
		"ja":    "ディスクイメージ",    //nolint:gosmopolitan // localized name
		"ko":    "디스크 이미지",     //nolint:gosmopolitan // localized name
		"fr":    "Image disque",
		"de":    "Disk-Image",
	},
	"disney_plus": {
		"zh-CN": "Disney+",
		"ru":    "Disney+",
		"ja":    "Disney+",
		"ko":    "Disney+",
		"fr":    "Disney+",
		"de":    "Disney+",
	},
	"djvu": {
		"zh-CN": "DJVU",
		"ru":    "DJVU",
		"ja":    "DJVU",
		"ko":    "DJVU",
		"fr":    "DJVU",
		"de":    "DJVU",
	},
	"drama": {
		"zh-CN": "剧情",    //nolint:gosmopolitan // localized name
		"ru":    "Драма", //nolint:gosmopolitan // localized name
		"ja":    "ドラマ",   //nolint:gosmopolitan // localized name
		"ko":    "드라마",   //nolint:gosmopolitan // localized name
		"fr":    "Drame",
		"de":    "Drama",
	},
	"dts": {
		"zh-CN": "DTS",
		"ru":    "DTS",
		"ja":    "DTS",
		"ko":    "DTS",
		"fr":    "DTS",
		"de":    "DTS",
	},
	"dvd": {
		"zh-CN": "DVD",
		"ru":    "DVD",
		"ja":    "DVD",
		"ko":    "DVD",
		"fr":    "DVD",
		"de":    "DVD",
	},
	"dvd-5": {
		"zh-CN": "DVD-5",
		"ru":    "DVD-5",
		"ja":    "DVD-5",
		"ko":    "DVD-5",
		"fr":    "DVD-5",
		"de":    "DVD-5",
	},
	"ebook": {
		"en":    "E-book",
		"zh-CN": "电子书",               //nolint:gosmopolitan // localized name
		"ru":    "Электронная книга", //nolint:gosmopolitan // localized name
		"ja":    "電子書",               //nolint:gosmopolitan // localized name
		"ko":    "전자책",               //nolint:gosmopolitan // localized name
		"fr":    "Livre numérique",   //nolint:gosmopolitan // localized name
		"de":    "E-Book",
	},
	"electronic": {
		"zh-CN": "电子",           //nolint:gosmopolitan // localized name
		"ru":    "Электронная",  //nolint:gosmopolitan // localized name
		"ja":    "エレクトロニカ",      //nolint:gosmopolitan // localized name
		"ko":    "일렉트로닉",        //nolint:gosmopolitan // localized name
		"fr":    "Électronique", //nolint:gosmopolitan // localized name
		"de":    "Elektronik",
	},
	"english": {
		"en":    "English",
		"zh-CN": "英语",         //nolint:gosmopolitan // localized name
		"ru":    "Английский", //nolint:gosmopolitan // localized name
		"ja":    "英語",         //nolint:gosmopolitan // localized name
		"ko":    "영어",         //nolint:gosmopolitan // localized name
		"fr":    "Anglais",
		"de":    "Englisch",
	},
	"english_subtitles": {
		"en":    "English subtitles",
		"zh-CN": "英文字幕",                //nolint:gosmopolitan // localized name
		"ru":    "Английские субтитры", //nolint:gosmopolitan // localized name
		"ja":    "英語字幕",                //nolint:gosmopolitan // localized name
		"ko":    "영어 자막",               //nolint:gosmopolitan // localized name
		"fr":    "Sous-titres anglais",
		"de":    "Englische Untertitel",
	},
	"epub": {
		"zh-CN": "EPUB",
		"ru":    "EPUB",
		"ja":    "EPUB",
		"ko":    "EPUB",
		"fr":    "EPUB",
		"de":    "EPUB",
	},
	"executable": {
		"zh-CN": "可执行文件",            //nolint:gosmopolitan // localized name
		"ru":    "Исполняемый файл", //nolint:gosmopolitan // localized name
		"ja":    "実行可能ファイル",         //nolint:gosmopolitan // localized name
		"ko":    "실행 파일",            //nolint:gosmopolitan // localized name
		"fr":    "Exécutable",       //nolint:gosmopolitan // localized name
		"de":    "Ausführbar",       //nolint:gosmopolitan // localized name
	},
	"family": {
		"zh-CN": "家庭",       //nolint:gosmopolitan // localized name
		"ru":    "Семейное", //nolint:gosmopolitan // localized name
		"ja":    "ファミリー",    //nolint:gosmopolitan // localized name
		"ko":    "가족",       //nolint:gosmopolitan // localized name
		"fr":    "Famille",
		"de":    "Familie",
	},
	"fantasy": {
		"zh-CN": "奇幻",      //nolint:gosmopolitan // localized name
		"ru":    "Фэнтези", //nolint:gosmopolitan // localized name
		"ja":    "ファンタジー",  //nolint:gosmopolitan // localized name
		"ko":    "판타지",     //nolint:gosmopolitan // localized name
		"fr":    "Fantasy",
		"de":    "Fantasy",
	},
	"flac": {
		"zh-CN": "FLAC",
		"ru":    "FLAC",
		"ja":    "FLAC",
		"ko":    "FLAC",
		"fr":    "FLAC",
		"de":    "FLAC",
	},
	"flv": {
		"zh-CN": "FLV",
		"ru":    "FLV",
		"ja":    "FLV",
		"ko":    "FLV",
		"fr":    "FLV",
		"de":    "FLV",
	},
	"folk": {
		"zh-CN": "民谣",   //nolint:gosmopolitan // localized name
		"ru":    "Фолк", //nolint:gosmopolitan // localized name
		"ja":    "フォーク", //nolint:gosmopolitan // localized name
		"ko":    "포크",   //nolint:gosmopolitan // localized name
		"fr":    "Folk",
		"de":    "Folk",
	},
	"full_disc": {
		"zh-CN": "完整光盘",        //nolint:gosmopolitan // localized name
		"ru":    "Полный диск", //nolint:gosmopolitan // localized name
		"ja":    "フルディスク",      //nolint:gosmopolitan // localized name
		"ko":    "풀 디스크",       //nolint:gosmopolitan // localized name
		"fr":    "Disque complet",
		"de":    "Vollständige Disc", //nolint:gosmopolitan // localized name
	},
	"game": {
		"en":    "Game",
		"zh-CN": "游戏",   //nolint:gosmopolitan // localized name
		"ru":    "Игра", //nolint:gosmopolitan // localized name
		"ja":    "ゲーム",  //nolint:gosmopolitan // localized name
		"ko":    "게임",   //nolint:gosmopolitan // localized name
		"fr":    "Jeu",
		"de":    "Spiel",
	},
	"h264": {
		"en":    "H.264",
		"zh-CN": "H.264",
		"ru":    "H.264",
		"ja":    "H.264",
		"ko":    "H.264",
		"fr":    "H.264",
		"de":    "H.264",
	},
	"h265": {
		"en":    "H.265",
		"zh-CN": "H.265",
		"ru":    "H.265",
		"ja":    "H.265",
		"ko":    "H.265",
		"fr":    "H.265",
		"de":    "H.265",
	},
	"has_year": {
		"zh-CN": "有年份",         //nolint:gosmopolitan // localized name
		"ru":    "Есть год",    //nolint:gosmopolitan // localized name
		"ja":    "年あり",         //nolint:gosmopolitan // localized name
		"ko":    "연도 있음",       //nolint:gosmopolitan // localized name
		"fr":    "A une année", //nolint:gosmopolitan // localized name
		"de":    "Hat Jahr",
	},
	"hbo_max": {
		"zh-CN": "HBO Max",
		"ru":    "HBO Max",
		"ja":    "HBO Max",
		"ko":    "HBO Max",
		"fr":    "HBO Max",
		"de":    "HBO Max",
	},
	"hd": {
		"zh-CN": "高清", //nolint:gosmopolitan // localized name
		"ru":    "HD",
		"ja":    "HD",
		"ko":    "HD",
		"fr":    "HD",
		"de":    "HD",
	},
	"hdr": {
		"zh-CN": "HDR",
		"ru":    "HDR",
		"ja":    "HDR",
		"ko":    "HDR",
		"fr":    "HDR",
		"de":    "HDR",
	},
	"hdtv": {
		"zh-CN": "高清电视", //nolint:gosmopolitan // localized name
		"ru":    "HDTV",
		"ja":    "HDTV",
		"ko":    "HDTV",
		"fr":    "HDTV",
		"de":    "HDTV",
	},
	"high_fps": {
		"zh-CN": "高帧率",         //nolint:gosmopolitan // localized name
		"ru":    "Высокий FPS", //nolint:gosmopolitan // localized name
		"ja":    "高フレームレート",    //nolint:gosmopolitan // localized name
		"ko":    "고 프레임",       //nolint:gosmopolitan // localized name
		"fr":    "FPS élevé",   //nolint:gosmopolitan // localized name
		"de":    "Hohe FPS",
	},
	"history": {
		"zh-CN": "历史",      //nolint:gosmopolitan // localized name
		"ru":    "История", //nolint:gosmopolitan // localized name
		"ja":    "歴史",      //nolint:gosmopolitan // localized name
		"ko":    "역사",      //nolint:gosmopolitan // localized name
		"fr":    "Histoire",
		"de":    "Geschichte",
	},
	"horror": {
		"zh-CN": "恐怖",    //nolint:gosmopolitan // localized name
		"ru":    "Ужасы", //nolint:gosmopolitan // localized name
		"ja":    "ホラー",   //nolint:gosmopolitan // localized name
		"ko":    "호러",    //nolint:gosmopolitan // localized name
		"fr":    "Horreur",
		"de":    "Horror",
	},
	"images": {
		"en":    "Images",
		"zh-CN": "图片",          //nolint:gosmopolitan // localized name
		"ru":    "Изображения", //nolint:gosmopolitan // localized name
		"ja":    "画像",          //nolint:gosmopolitan // localized name
		"ko":    "이미지",         //nolint:gosmopolitan // localized name
		"fr":    "Images",
		"de":    "Bilder",
	},
	"installer": {
		"zh-CN": "安装程序",       //nolint:gosmopolitan // localized name
		"ru":    "Установщик", //nolint:gosmopolitan // localized name
		"ja":    "インストーラー",    //nolint:gosmopolitan // localized name
		"ko":    "설치 프로그램",    //nolint:gosmopolitan // localized name
		"fr":    "Installeur",
		"de":    "Installer",
	},
	"italian": {
		"zh-CN": "意大利语",        //nolint:gosmopolitan // localized name
		"ru":    "Итальянский", //nolint:gosmopolitan // localized name
		"ja":    "イタリア語",       //nolint:gosmopolitan // localized name
		"ko":    "이탈리아어",       //nolint:gosmopolitan // localized name
		"fr":    "Italien",
		"de":    "Italienisch",
	},
	"japanese": {
		"en":    "Japanese",
		"zh-CN": "日语",       //nolint:gosmopolitan // localized name
		"ru":    "Японский", //nolint:gosmopolitan // localized name
		"ja":    "日本語",      //nolint:gosmopolitan // localized name
		"ko":    "일본어",      //nolint:gosmopolitan // localized name
		"fr":    "Japonais",
		"de":    "Japanisch",
	},
	"japanese_subtitles": {
		"zh-CN": "日文字幕",              //nolint:gosmopolitan // localized name
		"ru":    "Японские субтитры", //nolint:gosmopolitan // localized name
		"ja":    "日本語字幕",             //nolint:gosmopolitan // localized name
		"ko":    "일본어 자막",            //nolint:gosmopolitan // localized name
		"fr":    "Sous-titres japonais",
		"de":    "Japanische Untertitel",
	},
	"korean": {
		"en":    "Korean",
		"zh-CN": "韩语",        //nolint:gosmopolitan // localized name
		"ru":    "Корейский", //nolint:gosmopolitan // localized name
		"ja":    "韓国語",       //nolint:gosmopolitan // localized name
		"ko":    "한국어",       //nolint:gosmopolitan // localized name
		"fr":    "Coréen",    //nolint:gosmopolitan // localized name
		"de":    "Koreanisch",
	},
	"lossless_audio": {
		"en":    "Lossless audio",
		"zh-CN": "无损音频",           //nolint:gosmopolitan // localized name
		"ru":    "Lossless-аудио", //nolint:gosmopolitan // localized name
		"ja":    "ロスレス音声",         //nolint:gosmopolitan // localized name
		"ko":    "무손실 오디오",        //nolint:gosmopolitan // localized name
		"fr":    "Audio sans perte",
		"de":    "Verlustfreies Audio",
	},
	"m2ts": {
		"zh-CN": "M2TS",
		"ru":    "M2TS",
		"ja":    "M2TS",
		"ko":    "M2TS",
		"fr":    "M2TS",
		"de":    "M2TS",
	},
	"mixed_media": {
		"zh-CN": "混合媒体",            //nolint:gosmopolitan // localized name
		"ru":    "Смешанные медиа", //nolint:gosmopolitan // localized name
		"ja":    "混合メディア",          //nolint:gosmopolitan // localized name
		"ko":    "혼합 미디어",          //nolint:gosmopolitan // localized name
		"fr":    "Médias mixtes",   //nolint:gosmopolitan // localized name
		"de":    "Gemischte Medien",
	},
	"mkv": {
		"en":    "MKV",
		"zh-CN": "MKV",
		"ru":    "MKV",
		"ja":    "MKV",
		"ko":    "MKV",
		"fr":    "MKV",
		"de":    "MKV",
	},
	"mobi": {
		"zh-CN": "MOBI",
		"ru":    "MOBI",
		"ja":    "MOBI",
		"ko":    "MOBI",
		"fr":    "MOBI",
		"de":    "MOBI",
	},
	"mov": {
		"zh-CN": "MOV",
		"ru":    "MOV",
		"ja":    "MOV",
		"ko":    "MOV",
		"fr":    "MOV",
		"de":    "MOV",
	},
	"movie": {
		"en":    "Movie",
		"zh-CN": "电影",    //nolint:gosmopolitan // localized name
		"ru":    "Фильм", //nolint:gosmopolitan // localized name
		"ja":    "映画",    //nolint:gosmopolitan // localized name
		"ko":    "영화",    //nolint:gosmopolitan // localized name
		"fr":    "Film",
		"de":    "Film",
	},
	"mp4": {
		"en":    "MP4",
		"zh-CN": "MP4",
		"ru":    "MP4",
		"ja":    "MP4",
		"ko":    "MP4",
		"fr":    "MP4",
		"de":    "MP4",
	},
	"mpeg_ts": {
		"zh-CN": "MPEG TS",
		"ru":    "MPEG TS",
		"ja":    "MPEG TS",
		"ko":    "MPEG TS",
		"fr":    "MPEG TS",
		"de":    "MPEG TS",
	},
	"multi_audio": {
		"en":    "Multi-audio",
		"zh-CN": "多音轨",               //nolint:gosmopolitan // localized name
		"ru":    "Несколько дорожек", //nolint:gosmopolitan // localized name
		"ja":    "マルチ音声",             //nolint:gosmopolitan // localized name
		"ko":    "다중 오디오",            //nolint:gosmopolitan // localized name
		"fr":    "Multi-audio",
		"de":    "Mehrsprachige Tonspur",
	},
	"music": {
		"en":    "Music",
		"zh-CN": "音乐",     //nolint:gosmopolitan // localized name
		"ru":    "Музыка", //nolint:gosmopolitan // localized name
		"ja":    "音楽",     //nolint:gosmopolitan // localized name
		"ko":    "음악",     //nolint:gosmopolitan // localized name
		"fr":    "Musique",
		"de":    "Musik",
	},
	"netflix": {
		"zh-CN": "Netflix",
		"ru":    "Netflix",
		"ja":    "Netflix",
		"ko":    "Netflix",
		"fr":    "Netflix",
		"de":    "Netflix",
	},
	"opus": {
		"zh-CN": "Opus",
		"ru":    "Opus",
		"ja":    "Opus",
		"ko":    "Opus",
		"fr":    "Opus",
		"de":    "Opus",
	},
	"ost": {
		"zh-CN": "原声", //nolint:gosmopolitan // localized name
		"ru":    "OST",
		"ja":    "OST",
		"ko":    "OST",
		"fr":    "OST",
		"de":    "OST",
	},
	"other": {
		"en":    "Other",
		"zh-CN": "其他",     //nolint:gosmopolitan // localized name
		"ru":    "Другое", //nolint:gosmopolitan // localized name
		"ja":    "その他",    //nolint:gosmopolitan // localized name
		"ko":    "기타",     //nolint:gosmopolitan // localized name
		"fr":    "Autre",
		"de":    "Andere",
	},
	"other-language": {
		"zh-CN": "其他语言",         //nolint:gosmopolitan // localized name
		"ru":    "Другие языки", //nolint:gosmopolitan // localized name
		"ja":    "その他言語",        //nolint:gosmopolitan // localized name
		"ko":    "기타 언어",        //nolint:gosmopolitan // localized name
		"fr":    "Autres langues",
		"de":    "Andere Sprachen",
	},
	"pdf": {
		"en":    "PDF",
		"zh-CN": "PDF",
		"ru":    "PDF",
		"ja":    "PDF",
		"ko":    "PDF",
		"fr":    "PDF",
		"de":    "PDF",
	},
	"podcast": {
		"zh-CN": "播客",      //nolint:gosmopolitan // localized name
		"ru":    "Подкаст", //nolint:gosmopolitan // localized name
		"ja":    "ポッドキャスト", //nolint:gosmopolitan // localized name
		"ko":    "팟캐스트",    //nolint:gosmopolitan // localized name
		"fr":    "Podcast",
		"de":    "Podcast",
	},
	"pop": {
		"zh-CN": "流行",  //nolint:gosmopolitan // localized name
		"ru":    "Поп", //nolint:gosmopolitan // localized name
		"ja":    "ポップ", //nolint:gosmopolitan // localized name
		"ko":    "팝",   //nolint:gosmopolitan // localized name
		"fr":    "Pop",
		"de":    "Pop",
	},
	"racing": {
		"zh-CN": "竞速",    //nolint:gosmopolitan // localized name
		"ru":    "Гонки", //nolint:gosmopolitan // localized name
		"ja":    "レース",   //nolint:gosmopolitan // localized name
		"ko":    "레이싱",   //nolint:gosmopolitan // localized name
		"fr":    "Course",
		"de":    "Racing",
	},
	"rar": {
		"zh-CN": "RAR",
		"ru":    "RAR",
		"ja":    "RAR",
		"ko":    "RAR",
		"fr":    "RAR",
		"de":    "RAR",
	},
	"remux": {
		"zh-CN": "Remux",
		"ru":    "Remux",
		"ja":    "Remux",
		"ko":    "Remux",
		"fr":    "Remux",
		"de":    "Remux",
	},
	"repack": {
		"zh-CN": "重打包", //nolint:gosmopolitan // localized name
		"ru":    "Repack",
		"ja":    "リパック", //nolint:gosmopolitan // localized name
		"ko":    "리팩",   //nolint:gosmopolitan // localized name
		"fr":    "Repack",
		"de":    "Repack",
	},
	"romance": {
		"zh-CN": "浪漫",        //nolint:gosmopolitan // localized name
		"ru":    "Романтика", //nolint:gosmopolitan // localized name
		"ja":    "ロマン",       //nolint:gosmopolitan // localized name
		"ko":    "로맨스",       //nolint:gosmopolitan // localized name
		"fr":    "Romance",
		"de":    "Romantik",
	},
	"russian": {
		"en":    "Russian",
		"zh-CN": "俄语",      //nolint:gosmopolitan // localized name
		"ru":    "Русский", //nolint:gosmopolitan // localized name
		"ja":    "ロシア語",    //nolint:gosmopolitan // localized name
		"ko":    "러시아어",    //nolint:gosmopolitan // localized name
		"fr":    "Russe",
		"de":    "Russisch",
	},
	"russian_subtitles": {
		"zh-CN": "俄文字幕",             //nolint:gosmopolitan // localized name
		"ru":    "Русские субтитры", //nolint:gosmopolitan // localized name
		"ja":    "ロシア語字幕",           //nolint:gosmopolitan // localized name
		"ko":    "러시아어 자막",          //nolint:gosmopolitan // localized name
		"fr":    "Sous-titres russes",
		"de":    "Russische Untertitel",
	},
	"sci-fi": {
		"zh-CN": "科幻",         //nolint:gosmopolitan // localized name
		"ru":    "Фантастика", //nolint:gosmopolitan // localized name
		"ja":    "SF",
		"ko":    "SF",
		"fr":    "SF",
		"de":    "SF",
	},
	"screener": {
		"zh-CN": "样片",      //nolint:gosmopolitan // localized name
		"ru":    "Скринер", //nolint:gosmopolitan // localized name
		"ja":    "スクリーナー",  //nolint:gosmopolitan // localized name
		"ko":    "스크리너",    //nolint:gosmopolitan // localized name
		"fr":    "Screener",
		"de":    "Screener",
	},
	"sd": {
		"zh-CN": "标清", //nolint:gosmopolitan // localized name
		"ru":    "SD",
		"ja":    "SD",
		"ko":    "SD",
		"fr":    "SD",
		"de":    "SD",
	},
	"software": {
		"en":    "Software",
		"zh-CN": "软件",        //nolint:gosmopolitan // localized name
		"ru":    "Программа", //nolint:gosmopolitan // localized name
		"ja":    "ソフトウェア",    //nolint:gosmopolitan // localized name
		"ko":    "소프트웨어",     //nolint:gosmopolitan // localized name
		"fr":    "Logiciel",
		"de":    "Software",
	},
	"soundtrack": {
		"zh-CN": "原声带",       //nolint:gosmopolitan // localized name
		"ru":    "Саундтрек", //nolint:gosmopolitan // localized name
		"ja":    "サウンドトラック",  //nolint:gosmopolitan // localized name
		"ko":    "사운드트랙",     //nolint:gosmopolitan // localized name
		"fr":    "Bande originale",
		"de":    "Soundtrack",
	},
	"spanish": {
		"zh-CN": "西班牙语",      //nolint:gosmopolitan // localized name
		"ru":    "Испанский", //nolint:gosmopolitan // localized name
		"ja":    "スペイン語",     //nolint:gosmopolitan // localized name
		"ko":    "스페인어",      //nolint:gosmopolitan // localized name
		"fr":    "Espagnol",
		"de":    "Spanisch",
	},
	"sports": {
		"zh-CN": "体育",    //nolint:gosmopolitan // localized name
		"ru":    "Спорт", //nolint:gosmopolitan // localized name
		"ja":    "スポーツ",  //nolint:gosmopolitan // localized name
		"ko":    "스포츠",   //nolint:gosmopolitan // localized name
		"fr":    "Sport",
		"de":    "Sport",
	},
	"subtitled": {
		"zh-CN": "字幕",         //nolint:gosmopolitan // localized name
		"ru":    "Субтитры",   //nolint:gosmopolitan // localized name
		"ja":    "字幕付き",       //nolint:gosmopolitan // localized name
		"ko":    "자막",         //nolint:gosmopolitan // localized name
		"fr":    "Sous-titré", //nolint:gosmopolitan // localized name
		"de":    "Untertitelt",
	},
	"survival": {
		"zh-CN": "生存",        //nolint:gosmopolitan // localized name
		"ru":    "Выживание", //nolint:gosmopolitan // localized name
		"ja":    "サバイバル",     //nolint:gosmopolitan // localized name
		"ko":    "생존",        //nolint:gosmopolitan // localized name
		"fr":    "Survie",
		"de":    "Survival",
	},
	"talk-show": {
		"zh-CN": "脱口秀",     //nolint:gosmopolitan // localized name
		"ru":    "Ток-шоу", //nolint:gosmopolitan // localized name
		"ja":    "トークショー",  //nolint:gosmopolitan // localized name
		"ko":    "토크쇼",     //nolint:gosmopolitan // localized name
		"fr":    "Talk-show",
		"de":    "Talk-Show",
	},
	"tar": {
		"zh-CN": "Tar",
		"ru":    "Tar",
		"ja":    "Tar",
		"ko":    "Tar",
		"fr":    "Tar",
		"de":    "Tar",
	},
	"truehd": {
		"zh-CN": "TrueHD",
		"ru":    "TrueHD",
		"ja":    "TrueHD",
		"ko":    "TrueHD",
		"fr":    "TrueHD",
		"de":    "TrueHD",
	},
	"tv-show": {
		"zh-CN": "电视剧",         //nolint:gosmopolitan // localized name
		"ru":    "Телешоу",     //nolint:gosmopolitan // localized name
		"ja":    "テレビ番組",       //nolint:gosmopolitan // localized name
		"ko":    "TV 프로그램",     //nolint:gosmopolitan // localized name
		"fr":    "Émission TV", //nolint:gosmopolitan // localized name
		"de":    "TV-Sendung",
	},
	"tv_series_pack": {
		"en":    "TV Series Pack",
		"zh-CN": "剧集打包",            //nolint:gosmopolitan // localized name
		"ru":    "Сборник сериала", //nolint:gosmopolitan // localized name
		"ja":    "シリーズ一括",          //nolint:gosmopolitan // localized name
		"ko":    "시리즈 모음",          //nolint:gosmopolitan // localized name
		"fr":    "Pack série TV",   //nolint:gosmopolitan // localized name
		"de":    "Serienpaket",
	},
	"tv_show": {
		"en":    "TV Show",
		"zh-CN": "电视剧",      //nolint:gosmopolitan // localized name
		"ru":    "Сериал",   //nolint:gosmopolitan // localized name
		"ja":    "テレビ番組",    //nolint:gosmopolitan // localized name
		"ko":    "TV 프로그램",  //nolint:gosmopolitan // localized name
		"fr":    "Série TV", //nolint:gosmopolitan // localized name
		"de":    "Fernsehserie",
	},
	"video": {
		"zh-CN": "视频",    //nolint:gosmopolitan // localized name
		"ru":    "Видео", //nolint:gosmopolitan // localized name
		"ja":    "動画",    //nolint:gosmopolitan // localized name
		"ko":    "비디오",   //nolint:gosmopolitan // localized name
		"fr":    "Vidéo", //nolint:gosmopolitan // localized name
		"de":    "Video",
	},
	"vob": {
		"zh-CN": "Vob",
		"ru":    "Vob",
		"ja":    "Vob",
		"ko":    "Vob",
		"fr":    "Vob",
		"de":    "Vob",
	},
	"web": {
		"zh-CN": "网络", //nolint:gosmopolitan // localized name
		"ru":    "Web",
		"ja":    "Web",
		"ko":    "Web",
		"fr":    "Web",
		"de":    "Web",
	},
	"web-dl": {
		"zh-CN": "网络下载", //nolint:gosmopolitan // localized name
		"ru":    "Web-DL",
		"ja":    "Web-DL",
		"ko":    "Web-DL",
		"fr":    "Web-DL",
		"de":    "Web-DL",
	},
	"web-rip": {
		"zh-CN": "网络抓取", //nolint:gosmopolitan // localized name
		"ru":    "Web-rip",
		"ja":    "Web-rip",
		"ko":    "Web-rip",
		"fr":    "Web-rip",
		"de":    "Web-rip",
	},
	"web_dl": {
		"en":    "WEB-DL",
		"zh-CN": "WEB-DL",
		"ru":    "WEB-DL",
		"ja":    "WEB-DL",
		"ko":    "WEB-DL",
		"fr":    "WEB-DL",
		"de":    "WEB-DL",
	},
	"web_rip": {
		"zh-CN": "网络抓取", //nolint:gosmopolitan // localized name
		"ru":    "Web Rip",
		"ja":    "Web Rip",
		"ko":    "웹 리프", //nolint:gosmopolitan // localized name
		"fr":    "Web Rip",
		"de":    "Web Rip",
	},
	"windows": {
		"zh-CN": "Windows",
		"ru":    "Windows",
		"ja":    "Windows",
		"ko":    "Windows",
		"fr":    "Windows",
		"de":    "Windows",
	},
	"wmv": {
		"zh-CN": "WMV",
		"ru":    "WMV",
		"ja":    "WMV",
		"ko":    "WMV",
		"fr":    "WMV",
		"de":    "WMV",
	},
	"xvid": {
		"zh-CN": "Xvid",
		"ru":    "Xvid",
		"ja":    "Xvid",
		"ko":    "Xvid",
		"fr":    "Xvid",
		"de":    "Xvid",
	},
	"xxx": {
		"zh-CN": "成人", //nolint:gosmopolitan // localized name
		"ru":    "XXX",
		"ja":    "成人", //nolint:gosmopolitan // localized name
		"ko":    "成人", //nolint:gosmopolitan // localized name
		"fr":    "XXX",
		"de":    "XXX",
	},
	"zip": {
		"en":    "ZIP",
		"zh-CN": "ZIP 压缩包",   //nolint:gosmopolitan // localized name
		"ru":    "ZIP-архив", //nolint:gosmopolitan // localized name
		"ja":    "ZIP アーカイブ", //nolint:gosmopolitan // localized name
		"ko":    "ZIP 압축",    //nolint:gosmopolitan // localized name
		"fr":    "Archive ZIP",
		"de":    "ZIP-Archiv",
	},
	"zst": {
		"zh-CN": "Zst",
		"ru":    "Zst",
		"ja":    "Zst",
		"ko":    "Zst",
		"fr":    "Zst",
		"de":    "Zst",
	},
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
	return prettify(tag)
}

// prettify turns a slug into a readable English label.
func prettify(tag string) string {
	words := strings.FieldsFunc(tag, func(r rune) bool { return r == '_' || r == '-' })
	for i, word := range words {
		if word == "" {
			continue
		}
		words[i] = strings.ToUpper(word[:1]) + word[1:]
	}
	return strings.Join(words, " ")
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
