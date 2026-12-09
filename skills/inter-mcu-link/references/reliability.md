# Acknowledgements, flow control, reception and recovery

Read with the `Exchange`, `Flow control`, `Peer reset` and `Reception` sections of
`SKILL.md`. Numbers below are examples to show the method, not targets.

## Timeouts from measurement

- Measure one exchange end to end: frame on the wire, far side's parse and answer, answer on
  the wire, initiator waking up. Split it into those parts with a cycle counter on each side.
- Example: 40 bytes at 1 Mbaud 8N1 is 0.4 ms on the wire; an exchange measured at 3.5 ms
  calls for a 10 ms timeout, not 50: each lost frame costs one timeout of silence.
- Wire time per byte is 10 bit times for 8N1; at 115200 baud a 200-byte frame takes about
  17 ms. Compute it before choosing the baud rate.
- Re-measure after any change of baud rate, clock, optimisation level or interrupt priority.
- The debug probe may switch the cycle counter off when it disconnects: re-enable it before
  each measurement.

## Acknowledgement semantics

- Three answers are not enough: ACK (received and kept), NACK (corrupt, resend), and a
  refusal "received, no room, keep it and try later". Reporting the third as success empties
  the sender's store into nowhere.
- The initiator treats a refusal as "keep the data", never as "link lost".
- A response to a request travels in the ACK's payload or as its own frame; decide once.
- Sequence numbers: the initiator increments per new data frame, a resend keeps the number,
  the receiver drops a duplicate it already kept but acknowledges it again.
- The "something waits for you" flag in an acknowledgement is how a passive side reaches an
  initiating one; a new kind of pending item must also raise it, or the initiator never asks.
- When several items wait, the order matters: name it (for example settings before clock).

## Flow control

- Hardware flow control (RTS/CTS) stops bytes at the UART; it does not stop a queue
  overflowing further on. Application flow control (credits, hold flag) is still needed when
  the far side forwards to a slower hop (a radio, a flash).
- The far side tells its room in each answer; the initiator remembers it and the producer asks
  before taking data out of its queue. Nothing is held in flight.
- An initiator that waits for "room" before sending must still send something (an empty
  frame) when idle, or neither side moves again.
- A burst after an absence is the worst case: the far side's queue must hold several frames at
  full link rate, or the backlog that survived the absence is lost on the way out.
- A refusal that drops data is counted on the side that drops it; lost must equal counted.

## DMA reception

- Circular DMA into a ring (or two buffers handed out in turn), with half, full and idle-line
  events; the parser consumes what arrived, in order, from a thread or a queue.
- Chip specifics (STM32 circular DMA and cache, nRF UARTE byte counting, 8-bit length
  registers, restart from a thread): see `embedded-stm32` and `embedded-zephyr`.
- A driver may keep stale byte counts after an error or a stop: frames then arrive shifted or
  corrupt. Check the vendor driver's errata and the SDK's fixes; carry a patch with a build
  guard when needed.
- Watch for a receiver that stops reporting while asking for buffers: after a few refusals in
  a row, stop reception outright, start it from scratch, and count it.
- Never restart reception from the callback that reports it stopped; schedule it.

## Clocks and signals

- Baud error: both ends' dividers from their real clocks; keep the sum of both errors well
  inside the UART's tolerance (about ±2 % total for 8N1 at 16× oversampling, less at 8×).
  An internal RC oscillator between radio events can drift close to that: keep the crystal on.
- A baud rate change is made on both ends at once, behind the version check.
- Framing errors that appear only when another bus is active point at crosstalk: lower the
  edge rate of the neighbouring lines.
- Line errors are counted by kind: overrun (reception too slow), framing (baud or noise),
  parity, break (a peer in reset or a cable off), stop without reason.

## Peer reset and link state

- Boot id: a counter in non-volatile memory (or retained RAM plus a reset-cause check)
  incremented at each boot, sent in the hello and readable on request.
- On a new boot id: resend settings and time, discard the old sequence state, mark data on
  both sides of the reset so timestamps from two boots never mix.
- Link up only after the hello is answered; down after a timeout of unanswered frames.
- Subscribing to link state returns the current state at once, then changes: a peer that
  answers within milliseconds can bring the link up before the upper layer subscribes.
- A peer that resets mid-frame leaves a partial frame: the delimiter and CRC discard it; never
  wait for the rest of a frame without a timeout.

## Logging both ends

- The same counters on both ends, with the same names, readable over the debug port or a
  diagnostic command: frames sent, received, refused (CRC, length, type), resends (timeout,
  NACK), stale answers, line errors by kind, receiver restarts and failed restarts, drops by
  reason, queue high-water marks.
- Counters at each hop (into the link, out of the link, into the next hop) show where data
  disappears.
- A ring journal of the last N link events (event, sequence, timestamp) on each side; with
  aligned timestamps the two journals read as one trace.
- Counters added to find a bug stay: they find the next one.

## Throughput margin

- Offer a rising load and plot frames per second carried against offered; saturation is
  where carried stops following. Keep the needed rate at a stated fraction of it.
- The slowest hop sets the rate: a fast link feeding a slow radio saturates on the radio.
- Measure with the release optimisation level and the real interrupt load (radio on, other
  buses active).

## Sources

- https://interrupt.memfault.com/blog/ (firmware debugging and testing articles)
- https://docs.zephyrproject.org/latest/hardware/peripherals/uart.html
- https://docs.zephyrproject.org/latest/services/ipc/ipc_service/ipc_service.html
- https://www.analog.com/cn/resources/technical-articles/determining-clock-accuracy-requirements-for-uart-communications.html (total mismatch budget about ±2 to ±3.3 % for 8N1 at 16x)
- https://openamp.readthedocs.io/en/latest/
