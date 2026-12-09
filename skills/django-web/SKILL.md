---
name: django-web
description: Domain knowledge for Django web applications (server-rendered pages, HTMX, pytest-django, one code base for several clients). Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing Django code.
---

# Django web

Rules for a server-rendered Django application. Project facts (apps, models, hosting)
live in the host `CLAUDE.md`; this skill holds what is true for any such project.

## Structure

- Settings as a package: `settings/base.py`, `local.py`, `production.py`, chosen by an
  environment variable. Configuration and secrets come from the environment
  (`django-environ`); `.env.example` documents every variable, without values. Never a
  secret in code.
- Apps under `apps/<name>/`. Views are thin (about 15 lines): HTTP only. Business logic that
  writes goes in `services.py`, rich reads in `selectors.py`, both testable without a request.
- `tests/` is a folder per app, one file per layer (`test_models`, `test_services`,
  `test_selectors`, `test_forms`, `test_views`), with factory-boy factories. pytest-django.
- URLs always namespaced (`app_name`), referenced as `app:action`. Templates named
  `<app>/<model>_<action>.html`.

## Data

- Money and rates: `DecimalField`, never `FloatField`; compute with `Decimal`, never float.
- Foreign keys to business records: `on_delete=PROTECT` unless deleting the parent must
  delete the child.
- Migrations come from `makemigrations`, never edited by hand once applied anywhere. A data
  change ships as a data migration with a reverse, or says why it has none.
- Business values (rates, categories a client can change, the company's name and logo) live
  in the database or the configuration, never in code. Only technical constants (statuses)
  are constants.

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
2. HTMX to talk to the server without a reload: the view returns a fragment
   (`_fragment_<name>.html`, the `_` says it is not a page) when `HX-Request` is set. The CSRF
   token is sent once for all requests, from the base template.
3. Alpine.js for purely client-side state.
4. A dedicated library for a real need (drag and drop).
Never: a SPA framework, jQuery, a JSON API "in case", a build step, a CDN in production
(every library served from `static/`).

## Mobile

- Responsive classes only, no fixed pixel layouts. Every table inside `table-responsive`.
- Screens used in the field (time entry, receipts, schedules): large inputs and buttons,
  the main action reachable without scrolling, checked at 375 px wide.
- The Django admin is for a desk: not made responsive.
- Dates shown in the users' local format (`d.m.Y` for most of Europe), set once.

## Tests

- Run the tests of the app touched; the whole suite when a model, a migration or a file
  shared by several apps changes. Say which, with their counts and duration.
- End-to-end tests (Playwright) are often opt-in: a plain `pytest` skips them silently. Run
  them whenever the diff touches a template, JavaScript or a form.
- One pytest run at a time: two runs share the test database name and fail for nothing.
- Waiting for a run started in the background: loop on its exact PID, never on a log tail
  or a process name.

## Demander

- A new model, or a change to an existing one's fields: the migration plan on real data.
- Anything that handles money, salaries or access rights: the rule, with an example.
- A new dependency, or a front-end library beyond step 3.
- A behaviour that differs between clients: which step of the ladder above.

## Refus automatique

- `FloatField` or float arithmetic on money.
- A migration edited by hand after it was applied, or a model change without its migration.
- A secret, a password or a client's name or value in code, templates or tests.
- Shared code that imports a client's own folder, or branches on a client.
- A view with business logic that belongs in a service or selector.
- A table outside `table-responsive`, a fixed-width layout.
- A fix without the test that would have caught it.
