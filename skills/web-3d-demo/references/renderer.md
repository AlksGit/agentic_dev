# Renderer, colour, environment, memory and model size

Facts checked against the three.js docs and migration guide (release r18x). Re-check them
when the pinned release changes.

## Versions

- Pin one release; read every migration-guide entry between the old and new release before
  upgrading. Code copied from an older example is the usual source of breakage.
- Known renames: `outputEncoding` became `outputColorSpace`, `texture.encoding` became
  `texture.colorSpace` (r152); `mergeBufferGeometries` became `mergeGeometries` (r151);
  `physicallyCorrectLights` became `useLegacyLights`, now off by default and deprecated
  (r155).
- Addons come from `three/addons/...` (ES modules only since r148); esbuild bundles them into
  the IIFE. Esbuild's default format when bundling is already `iife`; say it explicitly.
- `WebGLRenderer` stays the default for a sandboxed demo. `WebGPURenderer` (from
  `three/webgpu`) falls back to WebGL 2 by itself, but its API still moves between releases;
  adopt it only for a feature that needs it.
- A browser may refuse a WebGL context (no GPU, policy): catch the failure and show a plain
  message instead of an endless loading screen.

## Colour management

- `ColorManagement` is on by default; the working space is Linear-sRGB and
  `renderer.outputColorSpace` defaults to `SRGBColorSpace`. Leave both.
- Hex and CSS colours given to `Color` are converted from sRGB automatically.
- PNG or JPEG colour maps (`map`, `emissiveMap`) need `texture.colorSpace = SRGBColorSpace`;
  `GLTFLoader` sets it for glTF materials, hand-loaded textures need it set by you.
- Data maps (normal, roughness, metalness, AO) keep the default `NoColorSpace`.
- Symptoms: one misconfigured texture looks too dark or too light; a wrong output space makes
  the whole scene too dark or washed out. More or less light never fixes either.
- With post-processing, end the chain with `OutputPass`, or the sRGB conversion and tone
  mapping are skipped or applied twice.
- Tone mapping is off by default (`NoToneMapping`); pick one (`AgXToneMapping`,
  `NeutralToneMapping`, `ACESFilmicToneMapping`) and keep it across builds, since it changes
  every material's look.

## Lights and environment

- Lights are physically based by default: intensities copied from old examples are wrong,
  and point and spot lights decay with distance (decay 2). Model at real scale in metres.
- Environment: `pmrem.fromScene(new RoomEnvironment(), sigma)`; assign the `.texture` to
  `scene.environment`. `sigma` blurs the room before filtering; 0 by default.
- The generator's `dispose()` does not free the environment it returned; dispose that render
  target yourself, and `dispose()` the `RoomEnvironment` once baked.
- Bake the environment once at load, never on a state change.

## Geometry builders

- `RoundedBoxGeometry(width, height, depth, segments, radius)` from
  `three/addons/geometries/RoundedBoxGeometry.js`; defaults `segments = 2`, `radius = 0.1`.
  Raise the segments on a large radius or the rounding shows facets.
- `TubeGeometry(path, tubularSegments, radius, radialSegments, closed)` has one constant
  radius. For a varying section, scale each ring about `path.getPointAt(i / tubularSegments)`
  after building (rings of `radialSegments + 1` vertices), or build the sweep yourself.
- Tube frames come from Frenet frames: on a straight or inflecting stretch they can twist.
  Check `path.computeFrenetFrames(n, closed)` for flips, or pass your own frames.
- `BufferGeometryUtils.mergeVertices(geometry, tolerance = 1e-4)` welds vertices whose
  attributes all match; strip `normal` and `uv` first when you want welding by position, then
  recompute normals. `toCreasedNormals(geometry, angle)` keeps hard edges above a crease.

## Raycasting with three-mesh-bvh

- Patch once: `BufferGeometry.prototype.computeBoundsTree`, `disposeBoundsTree`, and
  `Mesh.prototype.raycast = acceleratedRaycast`; then `geometry.computeBoundsTree()`.
- `raycaster.firstHitOnly = true` is faster but returns only the nearest hit: never on the
  outermost-crossing helper, which needs all hits.
- The tree is static: after editing positions call `refit`, after other changes rebuild it.
  It does not follow morph targets or skinning.
- A non-indexed geometry gets an index added as a side effect; build the tree after welding.
- Call `disposeBoundsTree()` with the geometry's own `dispose()`.

## Memory

- Geometries, materials, textures and render targets hold GPU resources until `dispose()`;
  removing an object from the scene frees nothing.
- Disposing a material does not dispose its textures: shared textures are disposed once, by
  their owner.
- Disposing then reusing an object is legal but recompiles: a stutter, not an error.
- Watch `renderer.info.memory` (geometries, textures) across a hundred variant switches: it
  must stay flat. A few internal textures from the environment remain; they do not leak.

## Pixel ratio and capture

- `renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))`; for a high-resolution
  screenshot raise it temporarily, render, capture, restore.
- `antialias` is off by default; turn it on at creation, it cannot be changed later.
- `preserveDrawingBuffer` defaults to `false`; capture in the same tick as the render instead
  of turning it on.

## Model size

- Inspect first (`gltf-transform inspect`): it says whether geometry or textures dominate.
- Geometry: `weld`, `simplify` (changes the shape: show the result), then meshopt
  compression. `MeshoptDecoder` ships as one JS file with its WebAssembly inlined; wait for
  `MeshoptDecoder.ready` and pass it to `GLTFLoader.setMeshoptDecoder`.
- Draco (`setDRACOLoader`) and KTX2 (`setKTX2Loader`) fetch decoder or transcoder files
  (`.js` + `.wasm`) at runtime and decode in workers: they break a no-fetch sandbox unless
  you inline those files yourself.
- Textures: resize to what the screen shows, then WebP or JPEG. KTX2 mainly saves GPU
  memory (ETC1S is small on disk, UASTC is not) and needs its transcoder.
- Parse the inlined model with `GLTFLoader.parseAsync(arrayBuffer, '')` from the decoded
  base64, never through a `data:` URL fetch the sandbox may block.

## Sources

- https://github.com/mrdoob/three.js/wiki/Migration-Guide
- https://threejs.org/manual/#en/color-management
- https://threejs.org/manual/#en/how-to-dispose-of-objects
- https://threejs.org/manual/#en/responsive
- https://threejs.org/docs/pages/WebGLRenderer.html
- https://threejs.org/docs/pages/WebGPURenderer.html
- https://threejs.org/docs/pages/PMREMGenerator.html
- https://threejs.org/docs/pages/RoomEnvironment.html
- https://threejs.org/docs/pages/RoundedBoxGeometry.html
- https://threejs.org/docs/pages/TubeGeometry.html
- https://threejs.org/docs/pages/module-BufferGeometryUtils.html
- https://threejs.org/docs/pages/GLTFLoader.html
- https://github.com/gkjohnson/three-mesh-bvh
- https://github.com/zeux/meshoptimizer/blob/master/js/README.md
- https://gltf-transform.dev/cli
- https://esbuild.github.io/api/#format
