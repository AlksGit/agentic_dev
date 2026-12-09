# No-loss streaming, backlog and timestamps

Read with the `Framing over notifications`, `No-loss streaming` and `Clock and timestamps`
sections of `SKILL.md`. Examples below are invented.

## Example stream message

```
offset size field
0      1    type            (e.g. 0x20 = stream data)
1      1    flags           (bit 0 backlog, bit 1 last of burst, bit 2 more waiting)
2      4    sequence        u32, per boot, never reused within a boot
6      2    boot id         u16, from a counter kept in flash, +1 per boot
8      8    timestamp       u64, µs of the device clock at the first sample
16     2    sample count
18     ..   samples         fixed-width, as the capability declares
```

- 18 bytes of header on a 244-byte payload (MTU 247) is 7 %: count it in the budget.
- Keep the header the same for live and backlog messages; one flag tells them apart.

## Acknowledgement and rewind

- The app acknowledges the highest contiguous sequence it has stored (written to its
  database), not the highest received: a hole is acknowledged only once filled or given up.
- Acknowledge every N messages or every T ms, whichever comes first (for example 32 or
  500 ms); a per-message acknowledgement costs uplink packets and power.
- A gap seen by the app (sequence jumps) triggers a rewind request: "resend from n". The
  device resends from its store, or answers with the oldest sequence it still has, and the
  app records the loss as counted, with its time span.
- The device frees store space only on acknowledgement; the store's high-water mark and its
  drops are counters readable over the protocol.
- A window of unacknowledged messages bounds how far the device runs ahead; when the window is
  full, the device stops sending and keeps measuring into its store.
- On a new boot id, the sequence restarts; the app acknowledges per (boot id, sequence).

## Why the link layer is not enough

- The link-layer acknowledgement says the peer's controller got the packet. The host on a
  phone or PC keeps acknowledging after the application died or was killed, until the
  supervision timeout ends the connection: everything sent meanwhile is gone without error.
- "Notify returned success" means queued to the local controller; it does not even prove
  the packet went out.
- A device that streams to a central nobody reads keeps succeeding: an application heartbeat
  (or the acknowledgements themselves) is the only proof somebody is there.

## Backlog after a disconnection

- During an absence the device keeps data in its store, oldest first, with the stated policy
  when full (keep oldest or keep newest: a decision).
- On reconnection, send live data first and drain the backlog in the remaining capacity:
  draining first makes the live view lag by the whole backlog.
- Drain at the rate the link carries, not as fast as the store reads: the radio side has
  little buffer, and a burst that overruns it is lost after surviving the absence.
- The device says what it holds (count, oldest timestamp) so the app shows progress and
  knows when the backlog is done.
- The app files each message by its timestamp, so the order of arrival does not matter.
- A device the app holds back ("no room") polls again within milliseconds for a short time,
  then backs off: a fixed slow poll wastes half the capacity; a fast poll forever drains the
  battery when nobody comes.
- Only data waits. A request the device needs answered (time, settings) goes out even when
  data is held, or the device never learns the app is back.

## Clock synchronisation

- The app writes its wall-clock time (UTC, µs or ms since the epoch) at every connection; the
  device answers with its own clock at reception, so the app measures the offset.
- One-shot sync error is half the round trip at best; take several samples and keep the one
  with the shortest round trip (as NTP does) when sub-connection-interval accuracy matters.
- Record offset per connection: a crystal at 20 ppm drifts about 1.7 s a day. Without a
  resync, long sessions accumulate it.
- A device without a clock across power loss resumes from the last saved value (saved on a
  coarse cadence) rather than restarting at a fixed instant: two sessions with the same start
  time overlap in the database.
- Settings and clock can both be pending; settings first (a stale timestamp is a smaller wrong
  than an unconfigured sensor), then the clock on the next exchange.
- Keep the device's raw timestamp next to the corrected one; never rewrite stored data.

## State resync

- The device holds its configuration (versioned) and answers it on request; the app is not
  the only copy.
- A change made on the app while the device is connected is pushed at once; one made while it
  is away is pushed at reconnection. The device announces "something is waiting" in its
  acknowledgements when the protocol is device-initiated.
- On a changed boot id, the app re-reads everything: settings, clock, store state.

## Sources

- https://interrupt.memfault.com/blog/ble-throughput-primer
- https://punchthrough.com/maximizing-ble-throughput-on-ios-and-android/
- https://www.rfc-editor.org/rfc/rfc5905 (NTP: offset and round-trip filtering)
- https://academy.nordicsemi.com/ (Bluetooth Low Energy Fundamentals, data exchange lesson)
- https://docs.zephyrproject.org/latest/connectivity/bluetooth/api/gatt.html
