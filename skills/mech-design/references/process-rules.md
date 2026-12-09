# Process rules

Copy the rules of the chosen process into the task or the design note and tick them one by one
per part. Figures are common starting points; the project's machine, material and supplier
override them, and a fit that matters comes from a coupon.

## Choosing the process

| Part | Usually |
|---|---|
| Small, precise, with a fit to hold or fine detail | resin (SLA/DLP) or machining |
| Large, tolerant, functional prototype | filament (FDM) |
| Flat or folded, thin, stiff, cheap in quantity | sheet metal |
| Loaded, precise, few off, metal | machining |
| Many off, plastic | injection moulding (prototype in print, designed for the mould) |

- State the process per part in the design, not as an afterthought for whoever makes it.
- A feature that needs another process, material or orientation is a separate part.

## Filament printing (FDM)

- Minimum wall about two extrusion widths (0.8 mm with a 0.4 mm nozzle); prefer multiples of the
  extrusion width.
- Overhangs beyond about 45° from vertical need support; bridges stay short.
- Never create a closed cavity that needs internal support: it cannot be removed.
- Vertical holes print undersized: oversize them by a coupon-measured amount or plan to ream.
  Horizontal holes print with a sagging top: a teardrop or flat top avoids support.
- Every part needs an orientation with a stable flat base; add a chamfer, not a fillet, on the
  edge touching the plate (elephant's foot).
- Layer bonds are the weak plane: tension and bending run along the layers. A feature that
  needs another orientation becomes its own part.
- Typical starting clearance between printed parts: 0.2–0.4 mm for a sliding fit, less for a
  press fit; replace with the coupon value.
- Threads: self-tapping into a boss, heat-set inserts, or captive nuts; avoid printed fine
  threads.
- Text and detail: embossed or engraved at least about one extrusion width wide.

## Resin printing (SLA / DLP)

- Finer detail and tighter fits than filament; thinner walls are possible (around 0.6–1 mm
  for a functional wall).
- Hollow volumes need drain holes, at least two, or they trap uncured resin and can crack.
- Supports leave marks on the faces they touch: choose which faces carry them and say so.
- Parts keep curing and can creep: a press fit measured on a fresh print may change; measure
  again after post-cure.
- Large flat areas parallel to the build plate cause suction and warping: tilt the part.
- Material properties vary widely between resins: name the resin when stating a fit or a load.

## Machining

- Internal corners have the tool's radius: never draw a sharp inside corner in a pocket;
  give a radius at least slightly larger than the tool's.
- Deep narrow pockets are expensive: depth up to about 3–4 × the tool diameter.
- Every feature must be reachable by a tool from a setup direction; count the setups and
  reduce them.
- Holes at standard drill sizes; threads from standard taps, with tap-drill depth beyond the
  thread.
- Tolerance only what matters, with a standard fit (e.g. H7/g6 for a sliding location) and a
  datum; untoleranced dimensions follow a general tolerance class stated on the drawing.
- Thin walls vibrate and deflect under cutting: keep them thick enough for the material.

## Sheet metal

- Uniform thickness throughout; one material and gauge per part.
- Inside bend radius at least the thickness (material dependent); state the bend allowance
  the supplier uses.
- Holes and slots at least about 2 × thickness from a bend and about 1 × thickness from an
  edge, or they distort.
- Bend reliefs where a bend meets an edge; minimum flange length about 3–4 × thickness.
- Design flat-pattern first: check the unfolded part does not overlap itself.
- Fasten with self-clinching nuts and studs, rivets, or tabs and slots, not threads in the
  sheet itself.

## Injection moulding

- Uniform wall thickness; transitions gradual. Thick sections sink and warp.
- Draft on every face parallel to the pull direction (about 1° minimum, more on textured faces).
- No undercuts without a reason: each one costs a slide or a lifter.
- Ribs about 0.5–0.6 × the wall thickness to avoid sink marks; bosses tied to walls by ribs.
- Radii on all inside corners; sharp inside corners are stress risers and flow obstacles.
- State the parting line and the gate location as part of the design.
- A printed prototype of a moulded part tests the shape and the fit, not the moulded strength.

## Print and make instructions to deliver

Per part, state:
- process, material and machine class;
- orientation on the plate or in the fixture, and why (the surface that must come out true, the
  load direction, the cavity that must not face down);
- which faces carry supports;
- the clearances used and where each comes from (coupon, or table value as a guess);
- quantity, and anything to do after (ream, insert, post-cure, tap).

Say plainly that orientation and process choices are recommendations no tool verified.

## Coupons

- One coupon per fit that matters: a short series of holes and pins (or slots and tabs) stepping
  the clearance by 0.05–0.1 mm, made on the actual machine and material.
- The user makes it and reports which step fits; that value goes into the named parameter.
- Repeat when the machine, the material, the layer height or the orientation changes.
