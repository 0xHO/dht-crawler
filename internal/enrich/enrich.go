// Package enrich derives the site-facing fields from a torrent's metainfo at
// ingest time, so a freshly crawled torrent is already classified into a
// category, tagged and scored when it is stored.
//
// The rules mirror the Python producers in scripts/producer/ (tag_producer.py,
// category_producer.py, heat_quality_producer.py).  Keeping them here means the
// crawler no longer needs a follow-up batch job for new rows; the Python scripts
// stay useful for re-processing the historical rows.
package enrich

import (
	"math"
	"regexp"
	"sort"
	"strings"
	"time"
)

// Category values, matching the site vocabulary of the design plan.
const (
	CategoryVideo       = "Video"
	CategoryAudio       = "Audio"
	CategoryDocument    = "Document"
	CategoryApplication = "Application"
	CategoryArchive     = "Archive"
	CategoryImage       = "Image"
	CategoryOther       = "Other"
)

var extensionCategory = map[string]string{}

func addExtensions(category string, exts string) {
	for _, ext := range strings.Fields(exts) {
		extensionCategory[ext] = category
	}
}

func init() {
	addExtensions(CategoryVideo, `
		mkv mp4 avi wmv ts mpg mpeg rmvb rm mov m4v flv webm vob m2ts asf f4v divx
		ogv mts mp4v 3gp 3g2 mxf dv amv yuv`)
	addExtensions(CategoryAudio, `
		mp3 flac aac m4a wav ape ogg oga wma alac aiff aif dsf dff m4b opus mid midi
		mka ac3 dts amr awb gsm`)
	addExtensions(CategoryDocument, `
		pdf epub mobi azw azw3 djvu fb2 djv chm cbr cbz txt doc docx xls xlsx ppt
		pptx odt ods odp rtf md markdown html htm xhtml pages numbers key`)
	addExtensions(CategoryApplication, `
		exe msi apk deb rpm dmg pkg appimage app snap flatpak jar war ear bin run
		com scr vb vbs ps1 bat cmd sh iso img vhd vmdk qcow2 bundle`)
	addExtensions(CategoryArchive, `
		zip rar 7z tar gz bz2 xz zst tgz tbz tbz2 lz lzma cab arj z lz4 br sit
		wim swm esd`)
	addExtensions(CategoryImage, `
		jpg jpeg png gif bmp webp tif tiff svg heic heif avif ico psd ai eps raw
		cr2 nef arw dng jfif pjpeg exr`)
}

// nonAdultTypeCategory maps the classifier's non_adult_type code to a category.
var nonAdultTypeCategory = map[int]string{
	1: CategoryVideo, 2: CategoryVideo, 3: CategoryVideo,
	4: CategoryAudio, 5: CategoryAudio,
	6: CategoryDocument, 7: CategoryDocument,
	8: CategoryApplication, 9: CategoryApplication,
	10: CategoryOther, 11: CategoryImage, 12: CategoryOther, 13: CategoryOther,
}

// mediumCategory maps the classifier's medium code to a category.
var mediumCategory = map[int]string{
	1: CategoryVideo, 2: CategoryImage, 3: CategoryDocument, 4: CategoryOther,
}

// Extension returns the lowercase extension of a file path ("a/b.MKV" -> "mkv").
func Extension(path string) string {
	base := path
	if i := strings.LastIndexAny(base, "/\\"); i >= 0 {
		base = base[i+1:]
	}

	i := strings.LastIndex(base, ".")
	if i < 0 || i == len(base)-1 {
		return ""
	}

	return strings.ToLower(base[i+1:])
}

// Category resolves the seven-class badge.  Priority: the single-file
// extension, then the largest file's extension, then the classification
// label, then Other.
func Category(name, extension string, filePaths []string, nonAdultType, medium int) string {
	ext := strings.ToLower(strings.TrimPrefix(strings.TrimSpace(extension), "."))
	if ext == "" {
		ext = Extension(name)
	}

	if ext == "" && len(filePaths) > 0 {
		ext = Extension(filePaths[0])
	}

	if c, ok := extensionCategory[ext]; ok {
		return c
	}

	if c, ok := nonAdultTypeCategory[nonAdultType]; ok {
		return c
	}

	if c, ok := mediumCategory[medium]; ok {
		return c
	}

	return CategoryOther
}

// Heat is the internal popularity score: DHT discovery count plus a recency
// bonus with a 30 day half life.
func Heat(discoveryCount uint, createdAt time.Time) uint {
	ageDays := math.Max(0, time.Since(createdAt).Hours()/24)
	return uint(math.Round(2*float64(discoveryCount) + 10*math.Exp(-ageDays/30)))
}

// QualityFlags reports the neutral badges shown next to the file table.
func QualityFlags(filesCount int, filePaths []string) []string {
	flags := make([]string, 0, 2)
	if filesCount > 50 {
		flags = append(flags, "large-manifest")
	}

	if len(filePaths) > 0 {
		seen := make(map[string]struct{}, len(filePaths))

		for _, p := range filePaths {
			if ext := Extension(p); ext != "" {
				seen[ext] = struct{}{}
			}
		}

		if len(seen) > 8 {
			flags = append(flags, "mixed-files")
		}
	}

	return flags
}

