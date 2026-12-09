# Shapes, materials, lighting and panel

## Shapes

A sharp-edged `BoxGeometry` reads as a placeholder however good the light: nothing
manufactured has a zero-radius edge. Keep a small library of builders at the top of the
scene file and use it for everything:

- rounded boxes, generous radius, for every housing;
- tubes swept along a `CatmullRomCurve3` with a radius that varies along the curve: what
  separates a designed arm from a length of pipe;
- flat bands swept with a controlled orientation, for straps, ribbons and blades;
- extrusions with a bevel for plates, shields and pads;
- soft blobs (deformed sphere, lofted profile) for organic grips.

## Materials

- A material is an argument about function: soft-touch elastomer says it holds, polished or
  brushed metal says rigid, matte polymer says light and cheap to mould.
- Define the set once (soft polymer, brushed metal, dark metal, elastomer, fabric, glass) and
  reuse it. Roughness and metalness sell "real object" more than colour.
- Check each choice against the product's physical constraints before showing it.

## Learning from a reference part

Study the one property a reference does well (how it wraps a feature, how its section
evolves) and rebuild that into your own shape. Transplanting the whole part brings along
features that served its own product and look useless on yours.

## Lighting and post

- Environment lighting (`RoomEnvironment` through PMREM) before anything else.
- No bloom: it reads as a game effect and costs engineering credibility.
- Outline pass for hover or inspect only, never permanently on.
- A dark part in shadow against a dark background disappears; check it.
- A soft contact shadow grounds the object and sells the placement.

## The panel

The panel is half the impression: product UI, not debug controls.

- Segmented controls with a sliding indicator. Measure the indicator after
  `document.fonts.ready` and again from a `ResizeObserver`, or it is zero-width on first
  paint. Inside an `isolation: isolate` context an indicator at `z-index: -1` never paints:
  put it at `0` and give the labels `position: relative; z-index: 1`.
- CSS custom properties do not resolve in SVG presentation attributes (`fill="var(--x)"`
  renders nothing): put SVG paint in CSS classes.
- Variant thumbnails: render each variant once after load into a `WebGLRenderTarget`, read
  the pixels, blit to a canvas, `toDataURL`; never disturb the live camera.
- Click to inspect: tag each group with a part id and metadata at build time, raycast on
  click, open a card with real dimensions and materials. Change the cursor on hover and hint
  at it in the status bar, or nobody finds it.
- A selector shaped like the domain (a clickable diagram of the thing configured) beats two
  abstract dropdowns.
- A scale bar in a corner, in real units: cheap, and it makes the page trustworthy.
- A presentation mode: panel hidden, slow auto-rotation, full bleed, for projection.
- View presets, including the viewpoint of the person who will use the product.
- Toolbar buttons the same size, aligned, never over an overlay's close control.
- If work and audience languages differ, build the language switch from the start: `t(x)`
  returning `x[lang]`, persisted. Retrofitting it is painful.
- A visible version chip in the header so anyone can tell which build they see.
