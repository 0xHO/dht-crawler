package bloom

import (
	"encoding/binary"
	"math"
	"math/rand"
	"net"
	"testing"

	"github.com/0xHO/dhtcrawler/internal/protocol/dht"
)

// TestConvertBytesIsBigEndian pins the byte-to-word mapping of the BEP 33
// filter, so an endianness change cannot silently shift every bit.
func TestConvertBytesIsBigEndian(t *testing.T) {
	t.Parallel()

	r := rand.New(rand.NewSource(1))

	for range 200 {
		var raw [byteSize]byte
		_, _ = r.Read(raw[:])

		words := convertBytes(raw)
		if len(words) != size {
			t.Fatalf("got %d words, want %d", len(words), size)
		}

		for i := range size {
			want := binary.BigEndian.Uint64(raw[i*8 : i*8+8])
			if words[i] != want {
				t.Fatalf("word %d = %x, want %x", i, words[i], want)
			}
		}
	}
}

// TestFromScrapePreservesEstimate checks that converting a scrape filter keeps
// its population estimate (the seeder/leecher counts depend on it).
func TestFromScrapePreservesEstimate(t *testing.T) {
	t.Parallel()

	r := rand.New(rand.NewSource(2))

	for round := range 200 {
		var s dht.ScrapeBloomFilter
		for range r.Intn(40) {
			s.AddIP(net.IPv4(byte(r.Intn(256)), byte(r.Intn(256)), byte(r.Intn(256)), byte(r.Intn(256))))
		}

		converted := FromScrape(s)
		got := float64(converted.ApproximatedSize())
		want := s.EstimateCount()

		if diff := math.Abs(got - want); diff > 1+0.01*want {
			t.Fatalf("round %d: approximated size %f, estimate %f", round, got, want)
		}
	}
}

// TestScrapeEstimateIsMonotone checks that adding IPs never lowers the
// estimate: the filter only sets bits.
func TestScrapeEstimateIsMonotone(t *testing.T) {
	t.Parallel()

	r := rand.New(rand.NewSource(3))

	var s dht.ScrapeBloomFilter

	previous := s.EstimateCount()

	for step := range 500 {
		s.AddIP(net.IPv4(10, 0, byte(r.Intn(256)), byte(r.Intn(256))))

		current := s.EstimateCount()
		if current < previous {
			t.Fatalf("step %d: estimate dropped from %f to %f", step, previous, current)
		}

		previous = current
	}
}

// TestBloomHasNoFalseNegatives checks the defining property of the filter:
// whatever was added is always reported as present.
func TestBloomHasNoFalseNegatives(t *testing.T) {
	t.Parallel()

	f := NewWithEstimates(1000, 0.01)
	r := rand.New(rand.NewSource(4))
	added := make(map[string]struct{})

	for range 500 {
		item := make([]byte, 1+r.Intn(40))
		_, _ = r.Read(item)

		added[string(item)] = struct{}{}

		f.Add(item)
	}

	for item := range added {
		if !f.Test([]byte(item)) {
			t.Fatalf("false negative for %x", item)
		}
	}
}
