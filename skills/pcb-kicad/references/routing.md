# Placement for routability, and the routing pipeline

## Placement method

1. Anchors placed by script from one geometry module: connectors at their edges, mounting holes,
   every IC, power parts, the switching-regulator cell per its datasheet layout, ESD next to its
   connector, test points, LEDs, buttons.
2. A greedy placer for the rest: decoupling first, each capacitor aimed at its pin; then
   reserve the silkscreen of placed parts; then each part aims at the most specific net it
   shares with a placed part (series resistor to its driver, pull-up to its pin). A spiral
   search on a fine grid (e.g. 0.25 mm) without courtyard overlap works.
3. Keepouts for screw heads (larger than the hole: head diameter plus margin), header pin-label
   rows, the differential-pair corridor and routing channels between blocks.
4. Bottom-side-only parts (test points, solder jumpers, unfitted parts) keep assembly
   single-sided. When a key reference has no room on top, print it on the bottom silkscreen
   right under the part, or only on the assembly drawing.
5. Silkscreen text never overlaps a pad, another courtyard or another text.

## Routability

- A dense board placed for short ratsnest and tight decoupling can plateau far from 0
  unconnected whatever the layer strategy. The usual cause: fine-pitch ICs boxed in by their
  capacitors, pull-ups and plane vias.
- Before signing off placement, check that every fine-pitch pin can escape to a via or a
  channel, and reserve that area so the auto-placer cannot fill it.
- When the board must grow, keep the reviewed floor plan and move whole blocks: connectors keep
  their edge distance, other blocks scale, holes stay in the corners. Then check collisions
  between blocks that moved by different amounts, and move tightly coupled parts together.

## Pipeline (always from a fresh board)

build board → prepare (planes, plane fan-out, critical routes, locked) → export DSN →
autoroute → import session and clean → fill zones → DRC with schematic parity.

- Critical routes by script first, locked: differential pairs, input power path, switching
  cell, Kelvin pairs, high-current paths, crystal. An A* router on a fine grid with the board's
  clearances is enough for these.
- The autorouter does not connect pads to planes: give each SMD pad of a plane net a short stub
  and a locked via, checked for clearance against pads, vias, holes, edge and plane region.
- Put those vias under IC bodies first; the space between pad rows is free on the outer layer.
- Class widths go into the DSN as the routing width: a wide ground class blocks fine-pitch
  pins. Give plane nets their own narrow class (current flows in the plane) and enable
  automatic neck-down for the remaining wide nets.
- Clean the import: vias below the minimum annular ring (shrink the drill), track stubs below
  the minimum width (widen them).
- Outer ground pours connect SMD pads solid; thermal reliefs only on through-hole, or small
  ground pads end up starved.
- Count results in KiCad's DRC after import, not in the autorouter's log: the numbers differ.
- Expect to clean dangling vias, hole-to-hole between fan-out vias, vias near the board edge.
- A finishing script can rip up and reroute unlocked copper all-or-nothing: if a pass would
  disconnect anything, undo it, so the unconnected count can only go down.

## Autorouter practicalities (Freerouting)

- KiCad 10 still exports Specctra DSN and imports SES (File menu, and `ExportSpecctraDSN` /
  `ImportSpecctraSES` in `pcbnew`): the autorouter stays an external step.
- Check the Java version the release needs (recent releases ask for a JRE 25); an older JRE
  refuses the jar. Install both outside the repository and point to them with an env var.
- Run headless: `-de board.dsn -do board.ses`, settings as `--section.key=value`, telemetry off
  (`--usage_and_diagnostic_data.basic_telemetry=false`, or `--feature_flags.offline_mode=true`).
  Read the release's CLI documentation and check the log: an unknown flag is ignored silently,
  and flags changed between 1.x and 2.x.
- A run stops improving after a number of passes; more passes do not help. Change the
  placement or the strategy instead.

## Diagnosing an incomplete route

- Dump tracks, vias, pads and the DRC's unconnected pairs, plot them (unconnected in a loud
  colour), whole board and zoomed on the worst IC.
- An almost empty layer next to many unrouted links from one IC means the escape is blocked,
  not the board too small.
- Keep a table of strategies tried and the unconnected count after import for each.
- At a plateau, present options with a recommendation: re-place, enlarge, add or repurpose a
  layer (an inner layer as signal next to a solid ground plane, power poured after routing),
  or finish by hand.

## Sources

- https://github.com/freerouting/freerouting (README and docs/command_line_arguments.md)
- https://www.kicad.org/blog/2026/08/KiCad-10.0.6-Release/ (Specctra DSN export fixes in 10.x)
