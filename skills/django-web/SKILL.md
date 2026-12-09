---
name: django-web
description: Domain knowledge for Django web applications (server-rendered pages, HTMX, pytest-django, one code base for several clients). Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing Django code.
---

# Django web

Rules for a server-rendered Django application. Project facts (apps, models, hosting)
live in the host `CLAUDE.md`; this skill holds what is true for any such project.

## Versions

- A supported release only: the current 6.x or the LTS (5.2 to April 2028, then 6.2);
  6.x needs Python 3.12+. Upgrade with the release notes read and deprecations as errors once.
- The framework before a package: CSP and template partials (6.0), `db_default`,
  `GeneratedField` (5.0), `{% querystring %}` (5.1). Detail in `references/data.md`.

## Structure

- Settings as a package: `settings/base.py`, `local.py`, `production.py`, chosen by an
  environment variable. Configuration and secrets come from the environment
  (`django-environ`); `.env.example` documents every variable, without values. Never a
  secret in code.
- Apps under `apps/<name>/`. Views are thin (about 15 lines): HTTP only. Business logic that
  writes goes in `services.py`, rich reads in `selectors.py`, both testable without a request.
- A service takes keyword arguments, calls `full_clean()` before saving, and wraps its writes
  in `transaction.atomic()`: a half-done business action is worse than none.
- Side effects of a write (mail, task) go through `transaction.on_commit()`: never a mail
  about a rolled-back record.
- `tests/` is a folder per app, one file per layer (`test_models`, `test_services`,
  `test_selectors`, `test_forms`, `test_views`), with factory-boy factories. pytest-django.
- URLs always namespaced (`app_name`), referenced as `app:action`. Templates named
  `<app>/<model>_<action>.html`.

## Data

- Money and rates: `DecimalField`, never `FloatField`; compute with `Decimal`, never float.
- Foreign keys to business records: `on_delete=PROTECT` unless deleting the parent must
  delete the child.
- Invariants live in the database: `UniqueConstraint` / `CheckConstraint` in
  `Meta.constraints` (not `unique_together`). Form validation gives the friendly message; only
  the constraint holds under two concurrent requests.
- `USE_TZ = True`; store UTC, get the time from `django.utils.timezone.now()`, never a naive
  `datetime.now()`. Convert to local time only for display.
- Business values (rates, categories a client can change, the company's name and logo) live
  in the database or the configuration, never in code. Only technical constants (statuses)
  are constants.
- Read `references/data.md` when writing models, migrations, queries or transactions.

## Migrations and queries

- Migrations come from `makemigrations`, never edited by hand once applied anywhere. A data
  change ships as a data migration with a reverse (`RunPython.noop` when nothing to undo), or
  says why it has none.
- A data migration uses `apps.get_model()`, never an import of the model: the import breaks
  the day the model changes.
- CI runs `makemigrations --check --dry-run`: a model change without its migration fails.
- A list never queries per row: `select_related` for foreign keys, `prefetch_related` for
  reverse and many-to-many. A view test pins the count with `django_assert_num_queries`.

## One code base, several clients

- No `if client == …`, no client name in shared code, templates, help or tests.
- What belongs to one client lives in its own folder (an instance app installed only for
  it); shared apps never import it, and a test checks that.
- A client wants something different: take the first step that suffices, in this order —
  a setting in the database, a module switched on or off, a behaviour option in the
  configuration (both variants in the code), a presentation file of its own (a PDF template).
  Every variant is tested in all its configurations, not only the default.
- One repository: no fork and no branch per client.

## Front end

In this order, stop at the first that suffices:
1. Bootstrap / the UI kit's own components (modals, tabs, dropdowns, validation).
2. HTMX to talk to the server without a reload: the view returns a fragment (a template
   partial, or `_fragment_<name>.html`; the `_` says it is not a page) when `HX-Request` is
   set, and sends `Vary: HX-Request`. The CSRF token is sent once for all requests, from the
   base template.
3. Alpine.js for purely client-side state.
4. A dedicated library for a real need (drag and drop).
Never: a SPA framework, jQuery, a JSON API "in case", a build step, a CDN in production
(every library served from `static/`, its version pinned in the file name).
Read `references/htmx.md` when writing HTMX views or templates, or upgrading htmx.

## Production

- CI runs `manage.py check --deploy` with the production settings; it passes.
- Static files: manifest storage (hashed names, cached forever) served by WhiteNoise or the
  front server. A Content Security Policy is set, first in report-only mode.
- Read `references/deployment.md` when touching settings, static files, headers or hosting.

## Mobile

- Responsive classes only, no fixed pixel layouts. Every table inside `table-responsive`.
- Screens used in the field (time entry, receipts, schedules): large inputs and buttons,
  the main action reachable without scrolling, checked at 375 px wide.
- The Django admin is for a desk: not made responsive.
- Dates shown in the users' local format (`d.m.Y` for most of Europe), set once through
  `LANGUAGE_CODE` or a format module; never formatted by hand in each template.

## Tests

- Run the tests of the app touched; the whole suite when a model, a migration or a file
  shared by several apps changes. Say which, with their counts and duration.
- End-to-end tests (Playwright) are often opt-in: a plain `pytest` skips them silently. Run
  them whenever the diff touches a template, JavaScript or a form.
- One pytest run at a time: two runs share the test database name and fail for nothing.
- Waiting for a run started in the background: loop on its exact PID, never on a log tail
  or a process name.
- Read `references/testing.md` when writing tests (fixtures, factories, on_commit, HTMX).

## Demander

- A new model, or a change to an existing one's fields: the migration plan on real data.
- Anything that handles money, salaries or access rights: the rule, with an example.
- A new dependency, or a front-end library beyond step 3.
- A behaviour that differs between clients: which step of the ladder above.
- A Django or htmx major upgrade: the release notes read, the breaking changes listed.

## Refus automatique

- `FloatField` or float arithmetic on money; a naive datetime stored; a uniqueness rule
  enforced only in a form or a view.
- A migration edited by hand after it was applied, or a model change without its migration.
- A secret, a password or a client's name or value in code, templates or tests.
- Shared code that imports a client's own folder, or branches on a client.
- A view with business logic that belongs in a service or selector; a list that queries per row.
- A table outside `table-responsive`, a fixed-width layout.
- A fix without the test that would have caught it.
