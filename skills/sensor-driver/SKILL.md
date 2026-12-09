---
name: sensor-driver
description: Domain knowledge for writing a driver for a digital sensor on I2C or SPI (accelerometers, IMUs, magnetometers, pressure, temperature, external ADCs) - portable core and board port, register map, datasheet reading, configuration read-back, FIFO and interrupts, DMA, conversion and calibration, self-test, a host model of the part, bus error recovery. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing a sensor driver.
---

# Digital sensor drivers

Project facts (the parts, their bus and pins, rates and ranges in use) live in the repository
and the host `CLAUDE.md`; this skill holds what is true for any sensor driver. MCU and RTOS
specifics stay in `embedded-stm32` and `embedded-zephyr`; storing the samples is
`data-recording`; judging them is `measurement-analysis`.

## Structure

- A portable core with no MCU, HAL or RTOS header: it reaches the part through a small port
  (register read, register write, burst read, wait, time) supplied by the board file.
- The board port is thin: bus framing (I2C address, SPI read bit and auto-increment bit),
  chip select, interrupt pins, power switch. Nothing about the part's logic.
- Build the core on the host with only its own headers on the include path, so a stray
  platform include breaks that build.
- The register map is written once, from the datasheet or generated from the vendor's
  description: named addresses, field masks and shifts, reset values. No magic numbers in code.
- One driver instance per part; no global state, so two identical parts on two buses work.
- Every call returns a status; a failed transfer is never turned into a sample of zeros.

## Datasheet

Read `references/datasheet-and-config.md` when starting a driver or adding a mode.
- Read the whole datasheet, the application notes and the errata before the first line:
  power-up sequence, boot time, reset, interface selection, timing per mode.
- Follow the power-up order and waits: supply, boot time, soft reset polled with a timeout,
  identity check (`WHO_AM_I`), then configuration.
- Wait the datasheet maximum, rounded up plus one tick; a wait primitive never returns early.
- Check what is enabled out of reset: a combined part may listen on I2C beside SPI and
  misread other traffic on a shared bus. Disable unused interfaces first.
- With a switchable sensor supply, release the bus and interrupt lines while it is off;
  otherwise the part is powered through its pins.
- A contradiction or misprint in the datasheet is written next to the constant, with the
  choice made and why, so nobody "fixes" it back.

## Configuration

- Accept only the combinations of range, rate and mode the datasheet tables allow; refuse the
  rest before writing any register.
- Name a rate by its (code, power mode) pair: some codes mean a different rate per mode.
- Write, then read back every configuration register and compare; keep the applied copy in
  RAM and show it in the boot report. Some parts drop a write made too soon, or fall back to
  idle a few milliseconds later.
- Measure the real output rate against an independent clock: filter and power bits can change
  it from the nominal value.
- Configuration from storage or a host is bounded: report applied, clamped or refused.

## FIFO and interrupts

Read `references/fifo-and-bus.md` when using a FIFO, a watermark interrupt, DMA or I2C bus
recovery.
- Use the part's FIFO rather than polling at the output rate: a poll timer beats against the
  part's own clock and gives duplicated or missed samples.
- Read the FIFO level, then burst-read that many whole frames; never a partial frame.
- After each drain, check the interrupt line level (or the status register) and drain again
  while it is still asserted: an edge-triggered line that stays high never fires again.
- Wait for the interrupt with a timeout; on timeout poll the status once. Never a poll per
  sample.
- Drain on a fixed cadence that includes the drain time, and size the watermark so a late
  drain cannot overflow: headroom of at least one drain period.
- Overrun is detected, counted and marked in the data (a new block), never smoothed over.
- Timestamp a drain at its first sample: read time minus queued samples times the period.

## Conversion and calibration

- Convert with the datasheet sensitivity per range (LSB per unit), not full scale divided by
  2^(bits-1): the two differ.
- Sign-extend raw values of odd widths (12, 20, 24 bits) explicitly; check the byte order.
- Calibration (offset, gain, cross-axis) is data stored per device with its date and method,
  applied in one function, never compiled in.
- Keep the raw counts beside converted values, or keep conversion on the host.
- Test the conversion on hand-worked points, zero, both ends of each range and saturation.

## Self-test and host model

- Run the part's built-in self-test at production or on demand, with the datasheet's limits
  and the measurement order it states (output with and without stimulus).
- A host model of the part, in memory, registers and FIFO, behind the same port: driver tests
  run in the check command with no hardware.
- The model produces samples at the configured rate over time, not a fixed count per read:
  a fixed count hides load and overflow.
- Tests cover identity, every allowed configuration written and read back, refused ones
  writing nothing, power-up order and waits, reset timeout, FIFO overrun, failed transfers,
  and the datasheet's own examples (CRC, conversion) as literal bytes.

## Bus errors

- Every transfer has a timeout. A NACK, timeout or arbitration loss is counted by kind, then
  retried a bounded number of times, then reported; a sensor never goes silently idle.
- After repeated failures, recover the bus (clock SCL by hand until SDA is high, then a STOP),
  re-initialise the controller and the part, and re-apply the configuration.
- A part that still holds the bus needs its power cycled: plan a switchable supply or a reset
  line for every part that can hang the bus.

## Demander

- A part, a bus, a pin, an interrupt line or a supply switch: hardware decisions.
- Range, rate, power mode and watermark, with the latency and power they cost.
- The calibration method and where calibration data lives.
- The recovery policy: retries, bus reset, power cycle, when to give up and report.
- Using a vendor driver library rather than a written driver.

## Refus automatique

- MCU, HAL or RTOS calls in the portable core; register addresses or masks as magic numbers.
- A configuration written without read-back, or a combination the datasheet does not allow.
- A wait shorter than the datasheet maximum, or one that can return early.
- An edge-triggered FIFO interrupt without a level check after draining; a wait without timeout.
- An overrun or a failed transfer that is not counted, or turned into zero samples.
- A conversion from full scale instead of sensitivity; calibration constants in code.
- A driver without a host model test in the check command.
- A bus error that leaves the sensor idle without a report.
