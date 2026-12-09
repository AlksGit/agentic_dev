# Placing parts on an organic mesh

Example used throughout: a sensor pod with a cable and a strap, fitted to a curved,
scanned surface.

## Two raycast helpers

- **Outermost crossing**: the outer skin. Use it for anything that sits on the surface.
- **First crossing**: the structure beneath a protruding feature.
- Cast from inside the model outward along the normal. The first hit of a ray from outside
  lands on the wrong surface as soon as the geometry overhangs, and the part sinks in.
- Name both helpers clearly and know which one each call uses. Mixing them on neighbouring
  points of one run makes the run jump sideways between skin and structure: an ugly elbow.
- With a BVH on the mesh, hundreds of casts cost under a millisecond; without it, variant
  switching stalls visibly.

## Rigid part with a footprint

A single centre ray makes a flat part sink into a curved surface.

1. Cast at the four corners of the footprint, average the normals, re-orient the part.
2. Cast the corners again in the corrected frame; keep the maximum standoff along the normal.
3. Place at `centre + normal * (thickness / 2 + standoff + clearance)`, clearance a fraction
   of a millimetre at real scale.

The part rests on the highest point of its footprint instead of cutting into the surface.
All orientation goes through one `orient(object, point, normal)` helper; every hand-rolled
frame is a future bug.

## Parts joined to each other

- Build cables, arms, straps and brackets from the local frame of the housing they leave,
  never from world coordinates. A cable computed in world space floats beside a tilted pod.
- Make the housing's builder return its named attachment points (`exit`, `anchor`, `inside`)
  with its local matrix, so the next part added cannot skip them.

## Mirroring

- A left and a right version share one assembly mirrored through one sign; never duplicate
  the code.
- Then check the labels: swapped left/right in the UI with correct geometry is easy to ship.

## Curves and continuity

This is the most rejected aspect of the work; expect iterations.

- One master curve per part. No elbow, S-bend or kink, and no bend that does no work.
- Build a route as a continuous sampled path: interpolate between the endpoints, project
  every sample onto the surface. Never a polyline of hand-placed points.
- Where a run leaves the surface, drift it off over several samples, never in one step.
- Vary the section smoothly along one sweep; never join two constant-section tubes.
- To hug an organic feature, use measured reference numbers; eyeballing does not converge.
- After two rejections for the same reason, stop tuning parameters and change the
  construction method.

## Clearance

- Check every combination of controls, not the default one: crossings appear at the
  extremes of a selector, where the reviewer looks first.
- A part through the model reads as unprofessional whatever else is good.
- Fix by moving along the surface normal or shortening the run. Never cut the geometry to
  hide a crossing: a visibly severed cable is worse. If a small crossing is unavoidable, say
  so and let the user decide.

## Shells moulded onto the surface

For a pad, cradle or shield that takes the shape of the model:

1. Lay a parametric grid, clamp it to the wanted outline (a superellipse gives a clean
   rounded shape), raycast every node onto the model, offset by a clearance: the front face.
   The back face is that field offset by the thickness, a little fuller at the rim.
2. Past the model's silhouette no ray lands. A constant fill gives a flat slab; per-row
   extrapolation alone gives steps between rows. Extrapolate each row at its own slope, then
   relax the free area (Laplacian smoothing with measured nodes pinned) into one surface.
3. Cap the wrap with a soft floor on the depth (softplus). Hugging to the rim curls the shell
   around the model like a helmet; a soft saturation hugs the centre and flares the edges.
4. Auto-correct the winding: compare a centre vertex's normal with the reference normal and
   flip the index buffer if needed, or the shell renders black or inside out.
5. Take any decoration on the shell (seam, groove, engraved mark) from the built geometry,
   never from its own raycast: a separate cast falls back where it misses and the feature
   floats off the part.
6. `mergeVertices` before `computeVertexNormals` on any hand-assembled geometry, or the
   shading breaks into facets. It welds only vertices whose every attribute matches: delete
   a stale `normal` (and `uv` if unused) first.
