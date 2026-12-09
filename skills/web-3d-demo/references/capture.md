# Capture, publishing and delivery

## State in the URL

- Give the page a query parameter for every piece of state: variant, view, language, camera
  position, camera target, and a flag that stops auto-rotation.
- Screenshots become deterministic and the user can link to an exact configuration.

## Headless screenshots

```
chrome --headless --hide-scrollbars --window-size=W,H \
  --use-gl=angle --use-angle=swiftshader-webgl --enable-unsafe-swiftshader \
  --virtual-time-budget=14000 --screenshot=out.png "file:///<abs path>/dist/<page>.html?<params>"
```

- `--headless` is the new headless mode since Chrome 132 (`--headless=new` still works); the
  old mode is a separate `chrome-headless-shell` binary. Use one and say which.
- WebGL runs under SwiftShader. Chrome no longer falls back to it silently: without
  `--enable-unsafe-swiftshader`, context creation fails on a machine with no usable GPU and
  the shot shows the loading message. The flag lowers security: local captures of your own
  page only.
- On Windows, `--use-angle=d3d11-warp` is a CPU alternative if SwiftShader misbehaves.
- The virtual time budget fast-forwards timers; it must cover model load and camera settle.
  Raise it if the shot is empty or half loaded. `--timeout=<ms>` caps the wait.
- `--screenshot` captures even if the page is still loading: an image is no proof that load
  finished. Have the page show a "ready" marker and check it in the shot or the DOM.
- Pass an explicit camera and target, not a named preset: an animated preset is captured
  mid-flight and you debug a camera that was never wrong.
- Shoot several angles and the extremes of every control; look at every image before
  reporting. Compare against the previous build's shots when the task changes geometry.
- Capture the browser console too (e.g. `--enable-logging=stderr --v=0`, or a short
  headless script) and report any error.

## In-page capture

- `canvas.toDataURL()` runs in the same tick as the render, or the drawing buffer is already
  cleared and the image is blank (or set `preserveDrawingBuffer`, off by default, at a cost).
- For a larger image, raise the pixel ratio for one frame, render, capture, restore it.
- If the host blocks downloads (`<a download>` included), a "save image" button cannot save:
  show the capture full size in an overlay for right-click, and try the clipboard as a bonus.

## Publishing

- Republish to the same artifact URL for the life of the concept, passing it explicitly: the
  user forwards that link, and a new URL each iteration breaks it.
- A short version label on each publish; title, description and icon set once, at the first.
- Bump the in-page version chip in the same change, so any screenshot names its build.
- A failed build never reaches the published page: the live page stays the last good one.

## Delivery as a file

- The deliverable is the single HTML file. Prove it opens from a copy outside the project,
  offline.
- Zip it for e-mail: many mail gateways strip `.html` attachments. Tell the recipient to
  extract it and open it in a browser, not in the mail preview.
- State the requirements: a recent browser with WebGL and hardware acceleration on, works
  offline.
- The link is the fast path, the file the safe one: someone presenting in a meeting room
  gets the file.

## Sources

- https://developer.chrome.com/docs/chromium/headless
- https://developer.chrome.com/docs/automation-and-testing/headless-cli
- https://chromium.googlesource.com/chromium/src/+/main/docs/gpu/swiftshader.md
- https://threejs.org/docs/pages/WebGLRenderer.html
