package btree

import (
	"bytes"
	"fmt"
	"math/rand"
	"sort"
	"testing"
)

func randomID(r *rand.Rand) NodeID {
	id := make(NodeID, 20)
	_, _ = r.Read(id)

	return id
}

func bruteClosest(nodes map[string]NodeID, target NodeID, count int) []NodeID {
	ids := make([]NodeID, 0, len(nodes))
	for _, id := range nodes {
		ids = append(ids, id)
	}

	sort.Slice(ids, func(i, j int) bool {
		return bytes.Compare(ids[i].MustXor(target), ids[j].MustXor(target)) < 0
	})

	if count < len(ids) {
		ids = ids[:count]
	}

	return ids
}

// TestBtreeModel is a model-based property test: a reference set tracks the
// exact contents of the routing table, and after every random operation the
// table must agree with it on Count, Has and Closest.
func TestBtreeModel(t *testing.T) {
	t.Parallel()

	for _, splitting := range []bool{false, true} {
		for _, k := range []int{1, 2, 3, 8} {
			t.Run(fmt.Sprintf("splitting=%v/k=%d", splitting, k), func(t *testing.T) {
				t.Parallel()

				seed := int64(k) * 17
				if splitting {
					seed += 5
				}

				r := rand.New(rand.NewSource(seed))
				origin := randomID(r)
				root := New(origin, k, splitting)
				reference := make(map[string]NodeID)

				pool := make([]NodeID, 48)
				for i := range pool {
					pool[i] = randomID(r)
				}

				for step := range 400 {
					id := pool[r.Intn(len(pool))]
					key := string(id)

					if r.Intn(4) == 0 {
						_, present := reference[key]
						if got, want := root.Drop(id), present; got != want {
							t.Fatalf("step %d: Drop(%x) = %v, want %v", step, id, got, want)
						}

						delete(reference, key)
					} else {
						_, present := reference[key]

						switch result := root.Put(id); result {
						case PutAccepted:
							if present {
								t.Fatalf(
									"step %d: Put(%x) accepted a duplicate",
									step,
									id,
								)
							}

							reference[key] = id
						case PutAlreadyExists:
							if !present {
								t.Fatalf(
									"step %d: Put(%x) reported an existing entry that is absent",
									step,
									id,
								)
							}
						case PutRejected:
							if present {
								t.Fatalf(
									"step %d: Put(%x) rejected an existing entry",
									step,
									id,
								)
							}
						}
					}

					if got, want := root.Count(), len(reference); got != want {
						t.Fatalf("step %d: Count = %d, want %d", step, got, want)
					}

					for _, node := range reference {
						if !root.Has(node) {
							t.Fatalf("step %d: Has(%x) = false for a member", step, node)
						}
					}

					target := pool[r.Intn(len(pool))]
					count := r.Intn(k + 3)
					got := root.Closest(target, count)
					want := bruteClosest(reference, target, count)

					if len(got) != len(want) {
						t.Fatalf(
							"step %d: Closest(%x, %d) returned %d nodes, want %d",
							step,
							target,
							count,
							len(got),
							len(want),
						)
					}

					seen := make(map[string]struct{}, len(got))

					for i := range got {
						if !bytes.Equal(got[i], want[i]) {
							t.Fatalf(
								"step %d: Closest(%x, %d)[%d] = %x, want %x",
								step,
								target,
								count,
								i,
								got[i],
								want[i],
							)
						}

						if _, dup := seen[string(got[i])]; dup {
							t.Fatalf(
								"step %d: Closest returned a duplicate %x",
								step,
								got[i],
							)
						}

						seen[string(got[i])] = struct{}{}
					}
				}
			})
		}
	}
}
