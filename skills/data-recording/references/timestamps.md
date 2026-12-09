# Timestamps and clocks

## Clocks

- Monotonic clock: never goes back, may stop in sleep depending on the source; use it for
  intervals, timeouts and ordering (`time.monotonic_ns()`, `CLOCK_MONOTONIC`, a free-running
  device tick).
- Wall clock: set by a user, NTP or a phone; jumps forward and back. A label, never a
  duration.
- Device ticks wrap: store them widened (64 bits), or count wraps; compare with wrap-safe
  arithmetic.

## What to store

- Per block of samples: device tick of the first sample, sample count, source sequence. Per
  sample time is `t0 + index / measured_rate`.
- Per received record: host receive time (UTC) and host insert time as well as the device
  time. A device given the time after reconnecting may restamp what it held; only the host
  times show that.
- File each measurement under the time it was measured, not when it arrived: backlogs arrive
  late.
- UTC in storage, ISO 8601 with an explicit offset in files (`2026-03-01T08:00:00.000Z`).
  Local time only on screen, converted with a time-zone database (`zoneinfo`), never with a
  fixed offset: daylight saving changes it twice a year, and local times repeat once a year.

## Device time

- A device without a battery-backed clock boots with no time: mark records "time unknown"
  (a flag, or 0), never a default date that looks real; never a value that wraps to the top
  of the range.
- Persist the last known instant so time never goes backwards after a reboot; do not claim
  the gap was measured.
- Set the device calendar once, and guard its init from resetting it at each boot.
- When the host changes the time (time zone, daylight saving, manual set), push it to the
  device; a device that asks only at boot stays wrong.

## Drift and offset

- Crystals drift by tens of ppm, more with temperature: about a second a day at 10 ppm.
- Estimate the device-to-host offset as the smallest (receive time - device time) over a
  window: the smallest has the least transport delay. Accept a lower estimate at once,
  a higher one only once it persists (a backlog looks like a sudden higher delay).
- Fit the drift (slope) over a long run against one reference before aligning two devices;
  the analysis side is in `measurement-analysis`.

## Sources

- https://docs.python.org/3/library/time.html#time.monotonic_ns
- https://docs.python.org/3/library/zoneinfo.html
- https://www.rfc-editor.org/rfc/rfc3339
- https://man7.org/linux/man-pages/man2/clock_gettime.2.html
