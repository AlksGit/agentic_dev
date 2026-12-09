# Board rules, current, impedance and assembly outputs

## Design rules per fab

- Enter the fab's published minimums in Board Setup > Constraints; put what constraints and net
  classes cannot express in `<board>.kicad_dru` custom rules (created when the first custom
  rule is added). Commit it with the `.kicad_pcb` and `.kicad_pro`.
- Keep one rules template per fab and capability tier in the project's library; copy it in and
  note its source and date. A fab's limits change: re-check the published page per order.
- The file starts with `(version 1)`. Each `(rule name ...)` has one or more `constraint`
  clauses, an optional `condition`, `layer` (all layers if omitted) and `severity`.
- The last matching rule in the file wins: general rules first, specific ones after.
- Custom rules are ignored while the file has a syntax error: check the syntax (Board Setup
  button) after each script edit, and make sure DRC reports the rule as applied.
- KiCad 10's graphical rule editor writes the same `.kicad_dru`; scripts and GUI share it.
- Typical rules: high-voltage clearance per net class, outer-layer-only width for an RF class,
  hole-to-copper for non-plated holes, courtyard rules for a connector keepout.

## Current capacity

- Size conductors with IPC-2152; it replaces the IPC-2221 charts, built on data more than 50
  years old. The old internal chart predicts half the current of the external one for the
  same conductor; measured internal conductors run as cool as or cooler than external ones.
- IPC-2152's baseline is a lone trace without nearby planes; planes, board thickness and board
  size lower the rise. State the assumptions with the result.
- Each layer uses its own copper weight: inner layers are often thinner than plated outer ones.
- Check vias too: size the via count with a calculator (KiCad's calculator, Saturn PCB
  Toolkit) and note the temperature rise used.
- High-current paths: copper pour rather than tracks, no necks at thermal reliefs, several vias
  in parallel at each layer change.

## Impedance

- Controlled impedance uses the fab's stack-up (dielectric thickness and constant per core
  and prepreg, copper weight, mask). Ask the fab for it or use its published stack-up.
- Compute the width and gap (KiCad's calculator or Saturn PCB Toolkit), set them in the net
  class or a custom rule, and order the board with impedance control and the target with
  tolerance; the fab tunes the width to its process.
- Differential pairs keep a continuous reference plane: no split under them, a ground via next
  to each signal via at a layer change.

## Layout of power and decoupling

- Switching regulator: the input capacitor is placed first, right at the IC's input and ground
  pins; the hot loop (input capacitor, switch, ground) is as small as possible on one layer.
- The switch node is small: it radiates. Keep feedback and sense traces away from it and from
  the inductor; feedback taps the output at the load side capacitor.
- Follow the regulator datasheet's layout example; it supersedes any generic rule.
- Decoupling: the smallest capacitor closest to the pin, a via to the plane at the capacitor
  pad, short wide connections; an inductive path cancels a well-chosen capacitor.

## Teardrops

- Teardrops are small zones: they avoid other nets when refilled and are refilled with every
  zone fill, including DRC with zone refill.
- Add them as the last layout step (Edit Teardrops), after routing is stable; check DRC after.
- They can be set per pad or via; a script that rebuilds the board must re-add them.

## Footprints and 3D models

- Prefer the official KiCad library footprints: most are generated from data under the
  library conventions. A new footprint comes from the datasheet's recommended land pattern
  (or an IPC-7351 generator), with pin 1, courtyard, fab and silkscreen layers.
- KiCad 10 ships 3D models in STEP only. Every footprint references one with a path
  variable, never an absolute path; project models live in the project library.
- `kicad-cli pcb export step`: `--subst-models` swaps VRML references for STEP files of the
  same name, `--no-dnp` drops unfitted parts, `--include-*` adds tracks, zones or silkscreen.
- Open the export in the mechanical CAD, or render it: check every part is present, at the
  right height and orientation, and the board outline and holes match the enclosure.
- Mechanical data comes back as a DXF or STEP of the outline and keepouts, imported into the
  board's edge and user layers, never redrawn by hand.

## BOM and assembly files

- BOM fields: reference, value, footprint, manufacturer part number, supplier code, DNP. The
  supplier-code field name (an assembler's part catalogue number, for example) is a project
  parameter; the BOM export names exactly the columns the assembler's template asks for.
- `sch export bom --exclude-dnp` and `pcb export pos --exclude-dnp`; both from the same
  revision as the Gerbers.
- Position file origin and rotation: assemblers differ in their zero rotation for some
  packages. Check pin 1 and orientation of every polarised part in the assembler's preview.
- Fiducials if assembled (on the board or the panel rails), polarity and pin 1 on silkscreen.
- Some fabs accept IPC-2581 or ODB++ (one file with copper, drill, stack-up and BOM): use it
  when they do, Gerber X2 otherwise.

## Panelization

- KiCad has no built-in panelizer. Either the fab panelizes from the single board (state it
  in the order), or a script builds the panel (KiKit or an IPC API plugin, checked for the
  installed KiCad version).
- Rails, tabs, mouse bites or V-score, tooling holes and fiducials follow the fab's published
  panel rules; parts overhanging the edge need clearance from the break line.
- A panel is a fab output: generated by script from the released board, never edited by hand.

## Sources

- https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html (custom rules, teardrops, DRC options)
- https://www.kicad.org/blog/2026/03/Version-10.0.0-Released/ (rule editor, STEP-only models)
- https://docs.kicad.org/10.0/en/cli/cli.html (export options)
- https://pcdandf.com/pcdesign/index.php/2009-archive-articles/5305-the-new-ipc-2152
- https://resources.altium.com/p/ipc-2221-vs-2152-truth-about-pcb-trace-current-ratings
- TI, "Five steps to a great PCB layout for a step-down converter" (SLYT614)
- TI, AN-1229 SIMPLE SWITCHER PCB layout guidelines (SNVA054): https://www.ti.com/lit/pdf/snva054
- https://github.com/yaqwsx/KiKit
