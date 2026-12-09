# Testing a Django application with pytest

Detail behind the Tests section of `SKILL.md`.

## Setup

- `pytest-django`, `DJANGO_SETTINGS_MODULE` pointing at a test settings module (fast password
  hasher `MD5PasswordHasher`, in-memory email backend, local storage in a temporary folder).
- `--reuse-db` locally for speed; CI creates the database fresh (`--create-db`) so a missing
  migration shows.
- `pytest-xdist` (`-n auto`) gives each worker its own test database; still one pytest
  command at a time per checkout.

## Database access

- `@pytest.mark.django_db` on tests that touch the database; the rest stay fast.
- `django_db(transaction=True)` only when the code under test needs real commits
  (`on_commit` side effects with a live server, `select_for_update`, several connections).
- `on_commit` callbacks never run inside a normal test transaction: use the
  `django_capture_on_commit_callbacks(execute=True)` fixture and assert what was registered.

## Factories (factory_boy)

- One `DjangoModelFactory` per model in `tests/factories.py` (or per app), with the minimum
  valid fields; tests override only what they assert on.
- `SubFactory` for foreign keys, `factory.Sequence` for unique fields, `LazyAttribute` for
  derived ones, `Trait` for named variants ("archived", "paid").
- `build()` (no database) for logic that does not query; `create()` only when needed.
- No fixture JSON files for business data: they rot when the model changes.

## What to test per layer

- Models: constraints (an `IntegrityError` for each), `clean()`, properties.
- Services: the business rule, the rollback on failure (nothing written), the side effects
  registered with `on_commit`, the permission refusal.
- Selectors: filtering and ordering, and the number of queries
  (`django_assert_num_queries`, `django_assert_max_num_queries`).
- Forms: each validation message, with the constraint's `violation_error_code`.
- Views: status, template, permissions (anonymous, wrong user, right user), HTMX path with
  the `HX-Request` header and the full-page path without it.
- Time: freeze or pass the instant (`time-machine` or an injected clock); never a test that
  fails at midnight or across a DST change.
- Mail: the `mailoutbox` fixture.
- Settings variants: the `settings` fixture, or `override_settings`, for each configuration
  a client can switch on.

## Checks that belong in the test run

- `manage.py makemigrations --check --dry-run`.
- `manage.py check --deploy` with the production settings.
- A test that shared apps never import a client's own app (inspect imports with `ast` or a
  dependency linter).

## End-to-end

- Playwright with the `live_server` fixture (it implies a transactional database).
- Mark them (`@pytest.mark.e2e`) and say in the project how to run them; a plain `pytest`
  that skips them silently is not "tests pass" for a template change.
- Check a narrow viewport (375 px) for field screens.

## Sources

- https://pytest-django.readthedocs.io/en/latest/helpers.html
- https://pytest-django.readthedocs.io/en/latest/database.html
- https://factoryboy.readthedocs.io/en/stable/orms.html
- https://docs.djangoproject.com/en/stable/topics/testing/tools/
- https://docs.djangoproject.com/en/stable/topics/db/transactions/
- https://playwright.dev/python/docs/test-runners
