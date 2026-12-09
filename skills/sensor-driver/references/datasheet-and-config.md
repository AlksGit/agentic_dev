# Datasheet, power-up and configuration

## What to extract from the datasheet first

Write these into a short driver note (or the header of the register map) before coding:
- Supply range, power-up ramp, boot time after power-up, time after soft reset.
- Interfaces and how the part selects one (CS level at power-up, a register bit); which are
  on out of reset.
- Bus timing: I2C mode (100 k, 400 k, 1 M), clock stretching, SPI mode (CPOL, CPHA), maximum
  clock, read bit, auto-increment bit or register, dummy bytes on read.
- Identity register and value; reset register and how to poll its end.
- Every mode: allowed rate and range combinations, turn-on time per sensing element,
  current per mode.
- Output format: width, signedness, byte order, alignment (left-justified 12-bit in 16).
- Sensitivity per range with tolerance, zero offset, noise density.
- FIFO: depth in bytes and frames, frame format (tags, headers, timestamps), modes, overrun
  behaviour, watermark units (bytes or frames).
- Interrupt pins: push-pull or open-drain, active level, latched or pulsed, how a latched
  one is cleared (status read, data read).
- Self-test procedure and limits.
- Errata sheet and application notes for the part and its family.

## Power-up sequence

1. Supply on (lines still released), wait the ramp and boot time.
2. Configure the bus pins; for I2C, check SDA and SCL are high, recover the bus if not.
3. Read identity; a wrong value stops here with the value read in the error.
4. Soft reset, poll the reset bit with a timeout, wait the post-reset time.
5. Disable interfaces not used; read back.
6. Configure (below); enable the interrupt routing last, then the measurement mode.
7. Wait the turn-on time of each element before trusting the first samples; discard the
   ones the datasheet says are invalid.

Power-down: stop measurement, disable interrupts at the MCU, then the supply, then release
the lines.

## Writing configuration

- Build the whole configuration as a value (struct) validated against the datasheet tables,
  then write it; a refused configuration writes nothing.
- Some registers must be written in a given order or only in standby (range changes often
  need it): put the part in standby, write, read back, then start.
- Read-modify-write only fields you own; keep reserved bits at their documented value, not
  at zero.
- Read back every written register and compare with masks for read-only and self-clearing
  bits; a mismatch is an error with the register, the written and read values.
- Keep the applied configuration in RAM; expose it (boot report, debug command) so a test or
  an operator can compare it with the request.
- Re-read the mode register a little after starting: some parts fall back to idle when a
  write landed too early after reset.
- A multi-die package can answer at several addresses, one per die: each is a separate
  instance of the driver.

## Rates and timing

- A rate code can mean different rates in low-power and normal modes: name rates by (code,
  mode) in the table.
- The real output rate differs from the nominal one by the part's oscillator tolerance
  (often a few percent) and by filter settings: measure it against a reference clock and
  record it.
- A conversion-time wait uses the maximum from the datasheet, rounded up to the timer tick
  plus one tick. A 9 ms sleep on a 1 ms tick can last 8 ms.

## Auto-ranging

- Switch range with hysteresis (go up near full scale, down well below the next range's full
  scale) and discard or re-measure the samples around the switch, so a clipped value is never
  reported.
- Mark the range in each block of data, so raw counts stay interpretable.

## Thresholds and event detection in the part

- Set wake-up and event thresholds from the measured noise floor at the chosen rate and axis,
  with margin: a threshold inside the noise triggers forever.
- Document the threshold units (LSB of a given range, mg) next to the value.

## Sources

- https://www.analog.com/en/resources/app-notes/an-1025.html (FIFO in digital accelerometers)
- https://interrupt.memfault.com/blog/i2c-in-a-nutshell
