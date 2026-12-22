package logging

import (
	"math/rand"
	"os"
	"path/filepath"
	"testing"
)

func newTestRotator(t *testing.T, dir string) *fileRotator {
	t.Helper()

	return newFileRotator(FileRotatorConfig{
		Path:       dir,
		BaseName:   "test",
		MaxBackups: 2,
		BufferSize: 64,
	})
}

// TestFileRotatorWriteAfterClose pins the e546612 invariant: a write after
// Close is accepted as a no-op (zap can flush after the sink was closed) and
// Close is idempotent.
func TestFileRotatorWriteAfterClose(t *testing.T) {
	t.Parallel()

	r := newTestRotator(t, filepath.Join(t.TempDir(), "deep", "nested", "dir"))

	if _, err := r.Write([]byte("before close\n")); err != nil {
		t.Fatalf("first write: %s", err)
	}

	if err := r.Close(); err != nil {
		t.Fatalf("close: %s", err)
	}

	for range 3 {
		n, err := r.Write([]byte("after close\n"))
		if err != nil {
			t.Fatalf("write after close: %s", err)
		}

		if n != len("after close\n") {
			t.Fatalf("write after close returned %d, want %d", n, len("after close\n"))
		}

		if err := r.Close(); err != nil {
			t.Fatalf("second close: %s", err)
		}
	}
}

// TestFileRotatorEventSequences drives random Write/Sync/Close sequences: no
// operation may fail, and the bytes written before the first Close must be in
// the log file afterwards.
func TestFileRotatorEventSequences(t *testing.T) {
	t.Parallel()

	seed := rand.New(rand.NewSource(1))

	for round := range 50 {
		dir := filepath.Join(t.TempDir(), "logs")
		r := newTestRotator(t, dir)

		var written []byte

		closed := false

		for range 1 + seed.Intn(40) {
			switch seed.Intn(10) {
			case 0:
				if err := r.Sync(); err != nil {
					t.Fatalf("round %d: sync: %s", round, err)
				}
			case 1:
				if err := r.Close(); err != nil {
					t.Fatalf("round %d: close: %s", round, err)
				}

				closed = true
			default:
				chunk := make([]byte, seed.Intn(100))
				_, _ = seed.Read(chunk)

				n, err := r.Write(chunk)
				if err != nil {
					t.Fatalf("round %d: write: %s", round, err)
				}

				if n != len(chunk) {
					t.Fatalf("round %d: wrote %d of %d bytes", round, n, len(chunk))
				}

				if !closed {
					written = append(written, chunk...)
				}
			}
		}

		if err := r.Close(); err != nil {
			t.Fatalf("round %d: final close: %s", round, err)
		}

		files, err := os.ReadDir(dir)
		if os.IsNotExist(err) && len(written) == 0 {
			continue // nothing was written before Close, so no directory was created
		}

		if err != nil {
			t.Fatalf("round %d: read dir: %s", round, err)
		}

		var onDisk []byte

		for _, file := range files {
			content, err := os.ReadFile(filepath.Join(dir, file.Name()))
			if err != nil {
				t.Fatalf("round %d: read %s: %s", round, file.Name(), err)
			}

			onDisk = append(onDisk, content...)
		}

		if string(onDisk) != string(written) {
			t.Fatalf("round %d: %d bytes on disk, %d written", round, len(onDisk), len(written))
		}
	}
}
