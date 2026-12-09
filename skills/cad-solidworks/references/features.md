# Building and checking features

## Names: read them back, never guess

A guessed name usually matches something real, so the call succeeds and does the wrong thing.
- Numbering is per kind: a 3D sketch is `3DSketch1`, not `Sketch1`. Selecting a wrong name
  answers `False`, and everything after fails for reasons that look unrelated.
- Features create named entities of their own: a sweep with its own circular profile creates
  a sketch and takes the number the next sketch expected. Selecting that number extrudes the
  wrong profile.
- The newest feature is not last in the tree: folders, notes and lights follow it.
- One optional feature (a variant-only hole) shifts every later name by one; volume checks may
  still pass.

Wrap creation once and use it everywhere:

```python
def feature_names(model):
    names, f = [], model.FirstFeature()
    while f:
        names.append(f.Name)
        f = f.GetNextFeature()
    return names

def created(model, action, what):
    before = set(feature_names(model))
    action()
    new = [n for n in feature_names(model) if n not in before]
    if len(new) != 1:
        raise RuntimeError(f"{what}: expected one new feature, got {new}")
    return new[0]
```

Use it for sketches (`begin_sketch` / `end_sketch`) and for every feature you later select.

## Selection

- Sketch on a named reference plane. A face picked by a point resolves along the view
  direction: a point on a near rim can select the far face, and after a shell the centre of an
  opening is empty and the pick lands on whatever is behind it.
- Pick a face by an interior point only where a face certainly exists.
- Select edges by walking the body (`PartDoc.GetBodies2` → `GetEdges` / `GetFaces`) and
  filtering on geometry (length, direction, position). Picking an edge at a corner lands on a
  neighbour and returns fewer entities: a fillet on three corners of four.
- `SelectByID2` with the right mark; clear the selection before every operation that consumes
  it, or the previous selection leaks in.

## Directions and frames

- Extrude and cut read the same-looking direction flag the opposite way. Wrong, the cut runs
  into empty space and returns `None`, or clips something else by a plausible amount.
- Settle each flag with a probe: a block of known size, a cut of known depth, a predicted
  volume delta. One throwaway run fixes it for the project.
- Settle each plane's sketch-axis mapping the same way: draw an asymmetric rectangle (say
  10 × 30 mm), extrude 5 mm, read the body's box. Which world axis spans 30 mm, and its sign,
  is the mapping.
- Write the mappings down as named constants next to the helpers that use them.

## Choosing the construction

- A constant section along a planar path is an extrusion: offset the centreline both ways,
  close the ends, extrude. No 3D sketch, no profile plane, an exact expected volume. Measure
  planarity first (fit a plane), do not judge it by eye.
- A pocket part way up a wall starts at an offset from an existing plane; it needs no new one.
- An aperture in an enclosure wall can be a notch at the split line, closed by the lid: no
  plane normal to the wall.
- A feature that needs a plane through its own axis (radial hole, slit, revolve): when the axis
  points nowhere useful, rotate the geometry so the axis is a world axis. A plane normal to a 3D
  curve can be unreachable; after two or three silent failures, change method.
- Verify a rotation numerically: send a known length along the axis through it and check it
  comes back as that length along the target axis.
- After two failures of the same construction, change the construction, not the parameters.

## Revolves

- Sketch on the plane that contains the axis, which is usually not the plane the rest of the
  part uses.
- Write the profile in radius and height; convert to sketch coordinates at drawing time with
  the measured mapping.
- A profile bounded by overlapping curves (a sphere opening into a cone) is one closed profile
  revolved once; two separate cuts leave the second one's volume unpredictable.

## Merging

- A feature meant to join existing material starts inside it by a small overlap, never on a
  coincident face; count the overlap in the expected volume.

## Splines from recorded points

- A spline through points is not the polyline: a chord-based volume needs a two-sided
  tolerance. Sparse control points made a sweep run over; dense samples made it run under.
- Know whether the points are control points (exact author intent, straight ends stay
  straight) or samples (local tangent, ends a little off axis).
- A spline arrives at each point already bending towards the next: two end points do not make
  a straight run. For a straight run, state collinear points a couple of millimetres apart, or
  build the straight part as its own solid merged into the sweep.
- Measure the property you rely on over the region you rely on it (straightness over the
  sliding length, not end to end), and name the reference (best-fit plane or axis plane).
- A feature crossing a run is a straightness test: a slot along a wandering axis removes more
  than predicted.

## Measuring a feature's effect

```python
def volume(model):
    mp = model.Extension.CreateMassProperty()   # CreateMassProperty2 from 2020
    return mp.Volume                      # m^3
```

- `CreateMassProperty2` (2020 and later) returns `IMassProperty2` and honours the bodies or
  components preselected; keep one of the two in the whole project.

- State the expected delta before the feature, measure after, compare with a stated
  tolerance. A pocket that should remove a few mm³ and removes hundreds cut through a wall.
- Suppressed versus active gives the delta of one feature in an existing part.
- No closed form: compute the bounds the geometry allows (at most the whole new feature, at
  least the feature minus the largest slice the existing solid could take). A misplaced or
  unmerged feature falls outside.
- Volume is blind to position (a pocket at the wrong end of a symmetric part) and to splits
  (a feature landing clear adds exactly the right volume as a second body). Also check a box
  or a face position, and count bodies:

```python
part = sw.IPartDoc(model._oleobj_)        # GetBodies2 belongs to PartDoc, not ModelDoc2
bodies = part.GetBodies2(swc.constants.swSolidBody, True)   # True: visible bodies only
if len(bodies or ()) != 1:
    raise RuntimeError(f"expected one solid body, got {len(bodies or ())}")
```

- `GetBodies2` may return bodies in a different order each call: identify a body by its
  geometry, never by its index.

- Rebuild (`ForceRebuild3`) and read each feature's `GetErrorCode2` (`swFeatureError_e`, plus
  a warning flag); a feature in error still shows in the tree, and the rebuild call's `True`
  does not prove a clean tree.

## Proving the part is editable

- In the script: set a meaningful dimension (`Parameter("D1@<sketch>")`, then
  `SetSystemValue3(value_m, swSetValue_InThisConfiguration, None)`; `SystemValue` is
  obsolete), `EditRebuild3`, check the geometry followed (box or volume), restore, rebuild,
  then save.
- Pick the dimension that separates two real variants, so the test is also a demonstration.
- Address dimensions through names read back from the tree, not hard-coded `Sketch1`.

Sources: help.solidworks.com SOLIDWORKS API Help (IPartDoc GetBodies2; IModelDocExtension
CreateMassProperty, CreateMassProperty2; IModelDoc2 ForceRebuild3; IFeature GetErrorCode2;
IDimension SetSystemValue3; IFeatureManager FeatureExtrusion3, FeatureCut4, FeatureRevolve2).
