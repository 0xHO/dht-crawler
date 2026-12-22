package metainfo_test

import (
	"testing"

	"github.com/0xHO/dhtcrawler/internal/protocol"
	"github.com/0xHO/dhtcrawler/internal/protocol/metainfo"
	mi "github.com/anacrolix/torrent/metainfo"
)

// BenchmarkParseMetaInfoBytes measures the per-torrent cost of validating and
// decoding the info dictionary, which runs for every torrent the crawler stores.
func BenchmarkParseMetaInfoBytes(b *testing.B) {
	m, err := mi.LoadFromFile("examples/ubuntu-23.04-desktop-amd64.iso.torrent")
	if err != nil {
		b.Fatalf("load torrent: %s", err)
	}

	infoBytes := []byte(m.InfoBytes)
	infoHash := protocol.ID(mi.HashBytes(infoBytes))

	b.SetBytes(int64(len(infoBytes)))
	b.ReportAllocs()
	b.ResetTimer()

	for range b.N {
		if _, err := metainfo.ParseMetaInfoBytes(infoHash, infoBytes); err != nil {
			b.Fatalf("parse: %s", err)
		}
	}
}
