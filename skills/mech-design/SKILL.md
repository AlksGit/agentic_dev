---
name: mech-design
description: Domain knowledge for mechanical design for assembly and manufacture, independent of the CAD tool: fasteners, joints, part breakdown by process (FDM and resin printing, machining, sheet metal, moulding), adjustable joints and slides, clearances and tolerances. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when designing, framing or reviewing a part or an assembly meant to be made.
---

# Mechanical design for assembly and manufacture

Project facts (the processes and machines available, the materials, the measured clearances,
the fastener range, the approved shapes) live in the host `CLAUDE.md`; this skill holds what
is true for any part that has to be put together and made. Driving a particular CAD tool is
in its own skill (`cad-solidworks` for SOLIDWORKS).

## Start from the requirements

- Before drawing, write what is fixed, what must be adjustable (each adjustment with its
  range), what is out of scope, and how a concept will be judged.
- An adjustment that must be reproducible is indexed: detents, graduations or marks.
- State the use: who assembles it, in how long, with which tools, whether it holds hands-free.
- Ask how each part will be made before sizing anything that fits: the process, and for a 3D
  printer which one (model, nozzle, material, layer height, slicer profile). Hole and pin
  clearances, minimum walls and overhangs depend on that machine, not on the drawing; until
  the answer comes, size nothing that fits and say why.
- Two questions decide if a design is real: can it be put together, can it be made. They are
  separate; an assembly check answers only part of the first.

## Fasteners first

- Check the fastener fits before designing around it, against the room left once the
  contents are inside: boss diameter, thread engagement, and the head and its seat.
- The head is what usually fails: wider than the wall, taller than half a thin part.
- When it does not fit, say so with the numbers and propose an alternative; never shrink a
  boss until it is theoretical. Growing the housing is a decision for the user.
- Read `references/joints.md` when sizing a fastener, a clamp, a slide or a spring.

## How it goes together

- Reuse a small vocabulary of joints across the product, not one bespoke joint per interface.
- Every joint states its assembly direction and its place in the sequence; a joint nobody can
  describe in one sentence is not designed.
- Check interference along the insertion path, at several positions, not only at rest: the
  captive-part mistake.
- A joint carries the load it actually sees, not merely stays closed.
- Put a load-bearing interface on the part that holds everything else, never on a lid that only
  drops into a rebate.
- Say whether the assembly is opened again: serviceable and permanent need different joints,
  and the user chooses.

## Part families

- A new part carries the set's detailing: corner radii, edge breaks, wall thickness,
  proportions. Correct dimensions with a foreign look is a miss.
- No sharp external edge on a visible part: nothing manufactured has one.
- A shape someone edited by hand is the reference: carry the edit back into whatever
  regenerates it, or stop regenerating it.

## The process decides the part, and the breakdown

- Assign every part to a process and say it; a small precise part with a fit goes to resin or
  machining, a large tolerant one to filament.
- The process decides what is one part and what is two: a feature that needs another
  orientation, material or process becomes its own part, fastened on.
- Write the rules of the chosen process down and check the design against them one by one; no
  CAD tool warns that a part cannot be made.
- Print orientation is part of the design: state it per part, with its reason, as a
  recommendation nothing verified.
- Prefer features buildable from the planes and directions the part already has: an aperture
  at the split line instead of a window mid-wall.
- Read `references/process-rules.md` when designing or reviewing for FDM, resin, machining,
  sheet metal or moulding.

## Clearances and tolerances

- A clearance that matters comes from a test coupon on the real machine and material, never
  from a table; a table value is a starting point marked as such.
- Hold each functional clearance in one named parameter, so a measured value replaces the guess
  without touching geometry.
- Get the value from a coupon or the printer maker's calibration print, made in the part's
  orientation with the slicer compensation it will use; record those settings with it.
- Write whether a clearance is per side or on the diameter: the two are routinely confused.
- Mating parts made by different processes get the clearance of the worse one.
- Check clearances at the extremes of every adjustment, not at the default position.

## Measure what you claim

- Report a figure for what was actually done, not for something adjacent: the deviation from
  the plane used, not from the best-fit plane.
- Check a new metric once against a case whose answer is known before trusting it.
- Measure a property over the region that relies on it: straightness over the sliding length,
  not end to end.
- A clash figure says how much, never where: report its location too.
- After two rejections for the same reason, change the construction, not the parameters.

## What the agent verifies, what the human verifies

- The agent: fastener arithmetic, clearances against the named parameters, interference at rest
  and along the insertion path, ranges of motion computed, process rules checked one by one,
  mass and volume, single body per part.
- `humain`: the look and the family resemblance, the hand feel, the printed or machined fit,
  the strength under real use, the coupon measurements. Say what to print or make, and what to
  measure or try.

## Demander

- How each part will be produced; for 3D printing, which printer, nozzle, material and layer
  height, and the slicer's hole and elephant-foot compensation. Asked before any hole, pin or
  snap is sized.
- The clearances already measured on that machine, if any.
- The fastener range and the tools the assembler will have.
- Whether the assembly must be opened again, and by whom.
- The ranges of every adjustment, and whether each must be indexed.
- Any change to a dimension or shape the user has already seen or approved.

## Refus automatique

- A fastener drawn without its boss, engagement and head checked against the available room.
- A joint with no stated assembly direction, or checked for interference only at rest.
- A functional clearance hard-coded in several places, or not traced to a coupon or marked as a
  guess.
- A fit sized before the process and the machine are known.
- A printed part loaded so that it pulls or peels its layers apart.
- A part with no assigned process and machine, or one that breaks a written rule of its process.
- A closed cavity that needs internal support, or a hollow resin part without drain holes.
- A slide designed on a path not measured straight over its travel.
- A load-bearing interface on a cover or lid.
- A reported figure that measures something other than what it names.
