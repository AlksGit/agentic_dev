# Framing and CRC

Read with the `Framing` and `CRC` sections of `SKILL.md`. Values below are invented examples
or quoted from the cited standards.

## Example frame (invented)

```
[delimiter] [len u8] [seq u8] [type u8] [payload 0..len] [crc u16 LE]   (then stuffed)
```

- The CRC covers length through payload, before stuffing; the receiver unstuffs, then checks.
- Overhead: 5 bytes plus the delimiter plus stuffing; write the worst case in the document.
- A one-byte length caps the payload at 255: a buffer of 256 on a peripheral whose DMA length
  register is 8 bits wide is written as 0 (see `embedded-zephyr`). Size buffers in one place.
- A one-byte sequence wraps at 256: enough to match an answer to its request, not to detect a
  long gap. Use a wider one if the layer above needs gap detection.
- Put the type's "flags" in their own field or in clearly reserved bits; a reader that masks
  them keeps working when a new flag appears.

## Byte stuffing options

- SLIP (RFC 1055): END 0xC0, ESC 0xDB; END in data becomes ESC 0xDC, ESC becomes ESC 0xDD.
  Send END before and after each frame: the leading END flushes line noise. No error
  detection of its own: add the CRC. Worst case doubles the frame.
- COBS: removes every zero byte, then 0x00 delimits frames. Overhead at most one byte per 254,
  at least one: predictable, which suits fixed DMA buffers. The encoder needs up to 254 bytes of
  lookahead, so it encodes a whole buffer, not a byte at a time.
- HDLC-style escape (a flag byte, an escape byte, XOR 0x20): simple, worst case doubles the
  frame, like SLIP.
- Choose COBS when buffer sizes must be bounded tightly; SLIP or HDLC-style when frames are
  built byte by byte. Either way, document the exact bytes.
- A length-prefixed frame without stuffing cannot resynchronise after a lost byte: the length
  of the next frame is read from the middle of a payload. Use it only where the transport
  already delimits transfers (SPI chip select, I2C transaction, IPC message).

## SPI and I2C specifics

- SPI: the slave cannot speak first; give it a "data ready" or interrupt line, and define a
  fixed header the master reads first (length, then the rest in a second transfer, or a
  fixed maximum transfer).
- The slave prepares its transmit buffer before the master clocks: a response is one
  transaction late unless the protocol says so.
- An idle MISO reads as all ones or all zeros: a CRC that passes on all-ones or all-zeros
  frames (a CRC with init and final XOR at 0 over zeros) hides a missing slave. Prefer a
  non-zero init.
- I2C: clock stretching is not supported by every master; a slave that needs time answers
  "busy" and the master polls.
- Freeing a stuck I2C bus is in `embedded-stm32`.

## Choosing a CRC

- A CRC is identified by width, polynomial, init, reflect in, reflect out, final XOR. Name the
  catalogue entry; "CRC-16" alone means several incompatible algorithms.
- Common 16-bit variants on polynomial 0x1021 (normal form): CRC-16/IBM-3740 (alias
  CCITT-FALSE, init 0xFFFF, check 0x29B1), CRC-16/XMODEM (init 0, check 0x31C3),
  CRC-16/KERMIT (reflected, check 0x2189). CRC-16/MODBUS uses 0x8005 reflected (check 0x4B37).
- The check value is the CRC of the ASCII string `123456789`: a unit test asserts it.
- Koopman's tables give, per CRC width and Hamming distance, the longest data word a
  polynomial protects and a good polynomial for it (implicit +1 notation, not the normal
  form). Check your polynomial at your maximum frame length there.
- Koopman's tables assume random independent bit errors; bursts from a broken ground or a
  glitch need more analysis or a stronger check.
- CRC-32 (or CRC-32C) for firmware images and long blocks; a CRC is not authentication: a
  signed image needs a signature.

## Implementation

- Table-driven (256 entries, one lookup per byte) once exchange time matters; verify the table
  against the bitwise version on every frame length and against the check value.
- Hardware CRC units: check that their polynomial, init, reflection and final XOR can be set to
  the chosen variant, and that the other end computes the same thing.
- Compute the CRC over the bytes as sent, never over a struct in memory.

## Sources

- https://www.rfc-editor.org/rfc/rfc1055
- https://en.wikipedia.org/wiki/Consistent_Overhead_Byte_Stuffing
- https://www.stuartcheshire.org/papers/COBSforToN.pdf
- https://reveng.sourceforge.io/crc-catalogue/16.htm
- https://reveng.sourceforge.io/crc-catalogue/17plus.htm
- https://users.ece.cmu.edu/~koopman/crc/
