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

- Walls: at least two perimeters (about 0.8–0.9 mm with a 0.4 mm nozzle; the slicer's extrusion
  width decides). A wall between one and two perimeters prints badly; three (about 1.2 mm) for a
  sturdy wall. Size walls as whole multiples of the extrusion width.
- Overhangs: up to about 45° from vertical without support is the safe rule; 45–60° often
  works depending on nozzle, cooling and material. Beyond that, support or redesign.
- Bridges: short ones print clean; beyond about 5 mm expect sag on the underside.
- Never create a closed cavity that needs internal support: it cannot be removed.
- Vertical holes print undersized (the nozzle squeezes inward): oversize them by a
  coupon-measured amount, or print undersized and drill or ream when accuracy matters.
- Horizontal holes sag at the top: teardrop or flat top, or turn the axis vertical when the
  hole must be round.
- Slicer settings change sizes: hole and contour (X-Y) compensation, elephant-foot compensation.
  Record them with the coupon; a changed profile voids the measured clearance.
- Every part needs a stable flat base. The first layers flare (elephant's foot): 45° chamfer on
  edges touching the plate; a fillet there is a steep overhang.
- Strength is anisotropic: layer bonds are the weak plane, often 10–25 % weaker than in-plane
  and far worse in some materials (fibre-filled, some PLA). Keep tension and bending stress in
  the layer plane: a beam, hook, clip or spring lies with its length on the plate. Never load a
  feature so that it peels its layers apart (a vertical post bent or pulled).
- Perimeters carry load, infill barely: add walls around a loaded feature before raising infill.
- A feature that needs another orientation becomes its own part.
- Pins under about 5 mm diameter are weak: fillet the base, or press a metal pin into a printed
  hole.
- Clearance starting points, per side, between printed parts: about 0.1–0.15 mm tight,
  0.2–0.3 mm sliding or hinged, 0.4–0.5 mm when the printer is unknown, uncalibrated or a
  service bureau's. Vertical (Z) clearance at least one layer height. Say whether a value is
  per side or on the diameter. Replace with the coupon value.
- Threads: self-tapping into a boss, heat-set inserts, or captive nuts below about M6. Printed
  threads only coarse (M6–M8 and up with a 0.4 mm nozzle), axis vertical, fine layers, tested.
- Text and detail: embossed or engraved at least one extrusion width wide.

## Resin printing (SLA / MSLA / DLP)

- Finer detail and tighter fits than filament. Maker minimums are tiny (a recent professional
  printer quotes 0.2 mm walls); a functional wall stays around 0.6–1 mm, a hollow shell
  1.5–2 mm (hollowing tools refuse under about 1 mm).
- Hollow volumes need drain holes, at least two, one as close to the build plate as possible:
  otherwise uncured resin stays trapped and the part can crack, and the closed cup creates
  suction on every peel. Size them per the printer maker, larger than the minimum to clean well.
- A concave shape facing the plate (a cup) traps resin and pressure: vent it or reorient.
- Minimum gap between parts printed assembled about 0.4–0.5 mm, or they fuse.
- Supports leave marks on the faces they touch: choose which faces carry them and say so.
  Unsupported overhangs and spans are short (a few mm); check the maker's guide.
- Large flat areas parallel to the build plate cause suction and warping: tilt the part.
- Post-cure shrinks the part slightly and changes its properties: measure fits after post-cure.
- Standard resins are brittle: no thin snap beam or self-tapping screw without a tough resin and
  a test.
- Material properties vary widely between resins: name the resin when stating a fit or a load.

## Machining

- Internal corners have the tool's radius: vertical corner radius at least a third of the
  cavity depth and somewhat larger than the tool radius (about 130 %) so the tool does not stall.
- Pocket depth up to about 4 × its width (or 3–4 × the tool diameter); deeper costs.
- Every feature must be reachable by a tool from a setup direction; count the setups and
  reduce them.
- Walls: about 0.8 mm minimum in metal, 1.5 mm in plastic (0.5 / 1.0 mm feasible, at a cost).
- Holes at standard drill sizes; depth about 4 × diameter recommended, 10 × typical.
- Threads from standard taps (M6 and up preferred); length 1.5 × diameter minimum, 3 ×
  recommended, more adds nothing; tap-drill depth beyond the thread.
- Typical tolerance about ±0.1 mm; ±0.02 mm is feasible but expensive. Tolerance only what
  matters, with a standard fit (e.g. H7/g6 for a sliding location) and a datum; untoleranced
  dimensions follow a general tolerance class stated on the drawing.

## Sheet metal

- Uniform thickness throughout; one material and gauge per part.
- Inside bend radius at least the thickness as a start, larger for hard tempers; use the radii
  the fabricator's tooling offers.
- Flat length from the fabricator's bend table or K-factor; generic K-factor 0.3–0.5 (about
  0.33–0.4 for tight radii, 0.5 above about 3 × thickness). A CAD default is a guess.
