package btree

import (
	"math/rand"
	"testing"
)

func randomNodeIDs(n int, seed int64) []NodeID {
	r := rand.New(rand.NewSource(seed))
	ids := make([]NodeID, n)

	for i := range ids {
		id := make(NodeID, 20)
		_, _ = r.Read(id)
		ids[i] = id
	}

	return ids
}

func populatedTree(ids []NodeID, k int) Btree {
	root := New(ids[0], k, true)
	for _, id := range ids[1:] {
		root.Put(id)
	}

	return root
}

// BenchmarkBuild measures a full routing-table build: 1000 Put calls into an
// empty table, k=8, splitting enabled.
func BenchmarkBuild(b *testing.B) {
	ids := randomNodeIDs(1001, 1)

	b.ReportAllocs()
	b.ResetTimer()

	for range b.N {
		root := New(ids[0], 8, true)
		for _, id := range ids[1:] {
			root.Put(id)
		}
	}
}

// BenchmarkClosest measures a k-closest lookup on a table holding 1000 nodes.
func BenchmarkClosest(b *testing.B) {
	ids := randomNodeIDs(1001, 1)
	root := populatedTree(ids, 8)
	targets := randomNodeIDs(1024, 2)

	b.ReportAllocs()
	b.ResetTimer()

	for i := range b.N {
		_ = root.Closest(targets[i%len(targets)], 8)
	}
}

// BenchmarkHas measures membership checks on a table holding 1000 nodes.
func BenchmarkHas(b *testing.B) {
	ids := randomNodeIDs(1001, 1)
	root := populatedTree(ids, 8)

	b.ReportAllocs()
	b.ResetTimer()

	for i := range b.N {
		_ = root.Has(ids[i%len(ids)])
	}
}
