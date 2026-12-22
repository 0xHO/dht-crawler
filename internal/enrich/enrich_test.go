package enrich

import "testing"

func TestCategoryAndFlags(t *testing.T) {
	t.Parallel()

	if got := Category("Movie.2020.1080p.mkv", "", nil, 0, 0); got != CategoryVideo {
		t.Fatalf("category = %s", got)
	}

	if got := Category("book.pdf", "", nil, 0, 0); got != CategoryDocument {
		t.Fatalf("category = %s", got)
	}

	if got := Category("unknown.zzz", "", nil, 3, 0); got != CategoryVideo {
		t.Fatalf("classification fallback = %s", got)
	}

	if got := QualityFlags(80, nil); len(got) != 1 || got[0] != "large-manifest" {
		t.Fatalf("flags = %v", got)
	}

	tags := Tags("Some.Movie.2019.1080p.BluRay.x264-GRP.mkv", "mkv", 3, 1, 1)
	want := map[string]bool{
		"movie": true, "english": true, "video": true, "mkv": true,
		"1080p": true, "bluray": true, "h264": true, "has_year": true,
	}

	for _, tag := range tags {
		delete(want, tag)
	}

	if len(want) != 0 {
		t.Fatalf("missing tags: %v (got %v)", want, tags)
	}
}

func TestTranslationsAndGroups(t *testing.T) {
	t.Parallel()

	if got := TagGroup("movie"); got != "content" {
		t.Fatalf("group = %s", got)
	}

	if got := TagGroup("unknown-tag"); got != "general" {
		t.Fatalf("fallback group = %s", got)
	}

	if got := DisplayName("4k"); got != "4K" {
		t.Fatalf("display = %s", got)
	}

	tr := Translations("movie")

	for _, locale := range Locales {
		if tr[locale] == "" {
			t.Fatalf("movie missing %s", locale)
		}
	}
}
