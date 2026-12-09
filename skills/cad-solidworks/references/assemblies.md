# Assemblies through the SOLIDWORKS API

An assembly is where SOLIDWORKS gives an objective verdict on a fit: interference detection.
The verdict is worth something only if every component is held where you think it is.

## Inserting a component

- The file must already be loaded: open it (silently) before inserting it.
- `AddComponent5` puts the component's bounding-box centre at the given point, not its origin.
  Asking for the origin shifts every part by half its own size: a lid ends up mid-cavity,
  biting into the wall. Read the part's box first, add its centre to the target position.
- The help calls that placement approximate: set `Component2.Transform2` afterwards, or insert
  with an explicit transform (`AddComponents3`), when the position matters before mating.
- The first component is fixed, the others float. Fix nothing else implicitly; mate it.
- After insertion, read the position back: `Component2.Transform2.ArrayData` (16 values:
  rotation 0–8, translation 9–11 in metres, scale 12, 13–15 unused) and the
  component's box. "No interference" is also what a part that flew elsewhere reports.

## Mating by planes

Mating the three default planes of a component to the assembly's removes all six degrees of
freedom in three mates and states the intent: this part shares the assembly frame, offset by
these distances.

1. Clear the selection.
2. Select the assembly plane, then the component plane with append, both with the same mark.
   `AddMate5` takes no entities: it consumes the selection. It is obsolete since 2018:
   `CreateMate` takes a mate data object (`CreateMateData`, cast to the mate type) holding the
   entities. Use `CreateMate` where the installed version has it.
3. Address the component plane by its compound name, `<plane>@<instance-n>@<assembly>`; only
   `<plane>` is localised.
4. Map axes deliberately and write the mapping in the code: front plane holds depth, top plane
   the vertical, right plane the lateral. A wrong mapping constrains the part perfectly in the
   wrong place.
5. Coincident where the offset is zero, distance where it is not. A distance is an absolute
   value; its sign is the flip flag. Backwards, the part sits on the far side of the plane,
   outside everything, and interferes with nothing.
6. With `AddMate5`, the error status is an output parameter: under early binding it comes back
   in the result, do not pass it.
7. Check the mate was created and the component is fully defined (no `(-)` prefix, no
   remaining degrees of freedom).
8. Read positions back in assembly coordinates, save, reopen, and run the checks again. A mated
   assembly never reopened has not been tested.

Other mates (concentric on a hole axis, coincident on a face) are fine when the part's planes
do not express the intent; select faces by walking topology, not by picking a point.

## Interference detection

- Use the assembly's `InterferenceDetectionManager` property (interface
  `IInterferenceDetectionMgr`); set its options explicitly, read `GetInterferences`, then call
  `Done` to end the session.
- Multibody parts report one entry per body pair: a populated circuit board yields hundreds.
  Turn off `IncludeMultibodyPartInterferences` first to make the result readable.
- Separate contact (coincident faces, no shared volume) from real overlap: set
  `TreatCoincidenceAsInterference`, and say which setting the figure uses.
- It checks the whole assembly, not a chosen pair: filter the entries by component.
- An interference volume says how much, never where. For each entry, print the components,
  the volume and the box of the interference body. The box turns a number into a diagnosis;
  the obvious culprit is often wrong.
- Expected zero: assert zero. Expected contact only: assert zero volume with coincidence
  excluded.

## Insertion path

- Interference at rest proves nothing about assembly: parts can interlock in their final
  position with no way to get there.
- Check along the insertion direction: drive the mate distance through several positions from
  clear to seated, run interference at each, and report each result.
- Any part that has to pass another (a lid past a clip, a shaft through a bore) gets this check.

## Files

- An assembly stores absolute paths to its parts. Opened from another checkout or a git
  worktree, it loads the parts at the stored path, not the ones beside it.
- After moving parts, relink the references (replace component, or the Pack and Go /
  reference-update API) and check every component resolves to the intended file.
- Large inputs (a received board model, a scanned part) make the assembly heavy; reference
  them, never copy them into every generation.

Sources: help.solidworks.com SOLIDWORKS API Help (IAssemblyDoc AddComponent5, AddMate5,
CreateMate, InterferenceDetectionManager; IMathTransform ArrayData); SOLIDWORKS user forum
(IInterferenceDetectionMgr options and scope).
