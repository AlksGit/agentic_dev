# Production settings, static files, security headers

Detail behind the Production section of `SKILL.md`.

## Checks

- `python manage.py check --deploy --settings=<production settings>` in CI, with the
  production environment variables set to dummy values. Every warning is fixed or silenced in
  `SILENCED_SYSTEM_CHECKS` with a comment saying why.
- Never `runserver` in production: a WSGI server (gunicorn, waitress on Windows) or an ASGI
  server (uvicorn, daphne) when async views or websockets are used.

## Settings that must differ in production

- `DEBUG = False`, read from the environment with a safe default (`False`).
- `SECRET_KEY` from the environment, required (no default). Rotate with
  `SECRET_KEY_FALLBACKS`, and remove old keys from it soon after.
- `ALLOWED_HOSTS` explicit; the front server also rejects unknown hosts.
- `CSRF_TRUSTED_ORIGINS` with the scheme (`https://…`) when served behind another origin.
- HTTPS: `SECURE_SSL_REDIRECT = True` (or the front server redirects),
  `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`,
  `SECURE_PROXY_SSL_HEADER` only when the proxy always sets that header.
- HSTS: `SECURE_HSTS_SECONDS` small at first, raised once HTTPS is proven everywhere;
  `SECURE_HSTS_INCLUDE_SUBDOMAINS` / `PRELOAD` only on purpose (hard to undo).
- `CONN_MAX_AGE` > 0 with `CONN_HEALTH_CHECKS = True` for persistent database connections.
- `LOGGING` sends errors somewhere someone reads (mail to `ADMINS`, or an error tracker).
  Django 6.1 introduces `MAILERS`; the old `EMAIL_*` settings are deprecated.
- `DEFAULT_FROM_EMAIL` and `SERVER_EMAIL` set (defaults are localhost addresses).
- Custom `404.html`, `500.html`, `403.html`, `400.html` in the root templates. `500.html`
  gets no context: keep it static.
- Uploaded files (`MEDIA_ROOT`) are untrusted: never served with execution rights, never from
  the static directory; validate type and size.
- The cached template loader is automatic when `DEBUG = False`.

## Static files

- `STATIC_ROOT` set; `collectstatic --noinput` runs at deploy, never commits its output.
- Storage through the `STORAGES` setting (`"staticfiles"` key):
  `ManifestStaticFilesStorage`, or WhiteNoise's `CompressedManifestStaticFilesStorage`.
  Files get a content hash in the name and can be cached forever.
- Manifest storage raises on a reference to a file missing from the manifest: run
  `collectstatic` in CI so a typo fails the build. `findstatic --verbosity 2 <path>` shows
  where Django looks.
- Always `{% static %}` in templates, never a hard-coded `/static/` path: the hashed name
  only comes from the tag.
- WhiteNoise: middleware right after `SecurityMiddleware`; `whitenoise.runserver_nostatic`
  first in `INSTALLED_APPS` so development serves files the same way.
- No CDN, no build step: vendor libraries live in `static/vendor/` with their version in the
  file name and their licence file next to them.

## Content Security Policy (Django 6.0+)

- `django.middleware.csp.ContentSecurityPolicyMiddleware`; policy in `SECURE_CSP`, or
  `SECURE_CSP_REPORT_ONLY` to observe first. Build it with `django.utils.csp.CSP`
  (`CSP.SELF`, `CSP.NONCE`).
- Start report-only, read the reports, then enforce. A typical server-rendered policy:
  `default-src 'self'`, `script-src 'self'` plus a nonce, `img-src 'self' data:`,
  `object-src 'none'`, `frame-ancestors 'none'`, `base-uri 'self'`.
- Inline scripts carry the nonce (`django.template.context_processors.csp`; the
  `csp_nonce_attr` tag in 6.1). Better: no inline scripts at all.
- htmx and Alpine under CSP: see `references/htmx.md` (`allowEval`, Alpine CSP build).
- Before 6.0, the third-party `django-csp` package fills the same role.

## Other headers and hardening

- `SECURE_CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS = "DENY"`, `SECURE_REFERRER_POLICY` and
  `SECURE_CROSS_ORIGIN_OPENER_POLICY` keep their safe defaults; do not loosen without reason.
- The admin under a non-obvious URL is not security; keep it behind authentication, staff
  flags and, if possible, the network.
- Password hashers: keep Django's defaults (PBKDF2 iterations rise each release; old hashes
  upgrade on login).
- Dependencies: pin them, update monthly, read security releases (Django announces them in
  advance on its blog and mailing list).

## Sources

- https://docs.djangoproject.com/en/stable/howto/deployment/checklist/
- https://docs.djangoproject.com/en/stable/ref/settings/#secure-csp
- https://docs.djangoproject.com/en/stable/ref/csp/
- https://docs.djangoproject.com/en/stable/ref/contrib/staticfiles/
- https://docs.djangoproject.com/en/stable/topics/security/
- https://whitenoise.readthedocs.io/en/stable/django.html
- https://docs.djangoproject.com/en/stable/releases/6.1/
