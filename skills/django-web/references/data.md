# Models, migrations, queries, transactions

Detail behind the Data and Migrations sections of `SKILL.md`.

## Model fields (Django 5.0+)

- `db_default=` for a default the database applies (`Now()`, a literal): rows inserted outside
  the ORM and columns added by a migration get it too. When `default` is also set, the Python
  value wins for ORM inserts.
- `GeneratedField(expression=..., output_field=..., db_persist=...)` for a value always
  computed from other columns of the same row (a total, a normalised search key). It cannot
  reference another generated field, and cannot have a `db_default`.
- Primary keys default to `BigAutoField` since Django 6.0 (`DEFAULT_AUTO_FIELD`); set it
  explicitly in settings so an upgrade does not create migrations for every model.
- Choices: `models.TextChoices` / `IntegerChoices`, stored as the value, never the label.
- A `CompositePrimaryKey` exists since 5.2; use it only for tables that really have one.

## Constraints and validation

- `Meta.constraints` with named `UniqueConstraint` and `CheckConstraint(condition=Q(...))`.
  Prefer them to `unique_together`: fewer options, and the docs say it may be deprecated.
- A conditional `UniqueConstraint(condition=Q(...))` gives "one active row per owner".
- `Model.full_clean()` and `ModelForm` validate constraints by a query before saving; a
  constraint whose fields are excluded from the form is skipped. Set
  `violation_error_code` / `violation_error_message` for a message users understand.
- Validation is a pre-check: two requests can both pass it. The database constraint decides;
  catch `IntegrityError` in the service when a race is expected.
- `nulls_distinct=False` (PostgreSQL only) when NULL must count as a duplicate.

## Services and selectors

- A service is a function with keyword-only arguments (`def invoice_create(*, customer,
  lines)`), named `<entity>_<action>`; it validates (`full_clean()`), writes inside
  `atomic()`, and returns the object.
- A selector returns a queryset or plain data, already `select_related` / annotated; views and
  templates never build complex queries themselves.
- Models keep fields, constraints, `clean()` and simple properties; no cross-model business
  flow in `save()` or in signals (hard to follow, skipped by `bulk_create` / `update`).

## Transactions

- `transaction.atomic()` around each service that writes more than one row. Nested blocks
  become savepoints.
- `durable=True` on the outermost business transaction: nesting it by mistake raises.
- Never catch a `DatabaseError` inside an `atomic` block and continue: the transaction is
  broken. Wrap the risky part in its own inner `atomic` and catch outside it.
- Model instances keep their in-memory values after a rollback; reload or discard them.
- `transaction.on_commit(func)` for side effects (mail, task enqueue, cache purge). It runs
  immediately outside a transaction, never after a rollback. Use `robust=True` when one
  failing callback must not stop the next ones.
- `select_for_update()` only inside `atomic()`; lock rows in a stable order to avoid
  deadlocks.
- Prefer explicit `atomic` in services over `ATOMIC_REQUESTS = True`: the latter wraps every
  view, costs on every request, and does not cover streaming responses.
- Background work: Django 6.0 has a tasks API (`django.tasks`, `@task`, `.enqueue()`) but no
  worker; a production backend is still a separate component. Enqueue from `on_commit`.

## Queries

- N+1: a loop that touches `obj.fk.field` or `obj.children.all()` per row. Fix with
  `select_related("fk")` (join) or `prefetch_related("children")` (one extra query), or a
  `Prefetch(queryset=...)` to filter or order the related rows.
- Pin the number of queries of each list view in a test (`django_assert_num_queries`, or
  `assertNumQueries`): the test fails the day someone adds a per-row access.
- Django 6.1: `QuerySet.fetch_mode(models.FETCH_PEERS)` loads a missing field for all
  instances of the queryset at once; `FETCH_RAISE` turns any lazy load into an error, useful
  in tests. `select_related()` with no arguments is deprecated: name the fields.
- `only()` / `defer()` / `values()` for wide tables in lists; `exists()` rather than
  `count()` to test presence; `iterator()` for large exports.
- Aggregate in SQL: `annotate`, `aggregate`, `Subquery`, `F()` expressions. `F()` also
  makes increments race-free (`update(stock=F("stock") - 1)`).
- Index what lists filter and sort on (`Meta.indexes`); check with `QuerySet.explain()`.

## Migrations

- One migration per logical change; review the generated file, run `sqlmigrate` on anything
  touching a large table.
- CI: `makemigrations --check --dry-run` fails when models and migrations differ;
  `migrate --plan` shows what a deployment will run.
- Data migrations: `RunPython(forward, reverse)`; `RunPython.noop` as reverse when undoing
  needs nothing. Load models with `apps.get_model("app", "Model")`: historical models have no
  custom methods or `save()`, so do not rely on them.
- A data migration that needs another app's models depends on that app's latest migration.
- PostgreSQL and SQLite run each migration in one transaction; MySQL and Oracle do not, so a
  failed migration there may need manual repair. Split schema and data changes.
- Adding a non-null column to a big table: add it nullable or with `db_default`, backfill,
  then tighten, in separate migrations and releases.
- Removing a field in use: stop using it in code first, deploy, then drop it.
- Squash with `squashmigrations app 00NN`: ship the squashed file next to the old ones, wait
  until every instance has migrated, then delete the old files and the `replaces` attribute.
  Mark `RunPython` / `RunSQL` that squashing may drop as `elidable=True`.

## Time

- `USE_TZ = True`, `TIME_ZONE` set to the users' zone; the database stores UTC.
- `timezone.now()` for the current instant; `timezone.localtime(value)` or the template
  layer for display; `timezone.make_aware()` for parsed naive input.
- A `DateField` is a calendar date, not an instant: "today" is
  `timezone.localdate()`, not `date.today()` on a UTC server.

## Sources

- https://docs.djangoproject.com/en/stable/releases/6.0/
- https://docs.djangoproject.com/en/stable/releases/6.1/
- https://docs.djangoproject.com/en/stable/releases/5.0/
- https://docs.djangoproject.com/en/stable/ref/models/constraints/
- https://docs.djangoproject.com/en/stable/topics/db/transactions/
- https://docs.djangoproject.com/en/stable/topics/migrations/
- https://docs.djangoproject.com/en/stable/topics/db/optimization/
- https://docs.djangoproject.com/en/stable/topics/i18n/timezones/
- https://github.com/HackSoftware/Django-Styleguide
