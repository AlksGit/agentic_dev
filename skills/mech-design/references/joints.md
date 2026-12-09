# Joints: fasteners, clamps, slides, springs

Figures below are rules of thumb to size a first design. The project's measured values and the
fastener supplier's data override them.

## Fastener arithmetic, before drawing

Check against the room that remains once the contents are inside, not the empty envelope.

| Check | Rule of thumb | Compare with |
|---|---|---|
| Boss outside diameter, self-tapping screw in plastic | about 2 × thread diameter | radial room between contents and outer wall |
| Pilot hole, self-tapping in plastic | about 0.8 × thread diameter, tuned on a coupon | the supplier's chart for the material |
| Thread engagement | about 2 × thread diameter in plastic, 1–1.5 × in metal | depth available under the head |
| Head and seat | head diameter and height from the standard, plus a counterbore clearance | wall thickness, half the part height |
| Heat-set insert | insert outer diameter + wall of about 1.5–2 × the insert wall | the same radial room |
| Clearance hole | thread diameter + about 10 % (fine/medium fit) | the part it passes through |

- Write the result as a short table per fastener: needed, available, margin.
- When it fails, propose in this order: a smaller thread with a longer engagement, a
  heat-set insert or captive nut, a through-bolt with nut, a different joint (clip, bayonet),
  then a larger housing as a decision for the user.
- A thread cut in resin needs a smaller boss than self-tapping in filament, but less torque.

## Joint vocabulary

- Pick a few joint types for the product (screw into boss, through-bolt, snap clip, rebate
  and lid, spigot and bore) and reuse them.
- For each joint, one sentence: what holds, in which direction it is assembled, at which step,
  what load it carries, whether it is opened again.
- A lip or rebate locates a lid; it does not hold a lever, an arm or a strap.
- A snap fit: design the beam's strain below the material's limit, give it a lead-in, and
  decide if it is releasable. A printed snap beam lies flat on the plate, so it bends along its layers.

## Adjustable joints that clamp

A joint the user sets and locks is two surfaces held by a screw.
- The two halves must never meet. Seats that close exactly on their parting plane bottom out
  face to face before the screw grips what is between them. Offset each seat by a few tenths
  so it always closes on the ball, shaft or pad; that offset is the adjustment range, state it.
- A clamped pair of faces takes no shear: add a spigot (a boss in a bore) to centre the joint
  and carry the load.
- An opening must be much wider than the travel wanted, because what passes through it fills
  part of it. A neck of radius r leaving a ball of radius R uses `asin(r / R)` on its own (a
  third of a right angle when the neck is half the ball's diameter). Subtract it before quoting
  a range of motion, and keep the formula in the model, not in a comment.
- Clamping friction grows with the radius it acts on: make the pad as wide as the neighbouring
  geometry allows, measured, not guessed.
- A disc on the rotation axis keeps the same clearance as the joint turns: one check covers all
  positions; say so.
- Indexed adjustment: detents or graduations, with the step size stated.

## Slides

- Measure that the path is straight over the travel before designing anything: a rod does not
  slide through a bend, so a curved overlap is no slide at all.
- A concept model shows two tubes overlapping on a curve and reads as telescopic because nothing
  moves. Straightening both halves over the joint moves an approved shape: show how much straight
  run each amount of travel needs and how far the shape moves, and let the user decide.
- Engagement at least about 2 × the sliding diameter at full extension, travel on top, nominal
  position at mid-travel.
- Clearance for a sliding fit from a coupon; add an anti-rotation feature (flat, key, non-round
  section) when the slide must not turn.
- Lock the slide (screw, cam, detents) and state what holds it under load.

## Springs and flexures

- A spring breaks at its smallest radius: find it before committing. Two strips folded back on
  each other leave a few tenths of radius where the bending happens; an open vee does the job
  without it.
- A printed spring needs its layers along its length. If no orientation of the whole part gives
  that, the spring is a separate part printed in its own orientation and fastened on.
- State the force wanted and how it was estimated; the measured force on a printed sample is
  the `humain` check.

## Loads

- Name the load each joint sees (weight, lever arm, user's hand, cable pull) and its direction.
- A long arm on a small joint multiplies the moment: compute it, compare with what the joint
  type can hold (screw count and spacing, boss size).
- In a printed part, tension and bending run along the layers, never pulling them apart: layer
  bonds are the weak plane.
