# Host storage: SQLite, writers, schema, caches

## Journal mode and durability

- WAL lets readers run while one writer commits; `PRAGMA journal_mode=WAL` persists in the
  file, set it once at creation.
- In WAL, `synchronous=NORMAL` does not sync on commit: the last transactions may roll back
  after a power cut, the database stays consistent. `FULL` syncs the WAL on every commit.
- WAL needs all processes on one host (shared memory index): never on a network drive.
- Checkpoints run automatically when the WAL reaches 1000 pages (about 4 MB). A reader that
  is always open starves them and the WAL grows without bound: leave reader gaps, or run
  `wal_checkpoint(RESTART)` or `(TRUNCATE)` from the writer at quiet moments.
- The `-wal` file holds committed data: never delete it, never copy the main file without it.
  Copy a live database with the backup API (`sqlite3.Connection.backup` in Python) or
  `VACUUM INTO`.
- A non-WAL (rollback journal) database is one self-contained file between transactions:
  a valid choice when users copy or mail the file. Never delete a leftover `-journal`: it is
  the rollback of an interrupted transaction.
- Set a busy timeout (`PRAGMA busy_timeout`) on every connection.
- SQLite trusts `fsync`/`FlushFileBuffers`; a disk or OS that lies loses data whatever the
  settings.

## The writer

- One writer thread owns the write connection. Producers push into a bounded in-memory
  queue and return at once.
- Commit when the batch reaches N rows or T milliseconds, whichever comes first; one
  transaction per row hits the sync rate long before the link rate.
- A `SQLITE_BUSY` or I/O error does not end the recording: keep the batch, retry with backoff,
  report "busy since …"; a queue that reaches its bound counts what it refused.
- A unique-constraint hit on insert is "already there", not "failed": three outcomes.
- Before deleting a recording, flush the rows still pending for it.
- Disk full: stop visibly, count what was not kept; warn early from free space divided by the
  current data rate.

## Raw first, then decode

- Table of raw records: source id, sequence, device time, host receive time, insert time,
  payload bytes, decoder version. Decoded tables or views derive from it.
- Re-decoding is a command that rebuilds the derived data from the raw table.
- Per-device calibration (offset, range) is stored with the device record and applied in the
  one decoding function, never hard-coded.
- Unknown types are kept raw and counted; a `default:` branch that drops is a bug.
- Never cap a message size below what the format allows.

## Schema versioning

- `PRAGMA user_version` holds the schema version; `PRAGMA application_id` marks the file as
  yours. Refuse a foreign file and a newer version than the code knows.
- Migrate step by step (n to n+1), each step in a transaction, each tested on a copy of a
  real database of the old version. Give old rows a defined value for every new column.
- Create indexes with `IF NOT EXISTS` at every start, not only in the "new file" branch:
  existing files must get them too.
- Migrations run unconditionally on open: a migration behind a flag never runs.

## Queries on long recordings

- Index by (source, time) and read newest-first with a limit; stop early and stream. A query
  that visits every row (running totals, `COUNT(*)` on each refresh) grows with the history.
- Bound queries by default (see `measurement-analysis`).
- Readers for monitoring open the file read-only (`mode=ro` URI) or read a backup copy.

## Caches

- Bounded by bytes, not entries; evict oldest first; say what was evicted in a counter.
- Keep it on disk when it must survive a restart; a cache of raw input can rebuild a
  recording after a decoding bug.

## Sources

- https://www.sqlite.org/wal.html
- https://www.sqlite.org/atomiccommit.html
- https://www.sqlite.org/howtocorrupt.html
- https://www.sqlite.org/pragma.html (user_version, application_id, busy_timeout, synchronous)
- https://www.sqlite.org/backup.html
- https://docs.python.org/3/library/sqlite3.html
