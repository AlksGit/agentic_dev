# Auditing a firmware pin map against the schematic

A board definition, a generated init file and an issue tracker each say where things are
wired. Only the schematic of the right revision, and a measurement on the board, prove it.

## Sources, in order of trust

1. A measurement on this board (continuity, a scope on the pin while the firmware toggles it).
2. The schematic PDF or source of the revision printed on the board, and its assembly files
   (pick-and-place, BOM) for which parts are fitted.
3. The firmware's pin configuration as built (the merged devicetree, the generated init code,
   the compiled configuration), not the source alone.
4. Comments, net names, wikis, issues, commit messages: leads, not facts.

Hand notes on a printed schematic and issue threads often hold the real errata (a rework, a
part fitted the other way round); record them as leads and check them on the board.

## Method

- Identify the revision first: silkscreen, a revision resistor or ID pins read by firmware,
  the assembly batch. An audit against the wrong revision is worse than none.
- Build one table per controller: firmware function, pin, peripheral and mode, schematic net,
  far-end part and pin, sheet, status (verified or assumed), source of each column.
- Walk it in both directions: every pin the firmware configures has a net, and every net that
  reaches the controller has a firmware owner or a documented default (analog, pulled).
- Look for conflicts: two drivers on one pin, a pin set to analog by one driver while another
  waits on its interrupt, an alternate function shared by two peripherals.
- Check pin states at reset and during boot: an enable pulled the wrong way, a strap pin the
  firmware drives, a debug pin reused as GPIO (it locks the probe out once the firmware runs).
- Check every control line's supply: a switch, buffer or level shifter powered from a rail the
  firmware enables later is dead at cold start, and so is everything routed through it.
- Check indicator polarity and colour against the firmware's names: LEDs swapped or fitted
  reversed make "red" and "green" in code wrong.
- Check the analog chain values behind every firmware rate, gain and threshold: a fixed
  anti-alias filter sets the lowest safe sample rate; a divider sets the ADC scale.
- Compare board-level defaults with the application configuration: a peripheral enabled for
  the board can be disabled by the application, and the shipped behaviour is the merged one.

## Writing it down

- Mark every claim `[V]` (verified, with its source: sheet, file and line, measurement) or
  `[I]` (inferred, with its reasoning). Never upgrade `[I]` to `[V]` without the source.
- State the verdict first (pin map matches revision X, or the list of mismatches), then the
  table, then what remains unverifiable from files and how to check it on the board.
- When an issue or a document contradicts the schematic, say so and say which one was
  checked; correct the document if you own it.
- Keep the audit with the board's records; redo the affected lines at each new revision.

## Sources

- https://applied-ee.github.io/ee-notebook/docs/design-development/prototyping-and-bring-up/bring-up-checklists
- Lessons from schematic-against-firmware audits on dual-controller boards (generalised).
