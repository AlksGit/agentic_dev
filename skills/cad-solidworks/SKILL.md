---
name: cad-solidworks
description: Domain knowledge for driving SOLIDWORKS through the SOLIDWORKS API (a COM interface) from Python (pywin32), VBA or C#, to build native parts, assemblies and exports. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing a script that creates or edits SOLIDWORKS documents.
---

# SOLIDWORKS API

Project facts (the SOLIDWORKS version, where parts live, which files were edited by hand, the
units and templates) live in the host `CLAUDE.md`; this skill holds what is true for any
project that scripts SOLIDWORKS. Design rules that do not depend on the tool are in
`mech-design`.

## Before promising anything

- Check SOLIDWORKS is installed, its COM class registered and a binding available on this
  machine; never assume it from the task.
- A native part with a feature tree is the deliverable when someone will edit it; a STEP alone
  imports as a dumb solid.
- Reading properties, configurations or references needs no session: the Document Manager API
  does it without SOLIDWORKS running, but needs a licence key no older than the files' version.

## The application belongs to the user

Closing through the API discards unsaved changes without asking. This rule comes first.
- Never close a document the script did not open; never quit an instance the script did not
  start.
- Decide ownership from the process list: snapshot the process ids before connecting, read the
  instance's own id (`GetProcessID`), and own it only if that id is new. No id: not yours.
- Never infer ownership from which connect call succeeded: a COM-launched instance may not be
  in the running-object table, and "create" then silently joins it.
- Do not change the visibility or the window of an instance you joined.
- Quitting may return before the process ends, or never end it: wait on the process you
  started, then kill it, so no file stays locked.

## Binding and calls

- A member that seems absent is usually missing early binding: generate the wrapper from the
  type library file before concluding the API cannot do it.
- Generate the constants library too and write `swEndCondBlind`, never `0`.
- API units are metres and radians whatever the document shows; convert in one place.
- Check every return as you make it and raise with the name of what failed; a `False` three
  calls upstream looks like an API limitation downstream.
- Some calls return nothing even on success: verify those by their effect.
- Read the whole signature, and the highest-numbered version of the method, before deciding a
  feature cannot do something. Never write a member the help marks obsolete.
- For speed out of process, set `CommandInProgress` around a batch of calls and suspend the
  view's graphics update; restore both in a `finally`.
- Read `references/com-binding.md` when connecting or launching, generating bindings, passing
  null objects, output parameters or numeric arguments, or when a call fails with a type
  mismatch or "server execution failed".

## Building features

- Never guess a name in the tree: snapshot the tree, create, diff, use the one new name, raise
  if the diff is not exactly one. Names shift with every optional feature.
- Sketch on a named reference plane, not on a face picked by a point.
- Select edges by walking the body's topology, not by picking a point.
- Measure a direction flag or a plane's sketch-axis mapping once, on a probe solid of known
  size; extrude and cut read the same flag oppositely.
- Start a feature that must merge inside the existing material, never on a coincident face.
- A revolve is sketched on a plane that contains its axis; when no plane does, rotate the
  part's frame rather than building a plane on a 3D curve.
- Read `references/features.md` when building sketches, cuts, sweeps, revolves or splines, or
  when choosing how to check a feature.

## Verify what a feature did, never that it was created

- Measure the volume before and after every material-changing feature against a stated
  expected figure; do not move on until they agree.
- When the figure has no closed form, bound it between the extremes the geometry allows;
  never widen a tolerance until it passes.
- Volume says how much, never where: also check a position (a face height, a body's box).
- Count solid bodies at the end of every part and require one, unless the part is meant to be
  multibody.
- Rebuild and read each feature's error code; the rebuild call can answer true over a broken
  tree. A part with a rebuild error is not done.
- Prove the tree is editable: drive a real dimension, rebuild, check the geometry followed,
  restore, then save.

## Assemblies

- A placed component is not a held one: mate every component; an unmated assembly proves
  nothing.
- Insertion places the bounding-box centre, not the part origin, at the given point.
- Read every component's position back in assembly coordinates.
- Re-run interference detection on the reopened file; print the volume and the box of each
  interference body.
- Read `references/assemblies.md` when inserting components, adding mates or running
  interference detection.

## Files and exports

- Reopen every exported STEP or STL and check its body count and box; an export that wrote a
  file is not an export that wrote the part.
- Generated CAD is not byte-reproducible: every regeneration is a full-file diff. Commit the
  files the project versions by name, never a whole folder (lock files `~$*`, received CAD).
- A part edited by hand is never regenerated: the file is the source. Carry the edit back into
  the script, or stop regenerating that part.
- Assemblies store absolute paths to their parts: after a move, relink and check, and know
  that an assembly opened from another checkout or worktree loads the parts at the stored path.
- Scripts build file paths through one helper, never by hand.

## What the agent verifies, what the human verifies

- The agent: rebuild errors, body count, volume against expected, positions and boxes, mates
  fully defined, interference result, a driven dimension, exported files reopened.
- `humain`: the look, the family resemblance, the hand feel, the printed or machined fit. Say
  which file to open, which view, what to look for.

## Demander

- Which SOLIDWORKS version and templates, and whether a running session may be used.
- Which parts were edited by hand and must not be regenerated.
- Which files are versioned (native, STEP, STL), and where generated files go.
- The dimension that separates the product's variants, to use as the editability proof.

## Refus automatique

- A `CloseDoc`, `CloseAllDocuments` or `ExitApp` on a document or instance the script did
  not provably open.
- A material-changing feature with no measured check, or a tolerance widened to pass.
- A feature name, sketch name or plane picked by guess or by position in the tree.
- An unchecked API return.
- An assembly component placed but not mated, or positions never read back.
- A whole output folder staged, or a hand-edited part overwritten by its generator.
- A magic number where a constant from the constants library exists.
