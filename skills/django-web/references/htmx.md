# HTMX and Alpine.js with Django

Detail behind step 2 and 3 of the front-end ladder in `SKILL.md`.

## Versions

- htmx 2.x is the stable line. htmx 4.0 was released in August 2026 but stays on the npm
  `next` tag for now; 2.x stays supported. Upgrade deliberately, never through an unpinned
  URL.
- htmx 4 changes defaults: requests use `fetch()`, and 4xx/5xx responses are swapped into the
  target (2.x does not swap them). Read the htmx 4 "what's new" page before upgrading and
  test every error path.
- Serve the file from `static/` with its version in the name (`htmx-2.0.x.min.js`).

## Requests and responses

- htmx sends `HX-Request: true` on its requests, plus `HX-Target`, `HX-Trigger`,
  `HX-Boosted`, `HX-History-Restore-Request` when relevant.
- One view serves both: the full page normally, the fragment when `HX-Request` is set.
  Django 6.0 template partials help: define the fragment with `{% partialdef name %}` in the
  page template and render `"app/page.html#name"` for HTMX requests; no second file to keep
  in sync.
- A view that answers differently on `HX-Request` sends `Vary: HX-Request`
  (`patch_vary_headers`), or a cache serves a fragment as a full page.
- After a POST that changes data, either return the updated fragment or send `HX-Redirect` /
  `HX-Location`; never a plain 302 the client swaps into a small target.
- `HX-Trigger` response header to tell other parts of the page to refresh (an event name),
  instead of returning several unrelated fragments.
- Out-of-band swaps (`hx-swap-oob`) for small extra updates (a counter, a message area).
- Validation error on a form: return the form fragment with status 200 in htmx 2.x (4xx is
  not swapped by default), or configure `responseHandling` explicitly; say which in the
  project.
- `django-htmx` (optional) adds `request.htmx` and response helpers; not required.

## CSRF

- Put the token once on `<body>`:
  `hx-headers='{"X-CSRFToken": "{{ csrf_token }}"}'`. Django reads `X-CSRFToken` by default
  (`CSRF_HEADER_NAME`).
- With `hx-boost`, the `<body>` attributes are not replaced; if the token can rotate (login),
  keep it on an element that is swapped, or keep `{% csrf_token %}` inside each form.
- Never `csrf_exempt` a view to make HTMX work.

## Security and CSP

- htmx `allowEval` (default true) powers `hx-on:` attributes, event filters and `js:` values;
  set `htmx.config.allowEval = false` under a strict CSP and move that logic to a static
  script.
- `htmx.config.allowScriptTags = false` when fragments never need to run scripts.
- `htmx.config.inlineScriptNonce` / `inlineStyleNonce` take the request's CSP nonce when
  inline content is unavoidable; `includeIndicatorStyles = false` avoids htmx's inline style.
- Fragments are templates: autoescaping applies; never `|safe` on user content.
- Every HTMX endpoint has the same permission checks as the page that calls it.

## Alpine.js

- Only for state that never needs the server: open/closed, a tab, a local counter.
- Standard Alpine evaluates expressions with `Function` and needs `'unsafe-eval'` in the CSP.
  Under a strict CSP use the CSP build (`@alpinejs/csp`): no arrow functions, template
  literals, spread or globals in attributes; move logic into `Alpine.data()` components.
- Load order: Alpine with `defer`; after an htmx swap Alpine initialises new nodes itself
  (it observes the DOM); do not re-init by hand.

## Testing

- View tests send the header: `client.get(url, headers={"HX-Request": "true"})` and assert
  the fragment (no `<html>`) and the `Vary` header.
- Test the full-page path too: the same URL opened directly must render a page.
- End-to-end tests (Playwright) for anything that depends on a swap, a trigger or Alpine.

## Sources

- https://htmx.org/docs/
- https://htmx.org/reference/
- https://four.htmx.org/docs/whats-new-in-htmx-4
- https://four.htmx.org/announcements/2026-08-28-htmx-4.0.0-is-released
- https://docs.djangoproject.com/en/stable/ref/templates/builtins/
- https://docs.djangoproject.com/en/stable/howto/csrf/
- https://alpinejs.dev/advanced/csp
- https://django-htmx.readthedocs.io/
