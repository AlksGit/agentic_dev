---
name: hardware-bring-up
description: Domain knowledge for the first power-on of a new or reworked board (inspection, rail checks before power, current-limited and stepped power-up, rails, sequencing and clocks, debug port, minimal firmware, peripheral-by-peripheral checks, schematic against firmware pin map, rework log and per-board records). Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when bringing up, framing or reviewing the bring-up of a board.
---

# Hardware bring-up

The board, its rails, its schematic revision and its rework list are project facts: they live
in the repository, the host `CLAUDE.md` and the bench inventory. This skill holds the order and
the habits that are true for any board. Probes, ground, ESD and writes are in `hardware-bench`;
schematic review before fabrication is in `pcb-kicad`; platform code is in `embedded-stm32` or
`embedded-zephyr`.

Read `references/checklist.md` for the step-by-step checklist and the per-board record to
fill as you go.

## Order

- One step at a time, in order: inspect, measure unpowered, power limited, rails, clocks, debug
  port, minimal firmware, then one peripheral after another. A step that fails stops the
  sequence: the next one would only add confusion.
- Bring up one board fully before the batch, then repeat on each board: assembly faults are per
  board. Each step has a pass criterion written before it runs; its result goes in the record.

## Before power

- Inspect under magnification against the assembly drawing: polarised parts (diodes, LEDs,
  tantalum and electrolytic capacitors), pin 1 of every IC, solder bridges on fine pitch,
  missing or tombstoned parts, parts marked do-not-fit that were fitted.
- Measure each rail's resistance to ground and to the other rails, unpowered, against a
  known-good board or the expected order of magnitude: under about 10 Ω is a short or a
  reversed part. Read both probe polarities and let capacitors charge; never judge a rail by a
  fixed number, pull-ups and dividers read lower.
- Check the input stage first (connector, polarity protection, fuse) before anything behind it.

## First power

- Bench supply, current limit about 30 % above the expected idle draw, voltage at the low end
  of the input range; ramp up while watching the current. Limit hit with the voltage near zero
  is a short: stop and find it, never raise the limit. Inrush into large capacitors can trip a
  tight limit on a healthy board: tell the two apart by the voltage once settled.
- Power one stage at a time when the board allows it (jumpers, enables, a removable
  regulator output): the input, then each regulator, then the loads.
- Touch-test or thermal camera after a few seconds: a hot part is the fault, before any meter.
- A blank controller leaves its pins floating or in a default state: LEDs, enables and loads
  may switch on. Expect it, and judge the current with that in mind.
- Battery-powered boards: first power-up from the bench supply, never from a cell; a latch held
  by the controller can switch the board off the moment the supply is a battery.

## Rails, sequencing, clocks

- Measure every rail at its load, not at the regulator: value within tolerance, ripple on a
  scope with a short ground spring.
- Check the power-up order and the reset release against each part's datasheet: a rail that
  rises late can latch a part in a wrong state or select the wrong source.
- A part's enable, reset or select line powered by a rail that is off at cold start leaves it
  dead: check what each control line's driver is powered from.
- Check each oscillator runs at its frequency, with a low-capacitance probe or through a clock
  output pin; a probe loads a crystal and can stop it.
- A reset is not a power cycle: some parts latch their boot state at power-on only. Say which.

## Debug port

- Wire the probe's reference to the target's rail and read the target voltage first: a probe
  that will not connect most often means the controller is unpowered. Then read the identity;
  wrong or unstable: fix wiring, ground or speed (see `hardware-bench`).
- Connect under reset when firmware may already run and reconfigure the debug pins; save the
  previous image before the first write (see `hardware-bench`).

## Minimal firmware

- First image: clock init, one GPIO toggled (a pin on the scope is safer than an LED that may
  be fitted backwards), a UART or RTT banner. Nothing else.
- Then a boot report: version and commit, reset cause, clock source and frequency, rail
  readings if the ADC can see them, and the result of each part's probe.
- Bring-up features (no sleep, console on, test commands) are build options, never edits.

## Peripheral by peripheral

- Bring up each part alone: powered, its identity register read and compared, a register
  written and read back, then one real measurement or transfer at the slowest settings.
- Wait each part's start-up time (datasheet or application note) before its first access.
- A part that reads all ones or all zeros is unpowered, held in reset or on the wrong bus
  address, not "returning data". Never trust a length or a count read from it.
- Check the bus on a scope or analyser before blaming the driver (levels, pull-ups, clock,
  acknowledge), and that interrupt and enable lines toggle: a wrong pin runs and reads a constant.
- A part that does not answer is logged once and the firmware goes on without it.

## Schematic against firmware

Read `references/pin-map-audit.md` when checking a firmware pin map, a board definition or an
issue against the schematic.
- Every pin the firmware uses is traced to the schematic net and the part pin, with the sheet
  as the source. Mark each claim verified (read in the schematic or measured) or assumed
  (inferred, from an issue, a comment or a name); never mix them.
- Read the schematic of the revision on the board's silkscreen.
- Two drivers claiming one pin, or one leaving it in a mode the other needs, is a finding.
- Board-level defaults (a devicetree, a generated init file) and the application's
  configuration can disagree: read the merged result.
- A firmware choice the analog chain constrains (a sample rate above a filter, a gain, a
  threshold) is checked against the component values, not against a comment.
- Issues and wikis are right about concepts, not reliably about part numbers or pins.

## Rework and records

- Each board has a record keyed by its serial or a label you stick on it: revision, assembly
  batch, rework done, images flashed, every bring-up step with its result, date and who.
- Each rework has an entry: what, why (a schematic error, an assembly fault), how (wire, part
  value, cut trace), the boards it applies to, and how to see it on a board.
- A rework that cannot be seen in files is checked on the board, by eye or measurement, before
  relying on it.
- Start the next-revision list during bring-up: each schematic error is an issue, its rework
  the temporary fix.

## Demander

- The pass window of each step when the design does not state it.
- Raising a current limit, bypassing a protection, or powering from a battery.
- Any rework (cut, wire, part change) and on which boards.
- The first write to a board, and erasing what it shipped with.

## Refus automatique

- Power applied before inspection and the unpowered rail check, or without a current limit.
- A current limit raised to get past a short.
- A pin, part or address taken as fact from an issue, a comment or a name, without the
  schematic or a measurement.
- A bring-up step reported without its board serial, its value and its date.
- A rework not recorded, or recorded without the boards it applies to.
- A peripheral declared working on a constant reading (all ones, all zeros, never changing).
