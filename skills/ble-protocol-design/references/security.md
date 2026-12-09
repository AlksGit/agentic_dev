# Pairing, bonding and protecting a GATT protocol

Read with the `Security` section of `SKILL.md`. Stack calls are in `embedded-zephyr` (device)
and `android-kotlin` (bonding on Android).

## Levels (LE security mode 1)

- Level 1: no security. Level 2: encrypted, unauthenticated pairing (Just Works).
- Level 3: encrypted, authenticated pairing (passkey, numeric comparison, out of band).
- Level 4: authenticated LE Secure Connections with a 128-bit key. "Secure Connections Only"
  mode refuses anything below.
- A characteristic's permission (encrypt, authenticate) makes the stack refuse access until
  the link reaches it; the client then pairs, or fails.

## Choosing a method

- LE Secure Connections (Bluetooth 4.2+) uses ECDH: a passive listener cannot derive the key.
  Legacy pairing's Just Works and passkey keys can be cracked from a captured pairing.
- Just Works: no protection against an active man in the middle. Fine for data that is not
  sensitive on a device with no display or keys; never for commands that change behaviour.
- Numeric comparison needs a display and a yes/no input on both sides; passkey entry needs a
  display on one side and a keypad on the other; out of band needs another channel (NFC, a
  code printed on the device read by the app).
- A static passkey printed on the device is weaker than a displayed random one; it is still
  better than Just Works. Write the choice and its threat in the protocol document.
- What the device can do (IO capabilities) decides which methods are possible: decide early,
  it shapes the hardware.

## Bonding

- Bond only when reconnections need encryption without user action; a bond is state on both
  sides the user cannot see.
- The device stores bonds in its settings storage, bounded; say what happens when full
  (refuse, or replace the oldest) and how the user clears them (a button, a command over an
  authenticated link).
- Bond loss on one side (app reinstalled, phone reset, device erased) makes reconnection fail
  with an authentication error: the app guides the user to remove the bond in system settings
  and pair again; the device accepts re-pairing per its policy.
- Resolvable private addresses rotate; only a bond (IRK) lets the app recognise the device
  again. Identify devices by an id in the info characteristic, not by address alone.

## Application layer

- Link encryption protects the air, not the app: anyone the device accepts can send any
  command. Gate dangerous commands (firmware update, erase, calibration) by link level and,
  when needed, an application authorisation.
- No shared secret baked into all devices: one leaked image opens them all. Per-device keys
  are provisioned at manufacturing (a decision).
- Firmware update over BLE: signed images, verified by the bootloader; the transport's
  security does not replace the signature.
- Never log keys, passkeys or LTKs in a release build. Logging the LTK for a sniffer is a debug
  build option only.

## Sources

- https://www.bluetooth.com/blog/bluetooth-pairing-part-4/
- https://www.bluetooth.com/specifications/specs/core-specification/ (Vol 3 Part H, Security Manager; Vol 3 Part C, security modes)
- https://wiki.st.com/stm32mcu/wiki/Connectivity:STM32WB0_BLE_security
- https://duo.com/blog/understanding-bluetooth-security
- https://academy.nordicsemi.com/ (Bluetooth Low Energy Fundamentals, Lesson 5 Security)
- https://docs.zephyrproject.org/latest/connectivity/bluetooth/api/connection_mgmt.html
