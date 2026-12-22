# Benchmarks

Reproducible micro-benchmarks for the crawler's CPU-bound hot paths. Run one
package at a time: `go test` runs several package binaries in parallel, which
inflates every number by 2–3x on this machine.

## Baseline (2026-12-22, worktree at 4b61e67)

Hardware: Intel Core i7-13700K (24 threads), Linux amd64, Go 1.26.8. Median of
`-count 3`, one package per invocation.

| Package | Benchmark | ns/op | B/op | allocs/op |
|---|---|---|---|---|
| `internal/protocol/metainfo` | `ParseMetaInfoBytes` | 177,000 | 377,601 | 24 |
| `internal/protocol/dht` | `MarshalMsg` | 7,450 | 5,874 | 185 |
| `internal/protocol/dht` | `UnmarshalMsg` | 5,250 | 5,352 | 86 |
| `internal/protocol/dht/ktable/btree` | `Build` (1000 Puts) | 1,560,000 | 450,761 | 4,319 |
| `internal/protocol/dht/ktable/btree` | `Closest` (k=8) | 1,720 | 1,463 | 26 |
| `internal/protocol/dht/ktable/btree` | `Has` | 125 | 24 | 1 |
| `internal/bloom` | `FromScrape` | 94.5 | 288 | 2 |
| `internal/bloom` | `StableBloomTestAndAdd` | 279 | 0 | 0 |

`ParseMetaInfoBytes` reads the Ubuntu ISO torrent at about 2.1 GB/s; the DHT
message is a `get_peers` response with eight IPv4 nodes, a token and one peer
value.

## Measured changes

| Change | Benchmark | Before | After | Speedup |
|---|---|---|---|---|
| Bit access by index instead of materialising a 160-element bit slice (`NodeID.LeadingZeros`, path passed as ID + depth) | `btree/Build` | 1,560,000 ns, 4,319 allocs | 308,000 ns, 2,314 allocs | 5.1x |
| same | `btree/Closest` | 1,720 ns | 1,150 ns | 1.5x |
| Append-based `NodeAddr`/`NodeInfo` marshalling and exact preallocation in `marshalBinarySlice` | `dht/MarshalMsg` | 7,450 ns, 185 allocs | 6,770 ns, 164 allocs | 1.1x |

## How to run

```bash
source goenv.sh   # local GOPATH/GOCACHE, see goenv.sh
go test -run '^$' -bench . -benchmem -count 3 ./internal/protocol/dht/ktable/btree
```

Use `-count 3` (or more) before trusting a difference: a single run is noisy at
the few-percent level, and cross-package runs are much worse than that.
