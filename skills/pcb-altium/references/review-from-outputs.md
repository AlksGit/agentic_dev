# Reviewing an Altium design from its outputs

The electrical content of the review is tool-independent: see the electrical review checklist
in `pcb-kicad`. This file covers how to get the facts from Altium outputs.

## Order of work

1. Freshness: outputs match the commit and variant under review (status report, dates).
2. Validation reports: ERC, DRC, differences. Summarise before reading anything else.
3. Netlist checks by script.
4. BOM against netlist, pick-and-place against BOM.
5. Schematic PDF read sheet by sheet with the electrical checklist.
6. Fab files: layer set, drill report, rules against the fab's capabilities.
7. Findings as a change list (below), each with its evidence.

## Netlist checks (Python, standard library)

- Protel netlist: component blocks in `[ ]` (designator, footprint, comment), then net blocks
  in `( )` (net name, then one `Designator-Pin` node per line). Confirm on a generated sample
  before parsing; EDIF is the alternative.
- Parse into `{net: set(node)}` and `{designator: (footprint, comment)}`; write the result as
  JSON so every later check and diff starts from the same data.
- Checks worth scripting:
  - single-node nets (a label typed once, a pin left floating);
  - auto-named nets (`NetU1_3`, `Net<designator>_<pin>`) on pins that leave a sheet: name them;
  - power nets: expected pins of each IC present (pin list from the datasheet table);
  - near-duplicate net names (`VCC_3V3` / `VCC3V3`, `SDA` / `I2C_SDA`): a split net;
  - each designator's footprint matches its package in the BOM;
  - no-connect pins as the datasheet allows.
- Diff two netlists (before and after a change): parts added or removed, footprint or value
  changed, nodes moved between nets. Every line of the diff maps to a line of the change list;
  any other line is an unintended change.

## BOM against schematic

- Designators in the BOM = designators in the netlist minus the variant's not-fitted parts.
- Quantity per line = number of designators on the line.
- Every fitted line: manufacturer, part number, value, footprint. Flag empty fields.
- Same part number on two footprints, or one footprint with two values on a line: a grouping
  error.
- Pick-and-place: same designators as the BOM (fitted only), each with layer, X, Y, rotation;
  parts on the bottom side listed as such.
- Read XLSX through the CSV export when possible; with the standard library, an XLSX is a ZIP
  of XML sheets (`xl/worksheets/sheet1.xml`, shared strings in `xl/sharedStrings.xml`).

## ERC and DRC reports

- Group violations by rule (or ERC type) and by net or designator; report counts and the
  first examples. A bare total hides the one short that matters.
- Check the DRC report is complete: no violation-limit warning, all expected rules listed.
- Read the exported `.RUL`: disabled rules, rules with scope `All` overridden by a higher
  priority rule, minimums against the fab's published capabilities in the fab's unit.
- Unrouted nets and "net antennae" are errors before fab, whatever the count.

## Schematic PDF

- Read the PDF with the agent's file reader, a few pages at a time; quote sheet and grid zone.
- Net names in the PDF must match the netlist; a name only in the PDF is a text, not a label.
- Check the title block on every page: revision, date, sheet number of total.

## Fab files

- List Gerber layers from X2 `%TF.FileFunction` attributes: every copper layer, both masks,
  both pastes if SMD on both sides, legends, profile, drill files plated and non-plated.
- Layer count matches the stack-up in the fab drawing.
- Drill report: smallest hole and tool count within the fab's capabilities; blind or micro
  vias only if the stack-up and the order include them.
- The visual check in a viewer (gerbv, the fab's online viewer, a reference viewer) is a human
  step: ask for it with the layers to look at and what to look for.

## Change list format (handover to a human)

One table per change request, in the project notes:

| # | Sheet | Designator.pin | Net before | Net after | Value/part | Reason | Source |
|---|---|---|---|---|---|---|---|
| 1 | Power | R12 | — | — | 10k → 0R | regulator enable must stay high | datasheet table 7.3 |
| 2 | MCU | U4.17 | SPI_CS | UART_TX | — | interface changed to UART | decision 2026-11-04 |

- One change per line; a layout change gets its own line (part, location, reason).
- Mark "not fitted" explicitly, never as an empty value.
- After the human's update: diff the netlist and BOM, then mark each line "done" with the diff
  line as evidence, or "not applied".

## Change log entry

Next to the project, dated, newest first, same words as the change list:

```
2026-11-04  rev B
  + U4.17: SPI_CS replaced by UART_TX (interface changed to UART).
  + R12: 10k -> 0R (regulator enable must stay high, datasheet table 7.3).
  + GND via added next to C5 for a shorter return path.
```

## Sources

- https://www.altium.com/documentation/altium-designer/design-tools-interfacing
- https://www.altium.com/documentation/altium-designer/pcb/drc/setting-up-running
- https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs/validation-reports
- https://www.altium.com/documentation/altium-designer/activebom
- Ucamco, The Gerber Layer Format Specification (X2 file attributes)
- ECMA-376 Office Open XML (XLSX package structure)
