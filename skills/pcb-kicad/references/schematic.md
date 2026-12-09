# Readable generated schematic

A generator that ends every pin in a stub and a label gives a schematic that passes ERC and
that no reviewer can follow. Draw it as a person would, from the first version.

## Root sheet

- A block diagram: sheet symbols in signal-flow order (power input left, controller centre,
  interfaces right, external connectors far right).
- A short description inside each block.
- Graphic arrows between blocks, labelled with the signal groups the two sheets actually share,
  computed from the netlist (e.g. "EN x4", "SPI", "USB D+/D-"). Arrows are drawing only;
  global labels keep the connectivity.

## Sub-sheets

- One dashed frame with a title per functional block (e.g. "3V3 buck", "Input protection").
- Inputs on the left, outputs on the right, passives next to the pin they serve.
- Chains drawn as chains: regulator, inductor, divider, output capacitors; shunt, amplifier, filter.
- Decoupling capacitors in a row with a note naming the pins they serve.
- Notes stay inside the block they explain.
- Hierarchical sheets above about 30 parts; one sheet per function.
- Every part has its footprint, part number, datasheet and supplier code fields filled.
- `PWR_FLAG` where ERC needs it; test points on rails and debug buses.

## Nets and wires

- Labels only where a net leaves the local circuit; every net keeps at least one label so its
  name survives. Rails stay power symbols.
- Explicit net names on every signal that matters; no anonymous nets.
- Orthogonal wires on the 1.27 mm grid, never through a symbol or text, no bend or wire end on
  another net, a junction dot on every T, few crossings.

## Method

- Connectivity in one script; block positions and I/O label placement in a separate layout
  file. A small orthogonal grid router can wire pins of one net inside a block.
- Before and after any layout change: export the netlist and compare parts, values,
  footprints, nets, nodes and symbol UUIDs; ERC stays at 0 errors.
- Export the PDF and one PNG per page; look at every page; list the remaining cosmetic flaws
  honestly instead of calling it clean.
- Deliver in stages, root block diagram first, then one sheet at a time, one commit per stage.
