---
name: web-3d-demo
description: Domain knowledge for single-file three.js demo pages that present a product concept in 3D (a published sandboxed artifact or a zipped HTML file), with parts placed on an imported organic mesh, product-grade materials and lighting, and a polished control panel. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when building, framing or reviewing such a page.
---

# Three.js demo pages

Project facts (the model to show, the variants, the hosting target and its limits, the
audience's language) live in the host `CLAUDE.md`; this skill holds what is true for any
single-file 3D concept page.

## The page is a sandbox

- Check the host's limits before writing code (e.g. size cap, no import maps, no ES-module
  CDN loads, allowlisted script hosts only, no `fetch`, no downloads); build for them from
  line one. A page that breaks a sandbox rule often hangs on its loading message, no error.
- Bundle the scene and its libraries into one IIFE (esbuild); pin exact library versions.
- Inline every asset (model, texture, font) as a base64 data URI at build time.
- Budget size: base64 adds a third. A model that blows the budget is refused; ask for a
  decimated one rather than shipping it.
- Shrink a model with meshopt (its decoder inlines its own WebAssembly); Draco and KTX2 load
  decoder files and workers at runtime, which a sandbox usually blocks.
- The deliverable is one self-contained HTML file: no server, no asset folder, no network.

## Source and build

- Three sources and one build step: the scene script, the panel markup with all its CSS, a
  build script that bundles, inlines and writes `dist/<page>.html`.
- Give the build a local serve mode; rebuild after every edit, since a preview server
  happily serves a stale bundle.
- Run the build after every patch and read its output: one unescaped quote in a UI string
  breaks the bundle.
- Put a BVH bounds tree (`three-mesh-bvh`) on every dense mesh you raycast, built once at
  load: placement casts hundreds of rays per variant.
- On a state change rebuild only the parts group; keep model, lights and environment.
- Dispose the geometries, materials and textures of the group you replace: removing a mesh
  from the scene frees no GPU memory. Watch `renderer.info.memory` across switches.
- Pin one three.js release and read the migration guide before changing it: renames and
  lighting changes break code copied from older examples.
- Read `references/editing.md` when patching a long generated scene file or a Windows shell
  is involved.

## Placing parts on the model

- Never hardcode a position on an imported mesh: raycast, from inside outward along the
  normal.
- One `orient(object, point, normal)` helper for every placement; one rule (outer skin or
  structure below) per continuous run.
- Rigid parts sit on a footprint-averaged normal at the maximum standoff of their corners.
- Build attached parts (cables, arms, straps) in the local frame of the housing they leave,
  from named attachment points the housing returns.
- Left and right variants mirror one assembly through one sign; then check the UI labels.
- Read `references/organic-placement.md` when placing, routing or moulding anything on the
  mesh, or when a curve or a crossing gets rejected.

## Look

- Environment lighting first (`RoomEnvironment` + PMREM): the biggest step from toy to render.
- Colour textures are tagged `SRGBColorSpace`; normal, roughness and other data maps are not.
  A wrong tag looks like a lighting problem and no light setting fixes it.
- Cap the pixel ratio (`Math.min(devicePixelRatio, 2)`): a 3x screen renders nine times the
  pixels for no visible gain.
- Model at real scale, in metres: lights decay physically, so scale changes the lighting.
- No raw primitive: rounded boxes, swept tubes of varying radius, bevelled extrusions.
- Materials state function (elastomer grips, metal is rigid, matte polymer is light); define
  the set once and reuse it.
- No bloom; outline only on hover or inspect; a soft contact shadow under the object.
- The panel is product UI, not debug controls.
- Read `references/look.md` when building shapes, materials, lighting or the panel.
- Read `references/renderer.md` when setting up the renderer, colour, environment, disposal,
  model compression or a three.js upgrade.

## Verify it yourself

- The build passes and `dist/<page>.html` opens standalone from a copy outside the project.
- File size under the host's budget; state the figure.
- No console error on load or on any control.
- Every variant and control combination rendered headless from fixed cameras and looked at:
  no interpenetration, no kink, no floating part. Interpenetration hides at the extremes of
  the selectors.
- Variant switching is instant.
- Read `references/capture.md` when taking screenshots, adding state parameters, publishing
  or delivering.

## Judged by the user (`humain`)

- Look and feel: proportions, curve quality, material choice, overall credibility. The user
  judges from the published page or the screenshots; say which build (version chip) to look at.
- Behaviour on the presenter's machine or projector.

## Demander

- A model over the size budget, or one without a clear scale and orientation.
- A dimension that must hug an organic feature: ask for a measured reference, never eyeball it.
- A small crossing that cannot be removed without a cut: show it, let the user decide.
- A reference part to imitate: which property of it to take.
- The audience's language(s), the variants and the views the page must offer.
- A new artifact URL, title or description once the page has been published.

## Refus automatique

- An import map, an ES-module CDN load, or any asset loaded at runtime instead of inlined.
- A colour texture without `SRGBColorSpace`, or a data map with it.
- A position hardcoded on an imported mesh, or a part placed by a single centre ray.
- An attached part computed in world space instead of its housing's frame.
- A visible interpenetration in any control combination, or a cut hiding one.
- A kink, elbow or step on a run or a shell.
- A raw sharp-edged primitive left in the scene; bloom.
- A "save" button that relies on a download inside a sandbox that blocks them.
- A publish to a new URL for an existing page, or without bumping the version chip.
- A patch script that does not assert it found the text it replaces.
