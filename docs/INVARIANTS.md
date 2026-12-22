# Implicit invariants

Properties the code relies on but never asserts, with the evidence gathered so
far. Each entry is one of:

- **checked** – encoded in a test that runs on every `go test` (see the linked
  file); a change that breaks the invariant fails the suite.
- **counterexample, fixed** – a test found a real violation; the fix and the
  test are in the same commit.
- **counterexample, open** – a violation was reported and not yet reproduced or
  fixed; treat it as a hypothesis until a test proves it.
- **reported** – claimed by an audit of the code but not yet reproduced by a
  test. Do not rely on it.

## Go

> Some entries describe code that the cleanup later deleted (`internal/maps`,
> `internal/model` date/duration/year/video helpers, `Torrent.fileSearchStrings`).
> They stay here as the record of what was found; the code is in git history.

### Routing table (`internal/protocol/dht/ktable/btree`)

| Invariant | Evidence |
|---|---|
| `Closest(id, n)` returns the `min(n, Count())` nearest nodes by XOR distance, in ascending order, without duplicates. | **counterexample, fixed**: the backfill from the less-preferred subtree assumed all-zero target bits and could return a farther node first (`d403c44`, `property_test.go`). |
| `Bits.Cmp` is a total order matching big-endian byte order on distinct values, and returns 0 for equal values of any shape. | **counterexample, fixed**: equal all-zero sequences panicked with a slice out of range (`62c1bc4`, `cmp_property_test.go`). |
| `Put` is the only way a node enters the table: `PutRejected` implies absent, `PutAlreadyExists` implies present, `Drop` returns whether the node was present, and `Count` equals the exact set size. | **checked** by the model test (`property_test.go`). |
| `Has`, `Count` and `Closest` always agree with each other after any sequence of `Put`/`Drop`. | **checked** by the model test (`property_test.go`). |
| A leaf's tree depth equals its stored path length, and every node below a branch shares that branch's bit prefix. | **checked** by the model test indirectly (a violation makes `Closest` disagree with the brute-force sort). |
| `NodeID.GetBit(i)` requires `i < len(id)*8`; callers must never index bit 160. | **reported**: `branchNode.has` indexes without a bound check; only reachable with malformed IDs, which the callers never produce. |

### Pipeline concurrency (`internal/concurrency`)

| Invariant | Evidence |
|---|---|
| Closing the input of a `BatchingChannel` delivers every item exactly once, in order, in non-empty batches of at most `maxBatchSize`, then closes the output. | **counterexample, fixed**: the receive case used a bare `break`, so a closed input spun forever and the output never closed (`e6773c4`, `batching_channel_test.go`). |
| `BufferedConcurrentChannel.Run` returns when the context is cancelled; in-flight handlers are not waited for and buffered items are dropped. | **reported** (documented behaviour, no test). |

### Nullable columns (`internal/model`)

| Invariant | Evidence |
|---|---|
| Every `Null*` scanner accepts every shape the MySQL driver can deliver for its column and never panics on anything. | **checked** for `NullString` (`[]byte`), all scanners no-panic (`null_property_test.go`). |
| `Value()` then `Scan()` round-trips losslessly for `NullUint64`, `NullUint` and `NullFloat32`, including values above `MaxInt64`. | **checked** (`null_property_test.go`). |
| `Scan` failure leaves the value field at its zero value (a reused destination must not return stale data). | **reported**: most scanners only clear `Valid`; `NullBool` also cannot scan the `int64` the driver returns for `tinyint(1)`. |
| `Date.IsValid()` implies `Date.Time()` is the same calendar day. | **counterexample, fixed**: February only checked `year%4`, so 1900-02-29 was accepted and normalized to March 1 (`e466a4b`, `date_property_test.go`). |
| `DateRange` constructors return ordered ranges, and an out-of-range month is rejected instead of normalized. | **reported**: `NewDateRangeFromMonthAndYear` can produce `Start > End`, and month 13 normalizes. |
| `Duration` round-trips through the database for whole seconds; sub-second values are truncated. | **reported**, by construction (`duration.go` divides by `time.Second`). |

### Logging (`internal/logging`)

| Invariant | Evidence |
|---|---|
| `Write` after `Close` succeeds as a no-op, `Close` is idempotent, `Sync` flushes without closing, and every byte written before the first `Close` is on disk. | **counterexample, fixed**: `Sync` closed the file without clearing it, so the next write or close failed (`4b53b6e`, `file_rotator_test.go`). |

### DHT protocol (`internal/protocol/dht`, `internal/bloom`)

