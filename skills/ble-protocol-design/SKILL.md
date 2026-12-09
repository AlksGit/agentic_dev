---
name: ble-protocol-design
description: Domain knowledge for designing the application protocol a Bluetooth LE device speaks with a phone or PC app over GATT (services and characteristics, framing over notifications, versioning, commands and acknowledgements, no-loss streaming, clock sync, throughput budget, security, reconnection, protocol tests). Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when designing, changing, framing or reviewing a GATT protocol or the code on either end that speaks it.
---

# Bluetooth LE application protocol

Project facts (the service UUIDs, the message types, the target phones, the measured
throughput) live in the protocol document and the host `CLAUDE.md`; this skill holds what is
true for any GATT protocol. Stack specifics are elsewhere: see `embedded-zephyr` for the
device side, `android-kotlin` for the Android client.

## One written contract

- The protocol lives in one versioned document: every characteristic, every message type,
  each field with offset, size, endianness, unit and range. Code on both ends follows it.
- Little-endian, fixed-width fields, serialised field by field; never `sizeof` or a packed
  struct over the wire: enum width and padding differ between target and host compilers.
- A change to the wire format is a version bump and a decision; an unknown field or type is
  counted and skipped, never a crash.

## Service and characteristic layout

- A 128-bit base UUID of your own for custom services; standard 16-bit services (Battery,
  Device Information) where they fit, so generic tools read them.
- Few characteristics, split by direction and pacing: commands in (write), responses and
  events out (notify), stream out (notify), a read-only info characteristic.
- Notifications for a stream, never indications: an indication waits a round trip per value;
  confirmation belongs in the application acknowledgement.

## Framing over notifications

Read `references/streaming.md` when designing a stream, its acknowledgement, its backlog or
its timestamps.
- One message per notification, sized from the negotiated MTU (`MTU − 3`, 20 bytes until
  the exchange completes), never from a constant; a message that cannot fit gets an explicit
  fragment header (index, last flag).
- Every message starts with a type and a sequence number; a stream message also carries a
  timestamp and a sample count, so loss and gaps are measurable on the receiver.
- A length field is bounded by what arrived; the rest is refused and counted.

## Versioning and capabilities

- The info characteristic carries firmware, protocol and hardware versions and the
  capabilities the device declares; the app reads it at every connection, before any command.
- A major mismatch stops with a message to the user; a minor one degrades: the app shows and
  sends only what the device declares. Keep a compatibility table in the protocol document.

## Commands and acknowledgements

- Every command carries a request id; the device answers it, as a notification, with the same
  id and a status: done, refused (with a reason), busy, unknown. A write result proves nothing.
- Long work is acknowledged at once and reported when done: never block the stack callback.
- The app sends one command at a time per device, with a timeout; on busy it retries a few
  times with a growing delay, then reports the failure.
- Commands are idempotent (set a value, never toggle it), or the device remembers the last
  request id: a retry after a lost answer must not apply twice.
- The app checks a setting against the link budget before sending it, and refuses with the
  reason a rate the link cannot carry.

## No-loss streaming

- Delivered means acknowledged by the application: the phone's host keeps acknowledging at
  the link layer after the app died, until the supervision timeout.
- 32-bit sequence numbers per boot; the app acknowledges the last contiguous sequence it
  stored and may ask to rewind; the device keeps everything unacknowledged in a bounded
  store, with a stated full-store policy, and counts what it drops.
- An application heartbeat: no message from the app for a set time and the device drops the
  link itself, rather than stream to a dead central.
- After a reconnection, live data first and the backlog behind it, marked, filed by the app
  by timestamp; the device says how much it holds, so the app shows progress.

## Clock and timestamps

- The app sets the device clock at every connection, not only at the device's boot.
- Each message carries a boot id (or clock epoch): timestamps from two boots never mix; a
  clock that cannot survive a reset resumes from its last saved value, never runs backwards.
- Record offset and drift per connection; correct in the app, keep the raw stamp.

## Throughput budget

Read `references/throughput.md` when sizing a stream, choosing connection parameters or
measuring throughput.
- Write the budget: bytes per second at the highest setting, header included, against the
  capacity measured on the slowest target phone, with a stated margin.
- The central decides interval, PHY, data length and packets per event: request, read back
  what was granted, log it, and plan for the worst target phone.
- Throughput and power are measured, never only computed; record both with the parameters.

## Security

Read `references/security.md` when choosing pairing, bonding or protecting commands.
- Choose the security level per characteristic from the threat (who must not read, who must
  not command) and write it in the protocol document.
- LE Secure Connections only for anything protected; Just Works encrypts but stops no active
  attacker. No secret in the protocol, the app or the image.
- Bond loss on one side is a normal case with a user path, not an error to hide.

## Reconnection and state resync

- One routine for first connection and reconnection: read info, check versions, subscribe,
  set the clock, push or read settings, resume from the last acknowledged sequence.
- Settings live on the device, versioned; the app reads them back after writing and
  re-reads everything when the boot id changed.
- A failed step (discovery, subscription, clock) is a failed connection: drop and retry.

## Testing

Read `references/testing.md` when writing protocol tests, a simulated device or a capture.
- The protocol core has no stack import, on both ends, and is tested on the build machine.
- Golden frames (real captures and edge cases) frozen with their decode; assert literal bytes.
- A simulated device runs the same core and injects drops, disconnections and reboots; loss
  is counted end to end: sent, acknowledged, stored, dropped.

## Demander

- A new service, characteristic, message type or field; any wire-format change; a version bump.
- The security level, pairing method and bonding policy; what a lost bond does.
- Connection parameters, PHY, MTU and the throughput margin; the target phones.
- The full-store policy, backlog order, heartbeat period and silent-central timeout.

## Refus automatique

- A wire format without its document entry, or a packed struct or `sizeof` sent as is.
- Data counted delivered on a notify or a write result, with no application acknowledgement.
- A stream message without sequence number or boot id, or sized from a constant MTU.
- A command with no request id, no timeout, or a non-idempotent retry.
- Legacy or Just Works pairing protecting commands or private data; a secret in source.
- A reconnection path different from the first connection; a half-connected state kept.
- A decoder change without golden frames; golden frames regenerated to make a test pass.
