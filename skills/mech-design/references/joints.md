# Joints: fasteners, clamps, slides, springs

Figures below are rules of thumb to size a first design. The project's measured values and the
fastener supplier's data override them.

## Fastener arithmetic, before drawing

Check against the room that remains once the contents are inside, not the empty envelope.

| Check | Rule of thumb | Compare with |
|---|---|---|
| Boss outside diameter, screw for plastics (PT type) | about 2 × thread diameter | radial room between contents and outer wall |
| Pilot hole, screw for plastics | about 0.8 × thread diameter (up to 0.88 × in filled or hard plastics), tuned on a coupon | the screw maker's chart for the material |
| Thread engagement | about 2 × thread diameter in plastic, 1–1.5 × in steel, more in soft alloys | depth available under the head |
| Head and seat | from the standard: ISO 4762 socket head M3/M4/M5/M6 Ø 5.5/7/8.5/10, height = d; ISO 7380 button head Ø 5.7/7.6/9.5/10.5, height 1.65/2.2/2.75/3.3; plus a counterbore clearance | wall thickness, half the part height |
| Heat-set insert hole | the insert maker's table (a common M3 insert, Ø 4.6 mm, takes a 4.0 mm hole), depth = insert length + at least 1 mm; printed holes tuned on a coupon | the insert's drawing |
| Heat-set insert boss | at least about 1.6 mm, or 3–4 perimeters, of solid wall around the insert | the same radial room |
| Clearance hole | ISO 273 fine/medium/coarse: M3 3.2/3.4/3.6, M4 4.3/4.5/4.8, M5 5.3/5.5/5.8, M6 6.4/6.6/7.0; a printed hole adds its coupon allowance | the part it passes through |

- Button heads (ISO 7380) have reduced loadability: not for high preload; use a socket head.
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
  decide if it is releasable. A printed snap beam lies with its length on the plate, so its
  bending stress stays in the layer plane.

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
- In a printed part, keep tension and bending stress in the layer plane, never across it: layer
  bonds are the weak plane (see `process-rules.md`).

## Sources

- EJOT, DELTA PT screw flyer (hole 0.8 × d, boss design):
  https://www.ejot.de/medias/sys_master/Industry_Flyer/Industry_Flyer/h11/hc7/9331662782494/EJOT-DELTA-PT-Flyer-08.23-en.pdf
- Heat-set insert hole table based on a common insert maker's dimensions:
  https://qidi3d.com/blogs/guides/heat-set-inserts-3d-prints
- Insert hole depth and wall: https://make.epfl.ch/wiki/public/spot_-_3d_printing/how_to_use_threaded_inserts,
  https://www.spirol.com/assets/files/inserts-for-3d-printed-assemblies-us.pdf
- ISO 273 clearance holes (chart):
  https://www.albanycountyfasteners.com/media/6b/b8/g0/1764944339/clearance-hole-chart.pdf
- ISO 4762 sample: https://cdn.standards.iteh.ai/samples/34460/06335046afaf46fb8e84d91a3eda001d/ISO-4762-2004.pdf
- ISO 7380-1 dimensions: https://fasten.it/norms/norm/din_en_iso_7380-1
