# Altium project files and version control

## File types

| File | Content | Agent |
|---|---|---|
| `.PrjPcb` | project: document list, variants, output path, options (INI text) | read |
| `.PrjPcbStructure` | sheet hierarchy (text) | read |
| `.PrjPcbVariants` | variant data (seen binary) | no |
| `.SchDoc`, `.SchLib` | schematic, symbol library (OLE binary; ASCII on export) | no |
| `.PcbDoc`, `.PcbLib` | board, footprint library (OLE binary) | no |
| `.OutJob` | output job: outputs, containers, variant, paths (INI text) | read |
| `.BomDoc` | ActiveBOM document, one per project | check first bytes |
| `.RUL` | design rules exported from the rule editor (pipe-separated text) | read |
| `.PCBDwf` | draftsman drawing (binary) | no |
| `.IntLib`, `.DbLib` | integrated and database libraries | no |

- Binary check: an OLE compound file starts with `D0 CF 11 E0 A1 B1 1A E1`; an ASCII
  schematic starts with `|HEADER=`. Read 8 bytes in Python, never open the file in Altium.
- Rule lines in a `.RUL` look like
  `RULEKIND=Clearance|SCOPE1EXPRESSION=InNetClass('PWR')|NAME=Clr_PWR|ENABLED=TRUE|GAP=8mil|...`.
  Split on `|`, then on the first `=`; a script can tabulate rules and diff two exports.
- The `.PrjPcb` lists `GeneratedDocument` entries (DRC reports, BOMs) and `OutputPath`:
  where the working outputs land.
- An `.OutJob` may hold absolute paths to local templates (a BOM template on one PC's
  drive): flag them; outputs fail or change silently on another machine. Templates belong
  in the repository, referenced by a relative path.
- KiCad can import Altium `.SchDoc`/`.PcbDoc`. The import is lossy: use it at most to look,
  never as the source of a design fact or a change.

## Repository layout

- One folder per board revision only if the revisions are maintained in parallel; otherwise
  one folder and tags per revision.
- Keep every project document inside the project folder: the Project Releaser asks about
  external files, and a clone on another PC breaks paths.
- A text change log sits next to the `.PrjPcb`, listed in the project so it travels with it.
- Name experiments: a copy called `board_test2.PcbDoc` or `board_final_final.step` is lost knowledge.
  Prefer a branch; if a copy is needed, name it after its purpose and date.

## .gitignore

Starting point (Altium part only), patterns valid at any depth:

```
**/History/
**/__Previews/
**/Project Logs for */
**/Project Outputs for */
*.SchDocPreview
*.PcbDocPreview
*.PcbDoc.htm
*.Zip
*.ldb
debug.log
```

- `History/` holds local-history ZIP copies of each saved file, with a timestamp in the name:
  the repository is the history.
- `Project Outputs for */` is excluded by default in Altium 365 Workspace projects too: it
  can be regenerated from sources.
- `*.htm` and `*.PcbDoc.htm` are auto-conversion notices; `*.ldb` are database-library locks.
- A blanket `*.Zip` also ignores a release archive: commit releases in a folder with a
  `!` exception, or attach them to the tag.
- Verify: `git status --ignored --short` lists what is ignored; `git check-ignore -v <path>`
  says which pattern matched. A pattern written for a folder named `Board/` matches nothing
  when the project folder has another name.
- Already tracked files stay tracked after a new pattern: `git rm --cached` them, with the
  user's go.

## What to commit for a fab order

- The sources at the tagged commit are the reference; the fab files are a convenience copy.
- Commit the package actually sent (Gerber X2 or ODB++, drill, BOM, pick-and-place, assembly
  and fab drawings PDF, STEP, status report) under `releases/<rev>_<YYYY-MM-DD>/` or attach
  it to the tag. Never mix it with working outputs.
- Commit message names the revision and the date sent; the tag points to that commit.

## Binary files in git

- No merge: one person per document at a time; announce who edits which sheet or board.
- `git diff` on a binary is useless: review through regenerated outputs (netlist diff, BOM
  diff, `.RUL` diff, PDF pages).
- Altium's Git support works on files only; the repository is created outside Altium. HTTP(S)
  remotes only. Git LFS support is partial and gated by an advanced setting: do not enable it
  without the project's decision.

## Altium 365 Workspace versus git

- A Workspace project is stored in the Workspace's own Git repository; history, comments and
  releases are seen in the Workspace, not in an external repository.
- A project under external version control can be mirrored in the Workspace ("simple sync"),
  but some Workspace features need native Workspace version control; the commit history stays
  in the external client.
- Migrating to a managed Workspace project cuts the link with the old repository.
- The project says which one is the master. Never push the same project to two masters.

## Sources

- https://www.altium.com/documentation/altium-designer/using-external-git-version-control
- https://www.altium.com/documentation/knowledge-base/altium-365/specify-sub-folders-and-files-within-a-project-folder-to-be-version-controlled-in-altium-365-workspace
- https://altium.com/documentation/altium-designer/project-auto-save-local-history
- https://www.altium.com/documentation/altium-designer/making-existing-project-available-in-workspace
- https://www.altium.com/documentation/altium-365/project-history
- https://dev-docs.kicad.org/en/import-formats/altium (OLE container, ASCII schematic header)
- https://altium.com/documentation/altium-designer/sch-dlg-schconfirmfileformatformfile-format-sch-ad
- https://blog.mbedded.ninja/electronics/general/altium/altium-version-control
- Community `.gitignore` template for Altium (toptal gitignore API, `altium`)
