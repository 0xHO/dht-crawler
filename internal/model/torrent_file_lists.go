package model

import (
	"strconv"
	"strings"
	"time"

	"github.com/0xHO/dhtcrawler/internal/protocol"
)

const TableNameTorrentFileList = "torrent_file_lists"

// TorrentFileList stores a torrent's file list packed into a single row,
// keyed by info hash. Paths are separated by newlines and sizes by commas,
// in the original file index order. Packing removes the per-file repetition of
// the info hash, index and timestamps, and drops the path-hash key and the
// secondary indexes the crawler never reads.
type TorrentFileList struct {
	InfoHash   protocol.ID `gorm:"column:info_hash;primaryKey" json:"infoHash"`
	Paths      string      `gorm:"column:paths;not null"       json:"paths"`
	Sizes      string      `gorm:"column:sizes;not null"       json:"sizes"`
	FilesCount int         `gorm:"column:files_count;not null" json:"filesCount"`
	TotalSize  uint        `gorm:"column:total_size;not null"  json:"totalSize"`
	CreatedAt  time.Time   `gorm:"column:created_at;not null"  json:"createdAt"`
	UpdatedAt  time.Time   `gorm:"column:updated_at;not null"  json:"updatedAt"`
}

// TableName TorrentFileList's table name
func (*TorrentFileList) TableName() string {
	return TableNameTorrentFileList
}

const (
	fileListPathSeparator = "\n"
	fileListSizeSeparator = ","
)

// PackTorrentFileList builds the packed row for a torrent's files.
func PackTorrentFileList(hash protocol.ID, paths []string, sizes []uint) TorrentFileList {
	escapedPaths := make([]string, len(paths))
	for i, p := range paths {
		escapedPaths[i] = escapeFileListPath(p)
	}

	sizeStrings := make([]string, len(sizes))

	var total uint

	for i, s := range sizes {
		sizeStrings[i] = strconv.FormatUint(uint64(s), 10)
		total += s
	}

	return TorrentFileList{
		InfoHash:   hash,
		Paths:      strings.Join(escapedPaths, fileListPathSeparator),
		Sizes:      strings.Join(sizeStrings, fileListSizeSeparator),
		FilesCount: len(paths),
		TotalSize:  total,
	}
}

// PathList returns the file paths in index order.
func (f TorrentFileList) PathList() []string {
	if f.Paths == "" {
		return nil
	}

	parts := strings.Split(f.Paths, fileListPathSeparator)
	paths := make([]string, len(parts))

	for i, p := range parts {
		paths[i] = unescapeFileListPath(p)
	}

	return paths
}

// SizeList returns the file sizes in index order.
func (f TorrentFileList) SizeList() []uint {
	if f.Sizes == "" {
		return nil
	}

	parts := strings.Split(f.Sizes, fileListSizeSeparator)
	sizes := make([]uint, len(parts))

	for i, p := range parts {
		s, err := strconv.ParseUint(p, 10, 64)
		if err != nil {
			continue
		}

		sizes[i] = uint(s)
	}

	return sizes
}

// fileListPathEscaper escapes the two bytes that would break the newline
// separated encoding: a backslash and a newline.
var fileListPathEscaper = strings.NewReplacer(`\`, `\\`, "\n", `\n`)

// escapeFileListPath escapes backslashes and newlines so paths can be joined
// with newlines: "\" becomes "\\" and a newline becomes "\n".
func escapeFileListPath(path string) string {
	return fileListPathEscaper.Replace(path)
}

// unescapeFileListPath reverses escapeFileListPath.
func unescapeFileListPath(path string) string {
	if !strings.Contains(path, `\`) {
		return path
	}

	var b strings.Builder

	b.Grow(len(path))

	for i := 0; i < len(path); i++ {
		if path[i] != '\\' || i+1 >= len(path) {
			_ = b.WriteByte(path[i])

			continue
		}

		i++
		switch path[i] {
		case 'n':
			_ = b.WriteByte('\n')
		case '\\':
			_ = b.WriteByte('\\')
		default:
			_ = b.WriteByte('\\')
			_ = b.WriteByte(path[i])
		}
	}

	return b.String()
}
