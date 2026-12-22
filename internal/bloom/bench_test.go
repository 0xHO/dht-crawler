package bloom

import (
	"net"
	"testing"

	"github.com/0xHO/dhtcrawler/internal/protocol/dht"
	boom "github.com/tylertreat/BoomFilters"
)

// BenchmarkFromScrape measures converting a BEP 33 scrape filter, which runs
// for every scrape response.
func BenchmarkFromScrape(b *testing.B) {
	var s dht.ScrapeBloomFilter
	for ip := 1; ip <= 64; ip++ {
		s.AddIP(net.IPv4(10, 0, 0, byte(ip)))
	}

	b.ReportAllocs()
	b.ResetTimer()

	for range b.N {
		f := FromScrape(s)
		_ = f.Test([]byte("benchmark"))
	}
}

// BenchmarkStableBloomTestAndAdd measures the seen-infohash filter that every
// discovered hash passes through.
func BenchmarkStableBloomTestAndAdd(b *testing.B) {
	f := StableBloomFilter{*boom.NewStableBloomFilter(1_000_000, 2, 0.001)}
	id := []byte("0123456789abcdefghij")

	b.ReportAllocs()
	b.ResetTimer()

	for i := range b.N {
		id[0] = byte(i)
		f.TestAndAdd(id)
	}
}
