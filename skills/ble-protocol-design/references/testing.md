# Testing a GATT protocol

Read with the `Testing` section of `SKILL.md`.

## Protocol core

- Encode, decode, sequence tracking, acknowledgement windows and the backlog policy live in
  plain code with no Bluetooth import, on both ends (C on the device, the app's language on
  the client). The stack adapters only move bytes.
- Tests run on the build machine in seconds, in the check command of both projects.
- When the two ends are written in two languages, each is tested against the same golden
  frames: two implementations that only round-trip with themselves can be wrong together.

## Golden frames

- A table file (TSV, one frame per line): id, hex bytes, expected decode as text. Comments
  say where each frame came from: a capture (date, firmware version) or `synthetic-` for one
  built by hand.
- Include: each message type, each protocol version still supported, the maximum length,
  the minimum length, a declared length past the end, an unknown type, a wrong version.
- Expected decodes are computed once by an independent reference (a previous decoder, the
  specification by hand) and frozen. Never regenerated to make a test pass, never edited
  without a reason in the commit.
- The device's encoder is tested against the same frames, asserting literal bytes.
- A test checks one expected result exists per frame, so a frame added alone fails.

## Simulated peripheral

- A simulated device implements the protocol core with a fake sensor source: the app, its
  storage and its UI are tested and demonstrated without hardware.
- Only in debug builds; it must not be reachable in a release build.
- It can inject faults on demand: drop a message, duplicate one, disconnect, reboot (new boot
  id), answer busy, stall acknowledgements, shift its clock. Each fault has a test.
- A desktop script (Python with a BLE library, or the vendor's desktop tool) can act as the
  central against the real device for scripted bench tests.

## Loss and reconnection tests

- End-to-end counts at every step: produced, stored on the device, sent, notify errors,
  received, acknowledged, stored in the app, dropped (by reason). Lost must equal counted.
- Scripted absences: turn off the phone's Bluetooth, kill the app, walk out of range, reset
  the device. Each has a different signature; test each, they fail differently.
- Killing the app often leaves the phone's host holding the link; the device sees no
  disconnection until the supervision timeout or its own heartbeat timeout.
- Some phones keep Bluetooth LE on for background scanning when the user turns Bluetooth off
  in the quick settings: check the absence really happened.
- Long runs (hours, screen off, battery saving) on each target phone; a short desk test misses
  background throttling.

## Sniffers

- A sniffer (nRF Sniffer for Bluetooth LE on a Nordic dongle or kit, with Wireshark; or a
  commercial analyser) shows advertising, connection parameters, PHY and data-length updates,
  packets per event, the More Data bit, ATT errors and retransmissions.
- It must catch the connection request to follow a link: start it before connecting, and
  select the device to follow.
- Encrypted links: the sniffer decrypts only if it saw the pairing or is given the key. Legacy
  passkey: enter the passkey. LE Secure Connections: use the debug keys mode in a test build,
  or give the LTK (logged by a debug build only).
- A single-radio sniffer misses packets on a busy link: use it for structure and timing, not
  for counting loss; the application counters count loss.
- Phone-side logs: the Android HCI snoop log and the iOS Bluetooth logging profile show what
  the phone's host did; read them with Wireshark.

## Sources

- https://docs.nordicsemi.com/bundle/nrfutil/page/nrfutil-ble-sniffer/guides/common_sniffing_actions.html
- https://academy.nordicsemi.com/ (Bluetooth Low Energy Fundamentals, Lesson 6 sniffer exercises)
- https://source.android.com/docs/core/connect/bluetooth/verifying_debugging
- https://developer.apple.com/bug-reporting/profiles-and-logs/ (Bluetooth profile)
- https://www.wireshark.org/docs/dfref/b/btle.html
