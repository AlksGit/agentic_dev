# Bring-up checklist and per-board record

Copy the record into the board's file and fill it as you go. Each line: expected, measured,
pass or fail, date, initials. A line left blank was not done.

## 0. Before the board arrives

- Bring-up plan written from the schematic: the rails with their nominal value, tolerance and
  expected idle current; the power-up order; the clocks; the debug connector pinout; the
  parts to probe and their identity registers; the test points to use.
- Known-good reference values where possible (a previous revision, a simulation, the
  regulator's no-load current).
- Bench ready: current-limited supply, meter, scope with a short ground spring, probe, a USB
  isolator if the target shares a ground with the PC, ESD protection.
- Minimal firmware built and traced (commit, hash) before the board is on the bench.

## 1. Visual inspection (unpowered)

- [ ] Board revision and serial read and written down; label the board if it has no serial.
- [ ] Polarised parts oriented (diodes, LEDs, tantalum and electrolytic capacitors).
- [ ] Pin 1 of every IC and connector matches the assembly drawing.
- [ ] No bridge on fine-pitch parts; no tombstoned, missing or extra parts.
- [ ] Parts marked do-not-fit are absent; optional parts as the build variant says.
- [ ] Connectors and mechanical parts seated; no flux residue on sensitive analog nodes.
- [ ] Photos of both sides, kept with the record.

## 2. Unpowered measurements

- [ ] Resistance of each rail to ground, both probe polarities, compared with the expected
      order of magnitude or a known-good board (typically hundreds of Ω to kΩ; 0 Ω is a dead
      short, under about 10 Ω is investigated; large capacitors and MOSFETs can read low).
- [ ] No short between rails, nor between input and ground.
- [ ] Input protection (reverse polarity, fuse, TVS) in its expected state.

## 3. First power

- [ ] Supply at the lowest valid input voltage, current limit about 30 % above expected idle.
- [ ] Current at power-up and settled, compared with the plan. At the limit: off, find why.
- [ ] No part hot after a few seconds (touch, thermal camera).
- [ ] Input raised step by step to nominal, current watched at each step.
- [ ] For boards with stage enables: each stage enabled alone, current recorded per stage.

## 4. Rails and sequencing

- [ ] Each rail at its load point: value, within tolerance.
- [ ] Ripple and noise at the load on a scope, bandwidth limit stated.
- [ ] Power-up order and timing on a multi-channel scope, against each datasheet.
- [ ] Reset line released after the rails are stable; supervisors trip at their threshold.
- [ ] Power-down: no rail back-powered through I/O or another rail.

## 5. Clocks

- [ ] Main oscillator frequency and amplitude (low-capacitance probe or a clock-out pin).
- [ ] Low-frequency oscillator starts, and within its start-up time.
- [ ] Frequency error measured where timing matters (a radio, a UART at a high rate).

## 6. Debug port

- [ ] Target voltage read by the probe matches the rail.
- [ ] Chip identity read, stable over several reads, the expected part and revision.
- [ ] Previous or factory image saved and read back twice identical.
- [ ] Option bytes, fuses or protection levels read and recorded before any write.

## 7. Minimal firmware

- [ ] GPIO toggled at the expected rate (on a scope): clock tree is right.
- [ ] UART or RTT banner received at the expected baud: clock and pin map are right.
- [ ] Boot report: version and commit, reset cause, clock source, rail readings, parts found.
- [ ] Reset and power cycle both boot; brown-out and watchdog reset causes reported correctly.

## 8. Peripherals, one at a time

For each part, one line per check:
- [ ] Supply and enable present at the part's pins.
- [ ] Bus levels, pull-ups and clock on a scope or analyser.
- [ ] Identity register read and matched.
- [ ] A writable register written and read back.
- [ ] One real reading or transfer, plausible against a reference (a known temperature, a
      loopback, a known signal).
- [ ] Interrupt line seen toggling when the part signals.
- [ ] Low-power mode entered and current drop seen (see `power-measurement`).

## 9. Interfaces and system

- [ ] Each external connector exercised with its real peer (USB enumeration, radio link,
      wired bus), at the slowest then the target speed.
- [ ] Charging path, if any: charge current, termination, behaviour with no battery.
- [ ] Whole-system current in each main state, against the budget.

## The board record

```text
Board: <serial or label>   Revision: <rev>   Batch: <batch>   Variant: <fitted options>
Rework applied: <rework ids>
Images: <controller>: <image name, commit, hash, date written>
Steps:
  <step id>  <expected>  <measured>  <pass|fail>  <date>  <who>  <note>
Open issues: <list>
```

## The rework log

```text
Rework <id>: <what is changed>
Why:        <schematic error or assembly fault, issue link>
How:        <wire from A to B, part value change, trace cut at C>
Applies to: <revision, board serials>
Seen by:    <how to check it on a board: look at X, measure Y>
Status:     <temporary until revision N | permanent for this batch>
```

## Sources

- https://applied-ee.github.io/ee-notebook/docs/design-development/prototyping-and-bring-up/bring-up-checklists
- https://resources.altium.com/p/expert-tips-safely-powering-your-new-pcb-first-time
- https://jlcpcb.com/help/article/pcba-first-power-on-troubleshooting
