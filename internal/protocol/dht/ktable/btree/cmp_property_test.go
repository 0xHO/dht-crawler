package btree

import (
	"bytes"
	"math/rand"
	"testing"
)

// TestBitsCmpIsLexicographic pins the intended meaning of Bits.Cmp: for two
// distinct XOR values it orders them like their big-endian bytes.
func TestBitsCmpIsLexicographic(t *testing.T) {
	t.Parallel()

	r := rand.New(rand.NewSource(1))
	for range 2000 {
		a, b := randomID(r), randomID(r)
		if a.Equals(b) {
			continue
		}

		want := bytes.Compare(a, b)
		got := a.Bits().Cmp(b.Bits())

		if want != got {
			t.Fatalf("Cmp disagrees with bytes.Compare for %x vs %x: got %d, want %d", a, b, got, want)
		}
	}
}

// TestBitsCmpEqual covers the equal case, including all-zero sequences where
// LeadingZeros exceeds the length. It used to panic on those.
func TestBitsCmpEqual(t *testing.T) {
	t.Parallel()

	for _, bits := range []Bits{
		{},
		{false},
		{false, false, false},
		{true},
		{false, true},
		{true, false, true, false},
	} {
		equal := append(Bits{}, bits...)
		if got := bits.Cmp(equal); got != 0 {
			t.Fatalf("%v.Cmp(%v) = %d, want 0", bits, bits, got)
		}
	}
}
