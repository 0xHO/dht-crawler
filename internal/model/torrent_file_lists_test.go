package model

import (
	"testing"

	"github.com/0xHO/dhtcrawler/internal/protocol"
	"github.com/stretchr/testify/assert"
)

func TestPackTorrentFileList(t *testing.T) {
	t.Parallel()

	hash := protocol.ID{1, 2, 3}
	paths := []string{"dir/a.txt", "dir/sub/b.bin", "weird\\name", "line\nbreak"}
	sizes := []uint{1, 2, 3, 4}

	packed := PackTorrentFileList(hash, paths, sizes)

	assert.Equal(t, hash, packed.InfoHash)
	assert.Equal(t, 4, packed.FilesCount)
	assert.Equal(t, uint(10), packed.TotalSize)
	assert.Equal(t, "dir/a.txt\ndir/sub/b.bin\nweird\\\\name\nline\\nbreak", packed.Paths)
	assert.Equal(t, "1,2,3,4", packed.Sizes)

	assert.Equal(t, paths, packed.PathList())
	assert.Equal(t, sizes, packed.SizeList())
}

func TestTorrentFileListEmpty(t *testing.T) {
	t.Parallel()

	packed := PackTorrentFileList(protocol.ID{}, nil, nil)

	assert.Equal(t, 0, packed.FilesCount)
	assert.Equal(t, uint(0), packed.TotalSize)
	assert.Nil(t, packed.PathList())
	assert.Nil(t, packed.SizeList())
}
