# STM32 peripherals, drivers and clocks

## Drivers

- Split each driver into a portable core, tested on the host against a model of the part, and
  a thin board port (HAL or LL calls only there).
- Host tests of a wire format assert literal bytes, not a round trip; compile them with the
  target's enum size (`-fshort-enums`).
- A datasheet erratum found by measurement is written next to the constant, so nobody
  "corrects" it back.
- Read back a sensor's mode register after configuring it: some parts drop a write made too
  soon.
- Re-check the level of an edge-triggered FIFO line after each drain, or the stream stops
  under load. Drain at a fixed cadence that includes the drain time.

## Buses and pins

- Choose the SPI clock from the datasheet: data-valid time plus setup time fit in half a period.
- Lower the GPIO speed of lines next to a fast UART: the fastest setting causes framing errors.
- I2C timing registers come from CubeMX or the reference manual's tool for the clock actually
  running; recompute them when that clock changes.
- An I2C bus stuck low after a reset mid-transfer is freed by clocking SCL by hand (nine
  pulses) as GPIO before initialising the peripheral.

## DMA and cache

- On cores with a data cache (Cortex-M7, some M33/M55): clean the cache before a DMA transmit,
  invalidate after a receive, and align buffers to the cache line (32 bytes) with a size
  that is a multiple of it; or place DMA buffers in a non-cacheable MPU region.
- Some DMA masters cannot reach every RAM bank (tightly coupled memory, some SRAM domains):
  check the bus matrix before placing a buffer.

## Clocks, LSE and RTC

- Start the LSE at a drive level guaranteed for the crystal; a too-low drive starts on the
  bench and fails cold or on another batch.
- Write the RTC calendar once; guard `HAL_RTC_Init` from resetting it at every boot (a flag in
  a backup register, or the RTC's own initialised status).
- The RTC and backup domain survive a reset but not a full power loss without VBAT: state
  which values must survive what.
- Enable the clock security system on the HSE when the product cannot tolerate a stalled clock;
  handle its NMI.

## Sources

- https://www.st.com/resource/en/application_note/an2867-guidelines-for-oscillator-design-on-stm8afals-and-stm32-mcusmpus-stmicroelectronics.pdf
- https://www.st.com/resource/en/application_note/an4839-level-1-cache-on-stm32f7-series-and-stm32h7-series-stmicroelectronics.pdf
- https://community.st.com/t5/stm32-mcus/dma-is-not-working-on-stm32h7-devices/ta-p/49498
