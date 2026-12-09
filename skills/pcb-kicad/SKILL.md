---
name: pcb-kicad
description: Domain knowledge for printed circuit board design with KiCad driven by scripts (kicad-cli and jobsets, KiCad's bundled Python with the pcbnew SWIG API or the IPC API via kicad-python, an autorouter for slow signals), from specification and part choice to schematic, board setup, placement, routing and fabrication outputs. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when framing, designing or reviewing a KiCad board or the scripts that generate it.
---

# PCB design with KiCad (scripted)

Project facts (the board, its size and stack-up, its parts, the fab house and its limits) live
in the host `CLAUDE.md` and the project's notes; this skill holds what is true for any project.

## Scripted toolchain (Windows)

- Every change to a `.kicad_sch` / `.kicad_pcb` comes from a script, re-runnable from scratch;
  no one-shot hand edit. Commit the current state before a heavy scripted change.
- Write a design file only while KiCad is closed: the GUI overwrites the file on save. If unsure, ask.
- Locate `kicad-cli` and KiCad's Python through one helper (env var, then `PATH`, then the default
  install); never hardcode the path in each script.
- Record the KiCad version first: the scripting API depends on it. SWIG `pcbnew` (bundled Python
  only) is deprecated and removed in KiCad 11; keep its calls in one module so the move stays local.
- Mixing `pcbnew` with other libraries takes two steps: KiCad's Python dumps JSON, the system one uses it.
- Fab outputs and checks come from `kicad-cli` (or a committed `.kicad_jobset`), never GUI clicks.
- Commit sources, libraries, rules and jobsets; ignore local state (`toolchain.md`, Version control).
- Never invent a `kicad-cli` option: run `kicad-cli <cmd> --help` on this machine.
- Long jobs (autorouter, big renders) run in the background; wait for the notification.
- Write Python scripts to a file, then run them; inline heredocs break on some content.
- Read `references/toolchain.md` before writing a script that uses `pcbnew` or writes KiCad files.

## Pin and resource budget

- Keep a pin table in the notes from part selection on, with spare pins, and re-check it at
  every new requirement: a package that runs out of pins late forces a new MCU and a new layout.
- Check each pin's reset state, internal pulls and alternate functions in the datasheet table.

## Parts

- Every part number exists and is in stock at the assembler; pinout and footprint checked
  against the datasheet (cite revision and table), never from memory.
- Prefer the assembler's standard parts; each non-standard part adds a fee per order.
- Check stock per package: a part can be out in one package and available in another.
- Project symbols are copies of official ones with an identical, datasheet-checked pinout.
- Footprints from KiCad's official libraries, else generated from the datasheet land pattern.
- Every footprint has a STEP model: a missing one leaves a hole in the mechanical export.
- Part fields (footprint, part number, datasheet, supplier code) come from one BOM source; the
  supplier-code field name is a project parameter, the one the assembler's BOM format expects.

## Electrical review checklist (tool-independent)

- Open-drain vs push-pull: an open-drain driver cannot pull an active-high input high.
- Power muxes and ideal diodes: walk every control-pin combination through power-up and
  brown-out; a control pulled to a rail that rises late can select the wrong source.
- Inputs on a connector: ESD clamp voltage against the IC's absolute maximum; add a series
  resistor when it is above.
- Back-powering: what happens when the connected device powers a node while the board is off.
- Unused CMOS inputs tied high or low, as the datasheet demands; enables with internal pulls
  checked for their state at reset.
- Thresholds as min/typ/max with resistor tolerance, offset, hysteresis and rail tolerance.
- Total capacitance on a bus-powered rail within the bus standard's limit.
- Layout needs written down for placement: Kelvin sense, switching loop, sensitive nodes.
- Every calculation and every remaining ERC/DRC warning justified in the notes.

## Schematic readable by a human

- A schematic of stubs and labels passes ERC but nobody can read it: draw real circuits from the start.
- Root sheet is a block diagram in signal-flow order, arrows labelled with the signal groups the
  netlist says two sheets share. Sub-sheets: one titled frame per functional block, inputs left,
  outputs right, passives next to the pin they serve.
- Labels only where a net leaves its local circuit; rails stay power symbols.
- Connectivity has one source script; layout positions live in a separate data file.
- A layout change must leave the netlist identical (parts, values, footprints, nets, nodes,
  symbol UUIDs); compare the exported netlist before and after.
- Read `references/schematic.md` when generating or re-laying out a schematic.

## Fab rules and board setup

- Board minimums at or above the fab house's published capabilities (track, clearance, annular
  ring, hole-to-hole, silkscreen text height and width), never below.
- Clearance compatible with the finest pitch on the board, including in power classes.
- Impedance computed on the fab's actual stack-up and confirmed by the fab, never a generic one.
- Track widths for current from IPC-2152 (it replaces the IPC-2221 charts) for the stated
  temperature rise, each layer with its own copper weight; note planes and board thickness used.
- Net classes list power nets explicitly: a pattern is tried as wildcard and as regex, and a net
  can match several classes, merged by their order; check the effective class per net.
- Fab limits net classes cannot express go in committed `.kicad_dru` custom rules, checked by DRC.
- Read `references/board-rules.md` for rules files, current, impedance, BOM, STEP and panels.
- Board size, origin, holes and keepouts live in one module that every script imports.
- A rule change is a decision: written in the notes with its calculation, raised at the checkpoint.

## Placement, then routing

- Placement is reviewed and accepted before any routing starts.
- Anchor by hand: connectors, holes, every IC, power parts, the full switching-regulator cell as
  its datasheet shows, ESD at its connector. Then place the rest, decoupling first, each
  capacitor aimed at the pin it decouples.
- Reserve escape room around every fine-pitch IC: one track per pin must reach a via or a
  channel. A board placed only for short ratsnest may be unroutable.
- Plane vias go under IC bodies first; a ring of vias around a package walls in its pins.
- Route critical nets by script first (switching loop, differential pairs, sense pairs, high
  current, crystal); the autorouter only finishes slow signals.
- Rebuild the board from a fresh file for each routing run; never patch a board that has copper.
- Read `references/routing.md` before running or debugging the autorouter pipeline.

## Outputs and checks

The agent verifies itself, with numbers in the report:
- ERC 0 errors after each schematic change; DRC with schematic parity after each board change,
  zones filled first (`--schematic-parity --refill-zones`): 0 errors, 0 unconnected, before "routed".
- Exported netlist against the design description; BOM quantity against the schematic.
- Decoupling distance per capacitor; the DRC summarised by type and by net, not a bare count.
- Renders (schematic pages, layers, 3D) exported and looked at before reporting.
- Gerbers, drill, position file and BOM in the fab's format via `kicad-cli`; unfitted parts out
  of BOM and position file.

`humain` criteria: the look of the schematic and layout, the assembled board, bring-up and
anything measured on hardware. State what to check; never claim it.

## Demander

- Board size, layer count, stack-up, fab house, connectors, current budget.
- Replacing a part of the validated BOM.
- Any DRC/ERC rule changed or relaxed, or a net class width changed.
- Enlarging the board, adding layers or re-placing after a routing plateau: present options.

## Refus automatique

- A design file changed by hand or by a non-reproducible step, or written while KiCad is open.
- A part number, pinout or footprint not checked against its datasheet.
- A board rule below the fab house's capabilities, or a rule relaxed without a note.
- "Routed" or "done" without a DRC report at 0 errors and 0 unconnected.
- A schematic layout change that changes the netlist.
- An invented `kicad-cli` option.
