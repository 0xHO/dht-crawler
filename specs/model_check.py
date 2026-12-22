#!/usr/bin/env python3
"""Exhaustive checker for the BatchingChannel model in BatchingChannel.tla.

TLC is not installed on this machine, so this script explores the complete
reachable state space for small bounds instead (which is exactly what TLC does
for a finite model) and checks the same invariants.

Usage: python3 model_check.py
"""
from collections import deque

SPURIOUS = -1  # a value the channel never received


def flatten(batches):
    out = []
    for batch in batches:
        out.extend(batch)
    return tuple(out)


def successors(state, max_sent, max_batch, buggy, max_spurious):
    inp, buf, out, closed, next_value, spurious = state
    result = []

    if not closed and next_value < max_sent:
        result.append(("Send", (inp + (next_value,), buf, out, closed, next_value + 1, spurious)))
    if inp and len(buf) < max_batch:
        result.append(("Receive", (inp[1:], buf + (inp[0],), out, closed, next_value, spurious)))
    if buf:
        result.append(("Flush", (inp, (), out + (buf,), closed, next_value, spurious)))
    if not closed:
        result.append(("Close", (inp, buf, out, True, next_value, spurious)))
    if buggy and closed and not inp and spurious < max_spurious:
        # the old loop read a closed channel forever and buffered zero values
        result.append(("SpuriousReceive", (inp, buf + (SPURIOUS,), out, closed, next_value, spurious + 1)))

    return result


def explore(max_sent, max_batch, buggy=False, max_spurious=2):
    start = ((), (), (), False, 0, 0)
    seen = {start}
    queue = deque([(start, ())])
    states = 0
    terminal = 0
    while queue:
        state, trace = queue.popleft()
        states += 1
        inp, buf, out, closed, next_value, _ = state
        sent = tuple(range(next_value))

        if flatten(out) + buf + inp != sent:
            return states, ("ExactDelivery", state, trace)

        if closed and not inp:
            for batch in out:
                if not batch or len(batch) > max_batch:
                    return states, ("BatchBounds", state, trace)

        children = successors(state, max_sent, max_batch, buggy, max_spurious)
        if not children:
            terminal += 1
            if flatten(out) != sent or buf or inp:
                return states, ("LostValues", state, trace)

        for action, child in children:
            if child in seen:
                continue
            if buggy and flatten(child[2]) + child[1] + child[0] != tuple(range(child[4])):
                return states, ("ExactDelivery", child, trace + (action,))
            seen.add(child)
            queue.append((child, trace + (action,)))

    return states, terminal


def main():
    failures = 0
    for buggy in (False, True):
        for max_sent in range(6):
            for max_batch in (1, 2, 3):
                states, result = explore(max_sent, max_batch, buggy=buggy)
                if buggy:
                    if isinstance(result, tuple) and result[0] == "ExactDelivery":
                        print(f"buggy model  sent={max_sent} batch={max_batch}: counterexample after {states} states")
                        print(f"  trace: {result[2]}")
                        print(f"  final state: input={result[1][0]} buffer={result[1][1]} output={result[1][2]}")
                        break
                    failures += 1
                    print(f"buggy model  sent={max_sent} batch={max_batch}: NO counterexample (unexpected)")
                else:
                    if isinstance(result, tuple):
                        failures += 1
                        print(f"fixed model  sent={max_sent} batch={max_batch}: VIOLATION {result[0]}")
                        print(f"  trace: {result[2]}")
                    else:
                        print(f"fixed model  sent={max_sent} batch={max_batch}: {states} states, {result} terminal, all delivered")
            if buggy:
                break
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