- Holes and slots at least 2.5 × thickness + bend radius from a bend (4 × thickness + radius
  for long slots), or they distort.
- Holes at least 1 × thickness from an edge (1.5–2 × preferred); hole diameter at least the
  thickness.
- Flanges at least 4 × thickness long. Bend reliefs where a bend meets an edge: at least one
  thickness wide, deeper than the bend radius.
- Expect about ±1° on bend angles and a few tenths across bends: locate fits on one face.
- Design flat-pattern first: check the unfolded part does not overlap itself.
- Fasten with self-clinching nuts and studs (edge distance from their catalogue), rivets, or
  tabs and slots, not threads in the sheet itself.

## Injection moulding

- Uniform wall thickness; transitions gradual. Thick sections sink and warp.
- Draft on every face parallel to the pull: 1–2° per side normal, 0.5° minimum on polished
  faces; textured faces add about 1.5° per 0.025 mm of texture depth (3° light, 5° medium).
- No undercuts without a reason: each one costs a slide or a lifter.
- Ribs at most 0.6 × the wall (0.4–0.6 ×), height up to about 3 × the wall, drafted; thicker
  ribs sink the opposite face.
- Bosses: wall at most 0.6 × the nominal wall, cored out, tied to walls by ribs or gussets.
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

- Before sizing a fit, know the process and, for a printer, the model, nozzle, material (brand
  and type), layer height and slicer profile. Without them, ask; never size from a table alone.
- One coupon per fit that matters: a short series of holes and pins (or slots and tabs) stepping
  the clearance by 0.05 mm, in the orientation the real part will have (vertical and horizontal
  holes differ). The printer maker's calibration prints (hole, X-Y, elephant-foot tests) count.
- An insert or screw hole gets its own coupon: e.g. 4.0, 4.1, 4.2, 4.3 mm for an insert whose
  maker says 4.0.
- The user makes it and reports which step fits; that value goes into the named parameter, with
  the machine, material, layer height and slicer settings it came from.
- Repeat when the machine, the nozzle, the material, the layer height, the slicer compensation or
  the orientation changes. A resin coupon is measured after post-cure.

## Sources

- Prusa Knowledge Base, Modeling with 3D printing in mind:
  https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135
- Prusa Knowledge Base, Hollowing: https://help.prusa3d.com/article/hollowing_117285
- Protolabs Network (Hubs), How to design parts for FDM 3D printing:
  https://www.hubs.com/knowledge-base/how-design-parts-fdm-3d-printing/
- Protolabs Network (Hubs), How to design parts for CNC machining:
  https://www.hubs.com/knowledge-base/how-design-parts-cnc-machining/
- Bambu Lab wiki, X-Y hole/contour compensation and elephant foot:
  https://wiki.bambulab.com/en/software/bambu-studio/xy-hole-contour-compensation,
  https://wiki.bambulab.com/en/software/bambu-studio/parameter/elephant-foot
- Stratasys, FDM design guide (clearances for assemblies):
  https://www.stratasys.com/siteassets/sdm/content---website-storage/design-guides/dg_sdm_fdm_0725a.pdf
- ORNL, Reducing mechanical anisotropy in extrusion-based printed parts:
  https://www.ornl.gov/publications/reducing-mechanical-anisotropy-in-extrusion-based-printed-parts/
- DoITPoMS, Fused deposition modelling: https://www.doitpoms.ac.uk/tlplib/add_manuf/fdm.php
- Formlabs, Form 4 design guide: https://formlabs.com/global/white-papers/form-4-design-guide/
- Formlabs, How to hollow out 3D models: https://formlabs.com/blog/how-to-hollow-out-3d-models/
- Protolabs, Sheet metal design guidelines:
  https://protolabs.com/services/sheet-metal-fabrication/design-guidelines
- The Fabricator, K-factor articles:
  https://www.thefabricator.com/thefabricator/article/bending/analyzing-the-k-factor-in-sheet-metal-bending-part-ii
- Protolabs, Design stronger molded parts (ribs):
  https://www.protolabs.com/resources/design-tips/design-stronger-molded-parts/
- Stratasys, Injection molding design guidelines (boss walls):
  https://stratasys.com/siteassets/sdm/resources/design-guidelines/injection-molding/injection_molding_design_guidelines_2017.pdf
- GrabCAD, Injection molding design guidelines (texture draft):
  https://grabcad.com/tutorials/helpful-injection-molding-design-guidelines
