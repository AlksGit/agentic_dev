# FIFO, interrupts, DMA and bus recovery

## FIFO modes

- Bypass: no FIFO, one sample in the output registers.
- FIFO (stop when full): keeps the oldest; stops collecting on full until read.
- Stream (continuous): keeps the newest; the oldest is overwritten on full, overrun flagged.
- Trigger or stream-to-FIFO: streams until an event, then keeps the samples around it.
- For continuous recording use stream mode with a watermark, and count overruns.

## Watermark and drain

- Watermark = samples the host lets accumulate before it is woken. Higher saves power and
  interrupts; lower cuts latency and leaves more headroom.
- Headroom: `depth - watermark` frames must cover the worst drain latency at the real rate
  (interrupt latency, bus contention, other tasks, a flash erase).
- Drain: read the level register, then burst-read `level` whole frames in one transaction
  (auto-increment on), then check the level again. Loop while the interrupt line is asserted
  or the level is at or above the watermark; yield between passes.
- With a latched interrupt, know what clears it (status read, data read, level falling below
  watermark); with a pulsed one, a pulse during the drain can be missed: the level check
  covers both.
- Reading one frame at a time lets the FIFO refill to the watermark during the read and gives
  extra short pulses: read in bursts.
- Tagged or headered FIFOs (several sensors, timestamps, config-change markers): parse by tag,
  count unknown tags and frames with no room, never write past the caller's buffer.
- On overrun or a failed read: flush or resynchronise to a frame boundary, start a new data
  block with a gap marker, count it.

## Timestamps from a FIFO

- Take the host time (or MCU tick) when the level is read; the newest frame is about that
  old, the first is `level - 1` periods older. Stamp the block with its first sample time.
- Use the part's own timestamp frames when it has them; they carry its clock, which drifts
  from the MCU's: record both and let analysis fit the drift.

## DMA

- Burst reads above a few dozen bytes go through DMA; the driver core sees a completion
  callback or a blocking call with a deadline, never an unbounded wait.
- Check the width of the DMA length register: an 8-bit field turns 256 into 0.
- A missing completion must time out and reset the transfer state, or the link stays
  "running" forever.
- Restart a receiver from a thread, not from its stop or error callback.
- Cache maintenance and memory placement are in `embedded-stm32` (`references/peripherals.md`).

## SPI specifics

- Mode (CPOL, CPHA) and the maximum clock per the datasheet, for the read path too: some parts
  allow a slower clock on reads.
- CS must rise between transactions; a shared bus needs every other device's CS high and its
  other interfaces disabled.
- The first byte on a read may be a dummy: check the frame format.

## I2C specifics and recovery

- Pull-ups sized for the bus capacitance and speed; rounded edges on a scope mean weak
  pull-ups. Check addresses of every part on the bus for conflicts, including strap pins.
- NACK on the address: the part is absent, unpowered, booting or at another address. NACK on
  data: the register or value was refused.
- Clock stretching: the controller must support it, or the part's stretching is disabled.
- A reset of the MCU during a read can leave a part driving SDA low, waiting for clocks.
  Recovery: switch SCL to GPIO open-drain, pulse SCL up to nine times (some notes say up to
  sixteen) until SDA reads high, then generate a STOP (SDA low to high while SCL high),
  restore the pins and re-initialise the controller.
- Run the recovery check at every init: a bus stuck after a reset is normal, not rare.
- If SDA or SCL stays low after the pulses, the part has hung: power-cycle it (or assert its
  reset), then re-run the full power-up sequence. A bus buffer with stuck-bus detection is a
  hardware option.
- After any recovery re-apply the whole configuration and read it back: the part may have
  reset.

## Error policy

- Count errors by kind (NACK, timeout, arbitration, CRC, overrun, recovery, power cycle).
- Retry a bounded number of times, then recover the bus, then power-cycle, then report the
  sensor as failed; each step logged with its counter.
- A sensor that stops after a single refused transfer is a bug: every error path re-arms the
  acquisition or reports loudly.

## Recording raw values

- Send or store raw counts in the part's native format with the range and rate in force,
  and convert later; storage rules are in `data-recording`.
- A ring of recent events (errors, recoveries, config changes) with timestamps, readable
  without halting the core, explains field failures.

## Sources

- https://www.analog.com/en/resources/app-notes/an-1025.html
- https://www.ti.com/lit/pdf/scpa069 (stuck I2C bus: causes and recovery)
- https://www.nxp.com/docs/en/user-guide/UM10204.pdf (I2C-bus specification, "Bus clear")
- https://interrupt.memfault.com/blog/i2c-in-a-nutshell
- https://applied-ee.github.io/embedded/docs/digital-interfaces/i2c/i2c-error-recovery/
