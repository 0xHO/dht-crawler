---------------- MODULE BatchingChannel ----------------
\* A model of internal/concurrency.BatchingChannel: a producer sends
\* values, the channel accumulates them in a buffer and flushes a batch to
\* the consumer when the buffer reaches MaxBatch or when a tick fires.
\* Closing the input flushes the remainder and terminates.
\*
\* Checked with TLC for MaxSent = 3, MaxBatch \in {1, 2, 3}:
\*   java -cp tla2tools.jar tlc2.TLC -config BatchingChannel.cfg BatchingChannel
EXTENDS Naturals, Sequences

CONSTANTS MaxBatch, MaxSent

VARIABLES sent, input, buffer, output, closed

vars == <<sent, input, buffer, output, closed>>

TypeInvariant ==
    /\ sent   \in Seq(Nat)
    /\ input  \in Seq(Nat)
    /\ buffer \in Seq(Nat)
    /\ output \in Seq(Seq(Nat))
    /\ closed \in BOOLEAN

RECURSIVE Flatten(_)
Flatten(s) == IF s = <<>> THEN <<>> ELSE Head(s) \o Flatten(Tail(s))

\* Every value that was sent is delivered exactly once, in order, in
\* non-empty batches no larger than MaxBatch.
ExactDelivery ==
    /\ \A i \in 1..Len(output): Len(output[i]) > 0 /\ Len(output[i]) <= MaxBatch
    /\ Flatten(output) \o buffer \o input = sent

Init ==
    /\ sent = <<>>
    /\ input = <<>>
    /\ buffer = <<>>
    /\ output = <<>>
    /\ closed = FALSE

Send(v) ==
    /\ ~closed
    /\ Len(sent) < MaxSent
    /\ sent'   = Append(sent, v)
    /\ input'  = Append(input, v)
    /\ UNCHANGED <<buffer, output, closed>>

Receive ==
    /\ Len(input) > 0
    /\ Len(buffer) < MaxBatch
    /\ buffer' = Append(buffer, Head(input))
    /\ input'  = Tail(input)
    /\ UNCHANGED <<sent, output, closed>>

Flush ==
    /\ buffer # <<>>
    /\ output' = Append(output, buffer)
    /\ buffer' = <<>>
    /\ UNCHANGED <<sent, input, closed>>

Tick ==
    Flush

\* After close the buffered values are still delivered: the receive loop
\* drains a closed channel before it observes the close.
Close ==
    /\ ~closed
    /\ closed' = TRUE
    /\ UNCHANGED <<sent, input, buffer, output>>

Next ==
    \/ \E v \in 0..MaxSent-1: Send(v)
    \/ Receive
    \/ Tick
    \/ Close
    \/ (closed /\ Len(input) = 0 /\ Flush)

\* Once closed and drained, the buffer is eventually flushed.
EventualFlush == (closed /\ Len(input) = 0) ~> (buffer = <<>>)

FairSpec == Init /\ [][Next]_vars /\ WF_vars(Next)

====