// Tags returns the tag names derived from the metainfo (content type,
// language, media kind and the release name).
func Tags(name, extension string, nonAdultType, language, medium int) []string {
	set := make(map[string]struct{}, 8)
	add := func(tag string) {
		if tag != "" {
			set[tag] = struct{}{}
		}
	}

	if tag, ok := nonAdultTypeTags[nonAdultType]; ok {
		add(tag)
	}

	if tag, ok := languageTags[language]; ok {
		add(tag)
	}

	if tag, ok := mediumTags[medium]; ok {
		add(tag)
	}

	ext := strings.ToLower(strings.TrimPrefix(strings.TrimSpace(extension), "."))
	if ext == "" {
		ext = Extension(name)
	}

	if tag, ok := extensionTags[ext]; ok {
		add(tag)
	}

	lower := strings.ToLower(name)
	for _, rule := range nameRules {
		if rule.pattern.MatchString(lower) {
			add(rule.tag)
		}
	}

	out := make([]string, 0, len(set))
	for tag := range set {
		out = append(out, tag)
	}

	sort.Strings(out)

	return out
}

var nonAdultTypeTags = map[int]string{
	1: "anime", 2: "tv_show", 3: "movie", 4: "music", 5: "audiobook", 6: "ebook",
	7: "comic", 8: "software", 9: "game", 10: "course", 11: "images", 12: "data",
	13: "other",
}

var languageTags = map[int]string{
	1: "english", 2: "chinese", 3: "japanese", 4: "russian", 5: "korean",
	6: "spanish", 7: "other_language",
}

var mediumTags = map[int]string{
	1: "video", 2: "images", 3: "comic", 4: "mixed_media",
}

var extensionTags = map[string]string{
	"mkv": "mkv", "mp4": "mp4", "avi": "avi", "m2ts": "m2ts", "ts": "mpeg_ts",
	"mov": "mov", "wmv": "wmv", "flv": "flv", "iso": "disc_image", "pdf": "pdf",
	"epub": "epub", "mobi": "mobi", "azw3": "azw3", "djvu": "djvu", "cbr": "comic_archive",
	"cbz": "comic_archive", "zip": "zip", "rar": "rar", "7z": "7z", "exe": "executable",
	"msi": "installer", "apk": "apk", "img": "disk_image", "flac": "flac", "mp3": "mp3",
	"m4a": "m4a", "wav": "wav", "opus": "opus",
}

type nameRule struct {
	pattern *regexp.Regexp
	tag     string
}

var nameRules = []nameRule{
	{regexp.MustCompile(`\b(2160p|4k|uhd)\b`), "4k"},
	{regexp.MustCompile(`\b1080p\b`), "1080p"},
	{regexp.MustCompile(`\b720p\b`), "720p"},
	{regexp.MustCompile(`\b480p\b|\bsd\b`), "sd"},
	{regexp.MustCompile(`\bbd(rip)?\b|\bblu-?ray\b`), "bluray"},
	{regexp.MustCompile(`\bweb-?dl\b`), "web_dl"},
	{regexp.MustCompile(`\bweb-?rip\b|\bwebrip\b`), "web_rip"},
	{regexp.MustCompile(`\bhdtv\b`), "hdtv"},
	{regexp.MustCompile(`\bdvd(rip|scr)?\b`), "dvd"},
	{regexp.MustCompile(`\bremux\b`), "remux"},
	{regexp.MustCompile(`\bhdr(10)?\b|\bdolby ?vision\b`), "hdr"},
	{regexp.MustCompile(`\bh\.?265\b|\bx265\b|\bhevc\b`), "h265"},
	{regexp.MustCompile(`\bh\.?264\b|\bx264\b|\bavc\b`), "h264"},
	{regexp.MustCompile(`\bav1\b`), "av1"},
	{regexp.MustCompile(`\bproper\b|\brepack\b`), "repack"},
	{regexp.MustCompile(`\bmulti\b|\bdual\b`), "multi_audio"},
	{regexp.MustCompile(`\blossless\b|\bflac\b|\bdts-?hd\b|\bape\b`), "lossless_audio"},
	{regexp.MustCompile(`\bsubbed\b|\bsub\b|\bdual-?audio\b`), "subtitled"},
	//nolint:gosmopolitan // the CJK words are the Chinese subtitle markers we match
	{regexp.MustCompile(`\b(chs|cht|zh-sub|中字|简中|繁中)\b`), "chinese_subtitles"},
	{regexp.MustCompile(`\b(eng? ?sub(s|titles)?)\b`), "english_subtitles"},
	{regexp.MustCompile(`\b(19|20)\d{2}\b`), "has_year"},
	{regexp.MustCompile(`\bseason ?\d+\b|\bs\d{1,2}e\d{1,2}\b|\bcomplete\b`), "tv_series_pack"},
	{regexp.MustCompile(`\baac(\d(\.\d)?)?\b`), "aac"},
	{regexp.MustCompile(`\bac-?3\b|\bdolby ?digital\b`), "ac3"},
	{regexp.MustCompile(`\bdts(-hd|-x)?\b`), "dts"},
	{regexp.MustCompile(`\btrue-?hd\b`), "truehd"},
	{regexp.MustCompile(`\b10-?bit\b`), "10bit"},
	{regexp.MustCompile(`\bnetflix\b|\bnf\b`), "netflix"},
	{regexp.MustCompile(`\b(amzn|amazon)\b`), "amazon_prime"},
	{regexp.MustCompile(`\b(hmax|hbo( ?max)?)\b`), "hbo_max"},
	{regexp.MustCompile(`\bpodcast\b`), "podcast"},
}
