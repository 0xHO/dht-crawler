package concurrency

import (
	"fmt"
	"math/rand"
	"testing"
	"time"
)

// TestBatchingChannelDeliversEverything is a property test over random item
// counts and batch sizes: closing the input must deliver every item exactly
// once, in order, in non-empty batches no larger than maxBatchSize, and then
// close the output.
func TestBatchingChannelDeliversEverything(t *testing.T) {
	t.Parallel()

	r := rand.New(rand.NewSource(1))
	for round := range 30 {
		n := r.Intn(300)
		maxBatch := 1 + r.Intn(50)

		ch := NewBatchingChannel[int](n+1, maxBatch, time.Millisecond)

		sent := make([]int, n)
		for i := range sent {
			sent[i] = r.Intn(1_000_000)
			ch.In() <- sent[i]
		}

		close(ch.In())

		type result struct {
			batches [][]int
			closed  bool
		}

		done := make(chan result, 1)

		go func() {
			var batches [][]int
			for batch := range ch.Out() {
				batches = append(batches, batch)
			}

			done <- result{batches: batches, closed: true}
		}()

		var res result

		select {
		case res = <-done:
		case <-time.After(5 * time.Second):
			t.Fatalf("round %d (n=%d, maxBatch=%d): output did not close after input close", round, n, maxBatch)
		}

		_ = res.closed

		var got []int

		for i, batch := range res.batches {
			if len(batch) == 0 {
				t.Fatalf("round %d: batch %d is empty", round, i)
			}

			if len(batch) > maxBatch {
				t.Fatalf("round %d: batch %d has %d items, max is %d", round, i, len(batch), maxBatch)
			}

			got = append(got, batch...)
		}

		if fmt.Sprint(got) != fmt.Sprint(sent) {
			t.Fatalf("round %d (n=%d, maxBatch=%d): delivered %d items, sent %d (or wrong order/values)", round, n, maxBatch, len(got), len(sent))
		}
	}
}
