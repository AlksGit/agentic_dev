# Throughput budget and connection parameters

Read with the `Throughput budget` section of `SKILL.md`. Stack-side settings (Kconfig, MTU and
data-length symbols, notify errors) are in `embedded-zephyr`; Android's MTU and priority calls
are in `android-kotlin`.

## The parameters and who sets them

- Connection interval: 7.5 ms to 4 s in 1.25 ms steps. The peripheral requests a range; the
  central decides.
- Peripheral latency: connection events the peripheral may skip. Saves power, delays the
  first packet after an idle period.
- Supervision timeout: the link is declared lost after this silence. Must exceed
  (1 + latency) × interval × 2 by the specification.
- ATT MTU: largest ATT packet, negotiated, the smaller side wins (default 23, max 517; an
  attribute value is at most 512 bytes).
- Data length (DLE): link-layer payload, 27 bytes by default, up to 251.
- PHY: 1M, 2M (twice the bit rate, shorter range) or Coded (S=2 500 kbit/s, S=8 125 kbit/s,
  longer range).
- Packets per connection event: set by both controllers and the phone's scheduler, not by
  the application; the More Data bit shows who ends an event.

## Overheads to count

- L2CAP header 4 bytes per packet; ATT notification header 3 bytes (opcode, handle).
- A notification of `MTU − 3` bytes with MTU 247 fills one 251-byte link-layer payload: no
  fragmentation. A larger MTU than data length is split over several packets.
- Each packet costs its air time plus 150 µs inter-frame space plus the peer's empty packet.
- Your own message header (type, sequence, timestamp) comes out of the payload.

## Budget method

1. Bytes per second at the highest setting the app can choose, per device, with your header.
2. Messages per second = that / payload per message (`MTU − 3` minus header).
3. Capacity = measured messages per second on the slowest target phone, at the parameters
   it actually grants, with the screen off and the app in the background.
4. Keep a margin (for example need ≤ 50 % of capacity) for retransmissions, backlog drain and
   radio noise; state it in the protocol document.
5. The app refuses a setting whose message rate exceeds the budget, and says why.
6. Several devices on one central share its radio time: divide the capacity.

## Orders of magnitude (from published measurements, check on your targets)

- 1M PHY, 27-byte packets: about 380 kbit/s raw link layer at best, much less above GATT.
- 1M PHY with DLE (251 bytes): about 800 kbit/s raw; 2M PHY with DLE: about 1.4 Mbit/s raw.
- An older phone with 185-byte MTU, no DLE, 7 packets per 15 ms interval: about 12 kB/s.
- Phones vary by model and OS version more than by specification: measure each target.
- A longer interval filled with packets can beat a shorter one with idle gaps: try the
  interval range, do not assume the minimum is fastest.

## Phone constraints

- Apple's accessory guidelines (checked by secondary sources, read the current edition): a
  minimum interval of 15 ms (11.25 ms with HID), supervision timeout above
  interval max × (latency + 1) × 3. A request outside the rules may be refused.
- Android picks its interval from the app's connection priority; a balanced priority gives a
  longer interval than a burst needs (see `android-kotlin`).
- Phones cap packets per connection event (published figures range from 4 to 7 depending on
  the OS version and chipset): with that cap, interval and payload size set the rate.
- Desktop stacks (Windows, Linux, macOS) expose fewer controls; measure the PC client too.

## Measuring

- Count on both ends: messages sent, notify errors, messages received, sequence gaps. A rate
  without the loss count is not a measurement.
- Log the granted parameters (interval, latency, timeout, MTU, data length, PHY) at each
  connection and on each update, on the device.
- Run long enough to include phone background behaviour (screen off, power saving) and
  reconnections; minutes on a desk hide both.
- Measure current with the chosen parameters; a short interval with no latency costs power on
  both sides even when idle.
- A sniffer shows packets per event and who stops the event (see `testing.md`).

## Sources

- https://interrupt.memfault.com/blog/ble-throughput-primer
- https://docs.silabs.com/bluetooth/8.3.0/mobile-apps-suitable-connection-parameters
- https://developer.apple.com/library/archive/qa/qa1931/_index.html
- https://developer.apple.com/accessories/ (Accessory Design Guidelines, Bluetooth chapter)
- https://www.bluetooth.com/specifications/specs/core-specification/ (Vol 6 Link Layer, Vol 3 ATT)
- https://punchthrough.com/maximizing-ble-throughput-on-ios-and-android/
- https://academy.nordicsemi.com/ (Bluetooth Low Energy Fundamentals, throughput lesson)
