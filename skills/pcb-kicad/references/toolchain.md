# KiCad toolchain and pcbnew pitfalls

## Environment check

Record the versions in the project notes before the first script:
- `kicad-cli version`
- KiCad's bundled Python: `<KiCad install>\bin\python.exe -c "import pcbnew; print(pcbnew.Version())"`
- the system Python, and Java if an autorouter is planned.

Third-party KiCad file libraries often lag the file format: check that one reads and writes the
installed version before relying on it. Fallback that works: write files in an older format
with a small S-expression writer, then convert with `kicad-cli sch upgrade` / `pcb upgrade` /
`sym upgrade`.

## Project layout

- Scripts in `scripts/`, project symbols and footprints in `lib/`, referenced from the project's
  own `sym-lib-table` / `fp-lib-table` with `${KIPRJMOD}` relative paths.
- Reports in `out/reports/`, renders in `out/renders/`, fab files in `out/fab/`.
- One check script runs ERC and/or DRC (JSON output), writes the reports and exits nonzero on
  errors or unconnected items, so it can be a check command.

## pcbnew API (SWIG) pitfalls

- Add a footprint to the board before calling `Flip()` on it; flipping first crashes KiCad.
- Do not remove items from a loaded board and keep working on it: after `BOARD.Remove()`, the
  wrappers of later objects can lose their type. Rebuild from a fresh board instead.
- Vias come back as `PCB_TRACK`: cast with `pcbnew.Cast_to_PCB_VIA()` before via calls.
- The stack-up is not exposed: write the `(stackup ...)` block into the file after `SaveBoard()`.
- Net classes: `SetNetclassPatternAssignment(pattern, class)`. Prefer exact net names for power
  classes; a pattern like `VDD*` also catches `VDD_SEL` or `VDD_MON`.
- A net class width is the default routing width, not the DRC minimum; the minimum comes from
  the board constraints. Autorouters take the class width as the width to use.
- Non-plated holes are declared on copper layers: test the pad attribute, not the layer set,
  when a script computes clearances.
- Unfitted (DNP) parts: exclude them from the BOM and the position file, keep them on the board.

## Generated schematic

- The design description (pin to net, one function per sheet) is the single source of
  connectivity; part fields come from the BOM source by supplier code.
- Each decoupling capacitor declares the pin it serves (e.g. `near="U3.12"`), so placement can
  aim at it and a check can measure it.
- After each generation: ERC, then export the netlist and compare every net with the
  description, then compare BOM quantities by part with the schematic. Report the counts.
- Keep symbol and sheet UUIDs stable across regenerations: the board links footprints by them.
- Add new sheets at the end of the hierarchy so existing references are not renumbered.

## Checks worth scripting

- Decoupling: distance of each declared capacitor to its own pin, with a limit (e.g. 3 mm for
  100 nF, larger for bulk). Check that every capacitor is covered and tied to the right IC.
- Signal ratsnest length (minimum spanning tree per net, plane nets excluded), to compare
  placement iterations.
- DRC summary grouped by `(severity, type)`, and unconnected items grouped by net.
- Placement plot: courtyards, references and ratsnest, to compare iterations at a glance.

## Renders and outputs

- `kicad-cli sch export pdf|svg`, `kicad-cli pcb export svg`, `kicad-cli pcb render` (3D top,
  bottom, isometric). Look at every image before reporting.
- Assembly drawing from the fab layer (F.Fab / B.Fab) when passive references do not fit on
  the silkscreen.
- Fabrication: `kicad-cli pcb export gerbers|drill|pos` and `kicad-cli sch export bom`, in the
  format the fab house asks for, zipped per revision.
- Final checklist in the notes: ERC/DRC clean, BOM matches schematic, polarity and pin 1
  marked, fiducials if assembled, revision and date on the silkscreen.
