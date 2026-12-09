# Outputs, OutJobs, variants and release

## OutJob (output job file)

- An `.OutJob` lists outputs grouped by category (Report, Fabrication, Assembly,
  Documentation, Validation, Export) and output containers: PDF, folder structure, printer.
- Each output names its source document (`OutputDocumentPath<n>`, a PCB or `[Project]`), its
  type (`OutputType<n>`, e.g. `Gerber X2`, `BOM_PartType`), whether it is enabled
  (`OutputEnabled<n>`) and per container (`OutputEnabled<n>_OutputMedium<m>`).
- The variant is set per output group (`VariantName=`); one OutJob produces one variant.
  Projects with several variants need one OutJob per variant, or one release per variant.
- Reading an OutJob, report: outputs enabled, source document, variant, container and
  folder, absolute paths. A disabled output or a wrong source PCB explains a missing file.
- Propose OutJob changes as a list (output, setting, old, new, reason); the human applies them.
- After a run, the folder container writes a status report (`Status Report.Txt`): output type,
  source document and variant, files generated, end time. Read it before any generated file.

## Outputs worth asking for

| Need | Output | Notes |
|---|---|---|
| read the circuit | Smart PDF of schematics | searchable text; one page per sheet |
| check connectivity | netlist, Protel or EDIF | text; written to `Generated\Netlist Files` |
| check parts | BOM (CSV or XLSX) per variant | from ActiveBOM if the project has one |
| fab | Gerber X2 (or RS-274X) + NC drill, or ODB++, or IPC-2581 | one set, not a mix |
| assembly | pick-and-place CSV per variant, assembly drawing PDF | fitted parts only |
| mechanics | STEP per variant | check it opens and has every part body |
| validation | ERC, DRC, differences, footprint comparison reports | HTML |

- Gerber X2 carries attributes (`%TF.FileFunction`, `%TF.Part`): a script can list layers
  without trusting file names.
- The drill report (`.DRR`) lists tools and hole counts: compare with the fab's limits.
- Differences report: schematic against PCB. Any difference means the PCB is not updated
  from the schematic (or the reverse) and the outputs disagree with each other.

## Validation outputs

- ERC report: violations of the project's electrical and drafting checks, levels no report,
  warning, error, fatal.
- DRC report: batch DRC of the PCB, as HTML, TXT or XML. Lists only rules enabled for batch
  checking. A report that hit "stop when n violations found" (500 by default) is incomplete.
- In a release, validation outputs set to fail block the release: that is what they are for;
  do not propose turning them off to get a release through.
- The Validate stage of a release uses the OutJob's checks, not the project's ERC settings:
  check both agree.

## Variants

- A variant changes components per instance: fitted, not fitted, or alternate part
  (different value or part number). It is defined in the project, not in a copy of the board.
- Output file names and the status report carry the variant name (`(VariantA)`): check it.
- The not-fitted list must be the same in BOM, pick-and-place, assembly drawing and STEP.
- The ActiveBOM consolidated view shows quantities per variant; ask for it when variants differ.
- A procurement-only change (other supplier, same function and footprint) is an ActiveBOM
  alternate, not a new variant.

## Title block and revision

- Schematic and drawing title blocks read project or document parameters (`Revision`,
  `Date`, `Status`, `DrawnBy`): ask for parameters, not typed text, so every sheet agrees.
- Before a release: every sheet shows the same revision, the fab drawing shows the same
  revision, the board silkscreen carries it.
- Revision rule (a project parameter): a new board revision for any copper change; a BOM-only
  change may stay on the same board revision with a new assembly revision.

## Project Releaser

- Online (Workspace) release: data stored as revisions of a project item, with lifecycle.
- Offline release: target "Unmanaged - Folder" or "Unmanaged - Zip".
- Stages: configure, validate (OutJob validation outputs), generate, review, pack (Zip only),
  execution report.
- Pre-release checks: project and files saved; files committed to version control if any;
  each data set has a target folder; documents outside the project folder are flagged.
- Data sets: Sources (project snapshot), Fabrication, Assembly (base and one per variant),
  Custom. Default folders: `Sources`, `Fabrication`, `Assembly`, `Assembly <Variant>`.
- A re-release with the same folder names overwrites; put the revision in the output path.
- An empty release is often a bad output path: use a local, writable folder on the project's
  drive.

## Release checklist (agent side)

1. The tag or commit to release is named; the working tree is clean.
2. Fresh outputs exist for that commit and each variant; status reports read.
3. ERC and DRC complete, summarised, each remaining item justified.
4. Netlist and BOM checks passed (`review-from-outputs.md`).
5. Title blocks, fab drawing and silkscreen show the same revision.
6. Change log has a dated entry for the revision.
7. The human visually checks the Gerbers in a viewer and signs off; the agent never claims it.

## Sources

- https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/design-release/local
- https://www.altium.com/documentation/knowledge-base/altium-designer/empty-project-release-caused-by-output-path-configuration
- https://www.altium.com/documentation/altium-designer/preparing-for-manufacture/output-jobs/validation-reports
- https://www.altium.com/documentation/altium-designer/activebom/creating-document
- https://www.altium.com/documentation/knowledge-base/altium-designer/using-activebom-alternates-to-avoid-variant-based-sourcing-revisions
- https://www.altium.com/documentation/altium-designer/design-tools-interfacing (netlist formats)
- https://www.altium.com/documentation/altium-designer/pcb/drc/setting-up-running
- https://www.altium.com/documentation/knowledge-base/altium-designer/batch-drc-reports-no-shorts-when-the-violation-limit-is-reached
- Ucamco, The Gerber Layer Format Specification (X2 attributes)
