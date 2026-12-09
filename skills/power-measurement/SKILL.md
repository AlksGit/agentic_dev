---
name: power-measurement
description: Domain knowledge for measuring the current draw and estimating the battery life of battery-powered devices (power budget per state, current analysers and shunts, per-state measurement, averaging, battery and temperature effects, reporting). Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when budgeting, measuring or reviewing a current figure or a battery-life claim.
---

# Power measurement and battery life

The target, its battery, its duty cycle and the bench instruments are project facts: they live
in the host `CLAUDE.md` and the bench inventory. This skill holds what is true for any
battery-powered device. Bench handling (probes, ground, ESD) is in `hardware-bench`; statistics,
repeats and A/B comparisons are in `measurement-analysis`; firmware sleep modes are in the
platform skill (`embedded-stm32`, `embedded-zephyr`).

## Budget before measuring

Read `references/budget.md` when building a budget, converting it to battery life, or derating
a battery.
- Write the budget before the first measurement: one line per state (deep sleep, idle, sensor
  on, processing, radio TX, radio RX, storage write, boot), its current from the datasheets, its
  duration and how often it happens per cycle.
- Take datasheet currents at the board's voltage and temperature, typical and maximum: the
  headline figure is often at 25 °C with everything else off.
- Add what the datasheets of the controller forget: regulator quiescent current, pull-ups and
  dividers, leakage of every powered part, LEDs, a level shifter's idle current.
- Average current = Σ(current × duration) / cycle length. Battery life = usable capacity /
  average current, derated (see below). Keep the arithmetic in a script or a sheet beside the
  task, never only in prose.
- The budget names the state that dominates: that is the one to measure first and optimise.
- After measuring, put the measured value beside the datasheet value on every line; a gap of
  more than about 2× is a finding to explain, not a rounding.

## The instrument

Read `references/instruments.md` when choosing or setting up a current analyser, a shunt and
a scope, or a multimeter, and for their limits.
- One instrument has to cover nanoamps of sleep and hundreds of milliamps of radio peaks, at a
  sample rate that resolves the shortest state: check range, resolution and sample rate
  against the budget before trusting it. Analysers such as a Nordic PPK2, a Joulescope or an
  Otii exist for this; a multimeter does not.
- Burden voltage: any ammeter in series drops a voltage that grows with current. On a peak the
  target sees less than its supply; a brown-out or a reset during radio TX may be the meter.
  Prefer source-meter mode (the analyser supplies the target and regulates after its shunt).
- Auto-ranging instruments switch shunts as current changes: check the switch does not clip,
  glitch or lag the edges you care about. A fixed range is honest when the dynamic range
  allows it.
- Sample rate versus peaks: a 10 µs current spike sampled every 100 µs is missed or counted
  ten times too long. Resolve the shortest state with at least a few samples.
- A multimeter reads a steady state only: on a duty-cycled load its average is meaningless.
- Validate the chain on a known state first (the controller's documented off mode): a floor
  above its datasheet value is the setup, not the firmware.
- A shunt and a scope: size the shunt for the drop you accept at the peak, measure across it
  differentially, and know the probe's offset and noise floor; it cannot see sleep currents.

## Isolate the target

- The debugger powers and holds the target: disconnect it (and its reference wire) before
  measuring, or measure through it only with a stated, measured offset. A target with a
  debug session open may never enter its deepest sleep.
- USB and UART lines back-power the target: a logic-high TX from a USB adapter feeds the rail
  through the input's protection diode. Unplug them, or measure with them in the state they
  have in the field.
- A connected device's pull-up, a powered sensor board, a scope probe on a signal: each is a
  current path. Measure the target as it is in the field.
- LEDs, a power indicator, a debug UART left on: remove, disable at build time, or budget
  them. One indicator LED can exceed the whole sleep budget.

## Measure per state

- Mark the states: the firmware toggles a GPIO (or writes a UART byte) at each state change,
  wired to the analyser's logic inputs, so each current segment is named by the firmware, not
  guessed from its shape. Remove or budget the marker's own cost.
- Measure each state alone and the full cycle: per-state values explain, the full cycle
  decides.
- Average over whole cycles, from one state edge to the same edge one or more cycles later;
  a window that starts mid-cycle biases the average. Take several cycles and give their
  spread.
- Capture rare events (reconnection, retransmission, a periodic calibration, a battery
  report) over a window long enough to contain them, or budget them separately.
- Boot, first connection and pairing are states: measure once, count how often they happen.
- Measure the deepest state for minutes, with wake-ups spaced out: capacitors settle late.

## Compare builds

- Keep build switches that change power (sleep disabled, console on, radio off, a fixed
  sensor rate) as build options, never edits; the report names the build.
- Compare with the sleep-disabled build to prove the sleep path works: the difference is the
  saving, and a difference near zero means sleep was never entered.
- Release-like build for the reported figure: logging, asserts and console as in the field.
- A/B comparisons follow `measurement-analysis` (interleaved repeats, interval on the gap).

## Battery and temperature

- Usable capacity is not the rated capacity: it falls with load current, pulse peaks, cold
  and the cutoff voltage the device needs. Use the cell maker's curves at the device's load.
- A high-impedance cell (coin cells) sags on peaks: the minimum voltage under the radio peak
  decides the end of life, not the open-circuit voltage. Budget or measure the sag.
- Self-discharge per year is a current: add it to the budget for long-life devices.
- Leakage rises steeply with temperature: measure sleep current at the hottest specified
  temperature, or state that it was not.
- A battery emulator or a profiled discharge replays a real cell; a lab supply at nominal
  voltage hides the sag.

## Reporting

- Every current or life figure carries its conditions: supply voltage, temperature, build
  (commit and options), instrument and range, sample rate, window length and number of cycles,
  what was connected and disconnected.
- Report per-state currents and durations, the cycle average with its spread, and the life
  estimate with the derating used.
- A battery-life claim is an estimate unless a full discharge was run; say which.
- Keep the raw captures (the analyser's file), named with board, build and date.

## Demander

- The duty cycle, the battery and the life target, when the task does not state them.
- Removing an LED, a resistor or a jumper to measure; cutting a trace.
- Changing a radio parameter, a sensor rate or a sleep mode to save power: it changes
  behaviour, not only current.
- A battery chemistry or a cutoff voltage.

## Refus automatique

- A current or a battery life without its conditions, its build or its instrument.
- A battery life from a rated capacity with no derating, or from a datasheet budget presented
  as measured.
- An average over a partial cycle, or a peak read at a sample rate that cannot resolve it.
- A measurement with the debugger, a USB-UART adapter or an indicator LED connected and not
  stated.
- A sleep current claimed without the comparison that proves sleep was entered.
- A multimeter reading of a duty-cycled load used as an average.
