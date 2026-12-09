---
name: inter-mcu-link
description: Domain knowledge for a link between two microcontrollers or two cores (UART, SPI, I2C, shared-memory IPC) - framing, CRC, acknowledgements and retries, flow control, peer-reset detection, versioning, DMA reception, a protocol core tested on the host, counters and logs on both ends, throughput margin. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when designing, writing, framing or reviewing either end of such a link.
---

# Link between two MCUs or cores

Project facts (the bus, the pins, the baud rate, the message types, which side initiates)
live in the link's protocol document and the host `CLAUDE.md`; this skill holds what is true
for any such link. Chip specifics are elsewhere: see `embedded-stm32` and `embedded-zephyr`.

## One written contract

- The wire format lives in one versioned document next to the code: frame layout, every
  type, every field with offset, size and endianness, the exchange rules, the timeouts.
- Both ends build from one shared protocol core when they can; when they cannot, the second
  implementation is tested against the same literal frames.
- Serialise field by field, little-endian, fixed width; never `sizeof` or a struct over the
  wire: enum width and padding differ between compilers.
- A change to the format changes the protocol version and both ends together: a decision.

## Framing

Read `references/framing.md` when choosing or writing the framing or the CRC.
- On a byte stream (UART), delimit frames by byte stuffing (COBS, SLIP or an HDLC-style
  escape): the receiver resynchronises at the next delimiter after any error.
- A frame: delimiter, length, sequence, type, payload, CRC; CRC over the unstuffed bytes.
- Size every buffer for the largest frame after stuffing, and test the maximum-length frame:
  an off-by-one there passes every short frame.
- On SPI or I2C with fixed transfers, a header with length and CRC replaces stuffing; the
  slave's "nothing to send" answer is a defined frame, not a bus of `0xFF`.
- Over shared-memory IPC, use the platform's channel (mailbox, ring buffer, OpenAMP/RPMsg,
  Zephyr IPC service); framing is then the endpoint's, the version check still yours.
- The receiver refuses a length beyond its buffer, an unknown type, a bad CRC; each refusal is
  counted, never silent.

## CRC

- Name the exact catalogue variant (for example CRC-16/IBM-3740, also called CCITT-FALSE):
  polynomial, init, reflection, final XOR. Test it against the catalogue's check value.
- Choose its width from the longest frame and the Hamming distance needed (Koopman's tables);
  a CRC-16 is fine for short frames on a board, a CRC-32 for long blocks or firmware images.
- Table-driven at high rates: the bitwise loop becomes visible in every exchange time.

## Exchange, acknowledgement, retries

Read `references/reliability.md` when writing acknowledgements, retries, flow control or the
link state.
- One side initiates; each data frame gets an ACK or a NACK echoing its sequence. An answer
  with another sequence is stale: count it and ignore it.
- The timeout comes from the measured exchange time with a margin (a few times it), never a
  round guess: every lost frame costs one timeout of silence.
- A bounded retry count, then a failure reported to the layer above; counters for resends
  after timeout, after NACK, and stale answers.
- The acknowledgement says what became of the payload (kept, or refused for lack of room),
  not only that the bytes arrived: "received" reported as "delivered" loses data.
- The acknowledgement can carry a flag "something waits for you" so the initiating side
  polls; with no data to send, an empty frame on an idle period keeps that answer current.
- Only data waits for room; requests and replies always go, or the link deadlocks.

## Flow control

- Say who can be overrun and how it says stop: a hardware line (RTS/CTS, a ready or hold
  GPIO), a credit count, or a "hold" answer in the acknowledgement.
- After a hold, poll again fast for a short time, then back off: a slow fixed poll halves the
  throughput, a fast poll forever wastes power when the far side is gone.
- The decision to hold is taken where data is queued, before it is taken out; a transport
  that holds a frame in flight blocks every frame behind it.
- Queues between the link and the next hop are sized for a burst at full link rate.

## Peer reset and versioning

- A hello at start-up carries protocol version, capabilities and a boot id (a counter kept
  across resets); the link is up only after it is answered.
- A changed boot id means the peer restarted: resend its settings, its clock, and every state
  it lost; never assume a running peer kept what it was told.
- Link state (down, up) is readable at any time and delivered to a late subscriber: a state
  reached before someone subscribed must not be lost.
- A link with no answer for a set time is down; the layer above sees it, the link keeps
  trying to come back.

## Reception and timing

Read `references/reliability.md` when writing a DMA receiver or a recovery path.
- At high baud rates receive by DMA into a ring or double buffer with an idle-line timeout;
  one interrupt per byte overruns while the other code holds interrupts.
- Restart reception after any line error or stop, from a thread, and count it; a receiver
  that stops for good is the most common way such a link dies.
- Derive the baud rate from the clock actually running; check the divider error on both ends
  and keep the clock source accurate enough (a crystal at the higher rates).
- Keep CRC and parsing out of the interrupt when they delay the answer; hand the frame over.
- Signal integrity: fast edges on neighbouring lines cause framing errors; check them before
  blaming the protocol.

## Testing and logging

- The protocol core (framer, parser, sequence, retry and hold logic) has no OS or driver
  dependency and is tested on the host: literal bytes, every length up to the maximum, a
  corrupt byte at each position, a truncated frame, garbage between frames.
- Both ends count the same events (frames sent, received, refused by reason, resends, stale
  answers, line errors, restarts, drops) on each side of every hop, readable without a debugger
  when possible.
- A small ring journal of time-stamped link events on each side finds what counters cannot.
- Time each exchange (frame on the wire, far side's answer, wake-up) with a cycle counter when
  the wire cannot be probed; a logic analyser with a protocol decoder when it can.
- Throughput: measure saturation (frames per second offered against carried) and keep the
  needed rate well under it, with the margin stated.

## Demander

- The bus, the baud rate or clock, the framing, the CRC, the frame size limit.
- Which side initiates, the timeouts, retry counts, poll periods and the hold policy.
- A wire-format change, a version bump, and how old and new peers coexist.
- Queue sizes, what is dropped when full, and the throughput margin.
- Hardware flow control or a ready line (a board change).

## Refus automatique

- A wire format not in the protocol document, or a struct or `sizeof` sent as is.
- A frame without length check or CRC; a CRC with no named variant or check-value test.
- A wait with no timeout, a retry with no bound, a refusal or a drop with no counter.
- An acknowledgement counted as delivery when the far side may have dropped the payload.
- A receiver never restarted after an error; parsing or CRC in an interrupt that delays the
  answer without measurement.
- No peer-reset detection: state assumed kept across the peer's restart.
- A protocol core change without host tests at the maximum frame length.