| Invariant | Evidence |
|---|---|
| `addrPortToSockaddr` chooses the sockaddr family from the *unmapped* address, so an IPv4-mapped IPv6 endpoint reaches an AF_INET socket, and round-trips. | **checked**: fails without the `Unmap` of f236130 (`socket_unix_property_test.go`). |
| The BEP 33 scrape filter maps byte-for-byte big-endian into the bloom words, keeps its population estimate and never loses bits. | **checked** (`internal/bloom/property_test.go`). |
| A bloom filter never reports a false negative for an element that was added. | **checked** (`internal/bloom/property_test.go`). |
| `NodeAddr.UnmarshalBinary` and `NodeInfo.UnmarshalBinary` return an error, not panic, for short or malformed input. | **reported**: both slice without a length check (`nodeaddr.go`, `nodeinfo.go`). |
| `Msg` with `y=q` carries `A`, `y=r` carries `R`, `y=e` carries `E`. | **reported**, no in-package validation. |

### Full-text search (`internal/database/fts`)

| Invariant | Evidence |
|---|---|
| `AppQueryToTsquery` always emits a parseable tsquery: no leading, trailing or adjacent binary operators, balanced parentheses. | **checked**, and verified to fail on the code before `0486d0e` (`tsquery_property_test.go`). |

### Migrations (`migrations`)

| Invariant | Evidence |
|---|---|
| Every embedded migration has exactly one `+goose Up`, at most one `Down`, no `Up` after `Down`, and balanced statement markers. | **checked** (`migrations_test.go`); the violation broke fresh-DB bootstrap in `a4c0580`. |

### Repository workers and blocking (`internal/worker`, `internal/blocking`, `internal/health`, `internal/ktable`)

| Invariant | Evidence |
|---|---|
| The worker registry never reports a worker as stopped while it is running, and a failed `Stop` is retried. | **reported**: partial start has no rollback, failed stop keeps `started=true`. |
| `Block(h)` twice produces one row, and a failed flush leaves the in-memory buffer and filter unchanged. | **reported**: relies on buffer-before-filter ordering and commit-before-mutate. |
| `health.Checker.Stop` is safe before `Start` and concurrent with it. | **reported**: `Stop` reads `cancel` without the lock and it is nil before `Start` (panic). |
| `ktable.keyspace.items` and the btree never diverge, so `GetClosest` never misses an item. | **reported**: `drop` deletes from `items` before checking the btree result. |

### Collection helpers (`internal/maps`, `internal/slice`)

| Invariant | Evidence |
|---|---|
| `InsertMap.Keys()` returns a copy, not the internal slice; `Set` on the zero value does not panic. | **reported**: `Keys` returns the internal slice and `Set` writes to a nil map. |
| `slice.Insert`/`Remove` return a slice that shares the backing array with the input, so the input must be discarded. | **reported**, by construction. |

## Python (`dht-classification`)

The classifier has no formal spec checker; `SPEC.md`/`spec.yml` are the
reference. The audit compared `classify.py` against them and against
`examples.jsonl`.

| Invariant | Evidence |
|---|---|
| `classify` is deterministic, pure, schema-valid, and keeps `info_hash`; `compact` always emits 12 numeric/hex columns. | **checked** (`test_classify.py`, 59 cases). |
| An empty evidence list implies `score == 0`, and adult/quarantine decisions always cite a rule. | **checked** on the example corpus (`test_classify.py`). |
| `preprocess` is idempotent on the name, `token_overlap` is symmetric and bounded, `pick_main` returns one of its inputs, and `repair_mojibake` is idempotent. | **checked** over random inputs (`test_properties.py`). |
| The `decisive` rule set matches the spec (the code adds A1/A7/A8, which disables the whole negative section). | **reported** with a concrete counterexample; not yet verified by a test. |
| `confidence` equals `min(0.99, 0.55 + 0.07*score)` except for decisive rules. | **reported**: the code rounds to 0.95 for every decisive decision. |
| Quarantine indicators match with the same word boundaries as the spec (glued forms such as `2013pthc` are missed). | **reported**. |
| The CJK minor-context words (`小学生`, `萝莉`, ...) trigger quarantine like their Latin counterparts. | **reported**: they do not. |
| A1/A4/A6/N* evidence only comes from the field the spec assigns it to. | **reported**: several rules read `text_l` (name + paths) while reporting `field: name`. |
| `examples.jsonl` labels agree with the classifier. | **reported**: 23 of 29 disagree, 5 of them on the class itself. |

## How to extend this

1. Write the property as a test that fails on a plausible implementation.
2. Run it; if it passes, the invariant is now **checked**.
3. If it fails, minimise the counterexample, decide whether the code or the
   invariant is wrong, fix one of them and keep the test.
4. For concurrency invariants, add a TLA+ spec under `specs/` and check it with
   TLC (or the bounded exhaustive checker when TLC is unavailable).
