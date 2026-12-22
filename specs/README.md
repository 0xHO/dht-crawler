# Formal models

Small TLA+ models of the concurrency invariants in `docs/INVARIANTS.md`, plus a
bounded exhaustive checker that runs without a TLA+ toolchain.

## BatchingChannel

Models `internal/concurrency.BatchingChannel`: the producer sends values, the
channel buffers them and flushes a batch when it is full or a tick fires, and
closing the input drains the buffer and terminates.

- `BatchingChannel.tla` – the specification (`ExactDelivery`: every sent value
  is delivered exactly once, in order, in non-empty batches no larger than
  `MaxBatch`; `EventualFlush` liveness under weak fairness).
- `BatchingChannel.cfg` – constants and properties for TLC.
- `model_check.py` – explores the complete reachable state space for
  `MaxSent <= 5`, `MaxBatch in {1,2,3}` and checks the same invariants, plus
  that every terminal state has delivered everything.

### Results (2026-12-22)

| Model | Bound | Result |
|---|---|---|
| fixed (current code) | `MaxSent <= 5`, `MaxBatch in {1,2,3}` | 18 configurations, 2–220 states each, no violation |
| buggy (pre-`e6773c4`: closed input spins and buffers zero values) | `MaxSent = 0`, `MaxBatch = 1` | counterexample `Close, SpuriousReceive` after 2 states |

### Running TLC

TLC is not installed on this machine (no `tla2tools.jar`). Once it is:

```bash
java -cp tla2tools.jar tlc2.TLC -config BatchingChannel.cfg BatchingChannel.tla
```

The Python checker is the fallback: for a finite model, exhaustive exploration
is equivalent to what TLC does, and it needs no Java.
