---
name: pcb-altium
description: Domain knowledge for working on Altium Designer PCB projects as an agent that cannot drive the tool, from the files it can read (project and OutJob text files, PDF schematics, netlists, BOM, Gerbers, ODB++, pick-and-place, STEP, ERC/DRC reports) to version control, variants, releases and handing changes to a human. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when framing, reviewing, releasing or preparing changes for an Altium board.
---

# PCB design with Altium Designer (agent reads, human edits)

Project facts (the board, its variants, the fab house, the output folder, who releases) live in
the host `CLAUDE.md` and the project's notes; this skill holds what is true for any project.

## What the agent can and cannot touch

- Never write an Altium file (`.SchDoc`, `.PcbDoc`, libraries, `.PrjPcb`, `.OutJob`, `.BomDoc`):
  a human edits in Altium; the agent prepares the change and checks the result.
- Never try to decode a binary design file for facts: most are OLE compound files (first bytes
  `D0 CF 11 E0`). The generated outputs are the interface; ask for them.
- Text files are readable: `.PrjPcb`, `.PrjPcbStructure`, `.OutJob` (INI style), exported
  rules `.RUL` (pipe-separated). Check the first bytes before assuming a format.
- Never say "changed", "fixed" or "routed" about the design: say "proposed" until a human has
  applied it and new outputs show it.
- Read `references/files-and-vcs.md` before touching the repository layout or `.gitignore`.

## Inputs to ask for

- A review needs outputs generated from the revision under review: PDF schematics, netlist,
  BOM, pick-and-place, Gerber X2 or ODB++, drill files, STEP, ERC and DRC reports.
- Check freshness first: dates in the OutJob status report, the commit they belong to, the
  variant in the file names. Stale outputs make a review worthless.
- Ask for the netlist in a text format (Protel or EDIF): it is what scripts compare.
- Ask for the DRC report as HTML or XML and the ERC from an OutJob validation output; a
  screenshot of the Messages panel cannot be checked again.
- Read `references/outputs-and-release.md` when reading or proposing an OutJob, a variant or
  a release.

## Version control

- Commit sources: project, schematics, PCB, project libraries, OutJob, variants, BomDoc, an
  exported `.RUL`, the change log.
- Ignore local history and previews: `History/`, `__Previews/`, `Project Logs for */`, `*.Zip`
  backups, `*Preview` files, `*.ldb` locks. Write patterns with `**/`: a pattern written for
  another folder name ignores nothing.
- Prove the ignore works: `git status --ignored` and `git check-ignore -v <file>`.
- Working outputs (`Project Outputs for */`) are regenerated, so ignore them; keep only what
  was sent to fab, in a folder named by revision and date, or as a release archive.
- Tag the commit the fab files came from; the tag name carries the board revision.
- Untracked copies of design files (`board_old.PcbDoc`, `board_test2.step`) are someone's
  experiment: list them in the report, never delete or commit them without asking.
- Binary files do not merge: one person edits a given schematic sheet or PCB at a time.
- A project managed by an Altium 365 Workspace is versioned there: do not also push it to
  another remote unless the project says how the two stay in sync.

## Design rules, ERC and DRC

- Design rules live in the `.PcbDoc`; ask for them exported to `.RUL` after each change and
  committed, so a rule change shows in a diff.
- Read the `.RUL` per rule: name, kind, scope expressions, `ENABLED`, `PRIORITY`, values.
  List disabled rules: a disabled impedance or clearance rule checks nothing.
- Convert values to the fab's unit before comparing; Altium shows metric values in mil.
- Rule minimums at or above the fab house's published capabilities, never below.
- Summarise a DRC by rule and by net, with counts; never a bare total.
- A batch DRC stops at its violation limit (500 by default): a report that hit it under-counts,
  shorts included. Check the report says it completed.
- Every remaining ERC/DRC warning or waiver is justified in the notes, one line each.
- Read `references/review-from-outputs.md` before reviewing a design or writing a check script.

## BOM, variants and release

- One BOM source: ActiveBOM (`.BomDoc`) when the project has one, else the part parameters.
- Every fitted line has a manufacturer part number; "not fitted" parts are absent from the BOM
  and the pick-and-place of that variant.
- Each variant has its own BOM, pick-and-place and STEP; the variant name is in the file name
  or the status report. Check the right variant was generated.
- Procurement alternates are not variants: a variant changes what is fitted, an alternate only
  where it is bought.
- Release state on the title block: revision, date, status; the outputs carry the same revision.
- The Project Releaser refuses unsaved or uncommitted files and failed validation outputs;
  a re-release to the same folder overwrites the previous one.
- The electrical review is tool-independent: see the electrical review checklist in `pcb-kicad`.

## Handing changes to a human

- Write a change list, one line per change: sheet, designator, pin, net before and after,
  value, reason, source (datasheet and table or section).
- Use net names, never "the wire near U3": the human must find each change without guessing.
- Add a dated entry to the change log next to the project, in the same words.
- After the human applies it: ask for fresh outputs, diff the netlist, re-run the checks, and
  close each line of the change list with its evidence.
- Read `references/review-from-outputs.md` for the change-list format and the netlist diff.

## Scripting (background)

- Altium runs DelphiScript (default); JScript and VBScript are legacy. Scripts run inside a
  licensed Altium on Windows: a human runs them, the agent may write them.
- The Altium 365 API (GraphQL) reads Workspace data: projects, releases, BOMs. Use it only when
  the project provides access; never ask for a token in chat.
- Never invent an Altium command, script call or API field: cite the documentation page.

`humain` criteria: every edit in Altium, generating outputs, the visual check of schematics,
layout and Gerbers in a viewer, the assembled board. State what to check; never claim it.

## Demander

- Board revision and release name before any release or fab order.
- Which outputs are committed and where (folder by revision, archive, Workspace release).
- Replacing a part of the validated BOM, or adding a variant.
- Any design rule relaxed or disabled.
- Deleting, renaming or committing untracked design file copies.
- Moving the project to or from an Altium 365 Workspace.

## Refus automatique

- An Altium file written by the agent, or a design fact "read" from a binary file.
- A review based on outputs older than the revision under review, or of the wrong variant.
- "DRC clean" without a completed report, or from a report that hit its violation limit.
- A rule below the fab house's capabilities, or disabled without a note.
- A change handed over without net names and reasons, or without a change log entry.
- History, previews, backups or working outputs committed.
