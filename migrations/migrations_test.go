package migrationssql

import (
	"io/fs"
	"strings"
	"testing"
)

// TestGooseAnnotationsAreWellFormed pins the invariant that broke fresh-DB
// bootstrap in a4c0580: a squashed migration must contain exactly one
// "-- +goose Up", at most one "-- +goose Down", balanced statement markers and
// no Up section after a Down section.
func TestGooseAnnotationsAreWellFormed(t *testing.T) {
	t.Parallel()

	files, err := fs.Glob(FS, "*.sql")
	if err != nil {
		t.Fatalf("glob: %s", err)
	}

	if len(files) == 0 {
		t.Fatal("no embedded migrations")
	}

	for _, name := range files {
		content, err := FS.ReadFile(name)
		if err != nil {
			t.Fatalf("%s: %s", name, err)
		}

		up, down, begin, end := 0, 0, 0, 0
		sawDown := false

		for lineNo, line := range strings.Split(string(content), "\n") {
			trimmed := strings.TrimSpace(line)
			if !strings.HasPrefix(trimmed, "--") {
				continue
			}

			annotation := strings.TrimSpace(strings.TrimPrefix(trimmed, "--"))

			switch {
			case strings.HasPrefix(annotation, "+goose Up"):
				up++

				if sawDown {
					t.Errorf("%s:%d: +goose Up after +goose Down", name, lineNo+1)
				}
			case strings.HasPrefix(annotation, "+goose Down"):
				down++
				sawDown = true
			case strings.HasPrefix(annotation, "+goose StatementBegin"):
				begin++
			case strings.HasPrefix(annotation, "+goose StatementEnd"):
				end++
			}
		}

		if up != 1 {
			t.Errorf("%s: %d '+goose Up' annotations, want exactly 1", name, up)
		}

		if down > 1 {
			t.Errorf("%s: %d '+goose Down' annotations, want at most 1", name, down)
		}

		if begin != end {
			t.Errorf("%s: %d StatementBegin vs %d StatementEnd", name, begin, end)
		}
	}
}
