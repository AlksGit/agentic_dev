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

## Which scripting interface

- SWIG `pcbnew` module: deprecated since KiCad 9, still shipped in 9 and 10, removed in 11
  (nightlies 10.99 no longer ship it). It reads and writes board files without the GUI, so on
  9/10 it remains the tool for headless generation. It is a raw binding: names change between
  major versions.
- IPC API with `kicad-python` (pip `kicad-python`, imported as `kipy`, Python 3.9+, plus
  `protobuf` and `pynng`): the stable, supported interface. On 9/10 it only talks to a running
  KiCad GUI with the API server enabled (Preferences > Plugins), PCB editor only, no plotting or
  export. KiCad 11 adds headless use through `kicad-cli`, schematic support and export.
- On 9/10: SWIG for batch generation behind one module, `kicad-cli` for every check and export,
  `kipy` only for edits to a board open in the GUI (the closed-file rule does not apply there,
  KiCad holds the file). On 11: port the module to the IPC API.
- Check `kipy`'s version against KiCad's with `KiCad.check_version` before relying on a call.

## kicad-cli (KiCad 10)

- `sch erc` and `pcb drc`: `--format json`, `--exit-code-violations`, `--severity-*`; for DRC
  also `--schematic-parity`, `--refill-zones` and `--save-board` (keeps the refilled zones).
- `sch export bom` (`--fields`, `--group-by`, `--exclude-dnp`, presets), `sch export netlist`,
  `sch export pdf|svg|dxf`.
- `pcb export gerbers` (`--board-plot-params` reuses the plot settings saved in the board),
  `drill`, `pos` (`--exclude-dnp`, `--use-drill-file-origin`, `--side`), `ipc2581`, `odb`,
  `ipcd356`, `step` and other 3D formats, `pdf`, `svg`, `dxf`, `stats`; `pcb render` for images.
- `sch|pcb|sym|fp upgrade` for format conversion; `pcb import` for other CAD formats.
- `jobset run -f <file>.kicad_jobset <project>`: runs a saved set of jobs (ERC, DRC, exports,
  zip) in one call; commit the jobset so the fab package is reproducible.
- Design variants (KiCad 10) change fields and DNP per variant: select the variant on export
  where the command offers `--variant`, and state which one a fab package is built from.
- `hpgl` exports are kept for compatibility only and do nothing in 10.

## Version control

- Commit: `.kicad_pro`, `.kicad_sch`, `.kicad_pcb`, `.kicad_dru`, `sym-lib-table`,
  `fp-lib-table`, project symbol, footprint and 3D-model libraries, `.kicad_jobset`, scripts.
- Ignore: `*-backups/`, `.history/` (KiCad's own backup repository), `fp-info-cache`,
  `*.kicad_prl` (per-user view settings), `*.lck` lock files, `_autosave-*` files.
- Generated outputs (reports, renders, fab zips) are rebuilt from the sources; commit only the
  fab package of a released revision, tagged.
- KiCad's Project Manager has its own Git integration: it acts on the same repository, so the
  agent's commits and the user's GUI commits share one history.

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
  classes; a pattern like `VDD*` also catches `VDD_SEL` or `VDD_MON`. A pattern is tried both as
  wildcard and as regular expression, and since KiCad 9 a net can belong to several classes,
  merged by their order in Board Setup: dump the effective class of each net after assignment.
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

## Sources

- https://dev-docs.kicad.org/en/apis-and-binding/pcbnew/
- https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/for-addon-developers/
- https://pypi.org/project/kicad-python/
- https://docs.kicad.org/10.0/en/cli/cli.html
- https://docs.kicad.org/10.0/en/kicad/kicad.html (project files, version control)
- https://www.kicad.org/blog/2026/03/Version-10.0.0-Released/
