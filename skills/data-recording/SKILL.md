---
name: data-recording
description: Domain knowledge for recording measurement data end to end, on a device and on a host - on-device logs in flash or FRAM, power-cut safety, host databases (SQLite), export and import formats (CSV, binary, HDF5, Parquet), timestamps and clocks, golden reference files. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing code that stores, exports or imports recorded data.
---

# Recording measurement data

Project facts (the memory parts, the record layout, the database schema, the export columns)
live in the repository and the host `CLAUDE.md`; this skill holds what is true for any
recording chain. Analysing the data is `measurement-analysis`; platform specifics stay in
`embedded-stm32`, `embedded-zephyr` and `android-kotlin`.

## The chain

- Write down the chain once: sensor, device buffer, device storage, link, host database,
  export. Each hop has a capacity, a full policy and a counter of what it refused.
- Lost equals counted: every hop counts records taken, handed on and refused, and the counts
  travel with the data. A recording whose counts do not add up is flagged, not silently used.
- Keep raw values as produced (counts, payload bytes) and the version of the code that made
  them; decode into units later. A wrong scale factor is then fixed by re-decoding, not lost.
- Give every record a sequence number from its source: it reveals gaps, duplicates and
  reordering that no timestamp shows.
- Remove a record from a store only after the next hop confirms it kept it; an acknowledgement
  says "kept", not "link alive". Peek, send, then remove in one batched state write.
- Decide "is there room" once and derive both the answer and the queueing from it: answering
  "full" and queueing anyway makes duplicates.

## On the device

Read `references/on-device.md` when designing a log in flash, FRAM or EEPROM, a settings
store, or the power-cut tests.
- A record is written whole or not at all: header with length, sequence and version, payload,
  CRC over all of it, written last. On boot, scan and stop at the first record whose CRC fails.
- A value that must survive (settings, counters, the write pointer) lives in two copies, each
  with sequence and CRC; write the older copy, read the newest valid one.
- Never update in place on flash: a page is erased before rewrite, and a cut between erase and
  write loses both. Append and garbage-collect, or use a power-safe file system (littlefs).
- Budget wear: erase cycles per sector times sectors, over erases per day, as years in the
  design. Write whole pages from a RAM buffer; FRAM when the budget is short.
- Check the state on mount (head and used within capacity, count consistent with used); if
  not, reformat and count a corruption event. A part silent just after power-on is retried,
  never taken as empty. Lengths read back are bounded (see `embedded-stm32`).
- The full-buffer policy (stop, or overwrite the oldest) is stated per log and counted; a ring
  that wraps reports how much it overwrote.
- Test power cuts: in a host model that stops after every write of a sequence, and on the
  bench with a cut timed by the device itself, hundreds of times, checking every record.

## On the host

Read `references/host-storage.md` when choosing SQLite settings, a writer design, a schema
migration or a cache.
- SQLite in WAL mode for a writer with concurrent readers; one writer thread owns the
  connection, producers hand it records through a queue and never wait for the disk.
- Batch inserts in transactions bounded by count and age (a few hundred rows or a second):
  one transaction per row is a disk sync per row.
- `synchronous=NORMAL` in WAL can lose the last commits on a power cut, never corrupt; `FULL`
  for data that cannot be re-fetched from the device. Say which, as a decision.
- Store raw first (received bytes, receive time, source, sequence), decode in a second step
  that can be re-run; unknown record types are kept and counted, never dropped.
- A busy or failed write is retried with incoming data held, and shown ("busy since …"); a
  full disk stops the recording visibly, warned ahead from free space and data rate.
- The schema has a version (`PRAGMA user_version`), migrations are scripts tested on a copy
  of a real old database, and a migration never deletes recorded data.
- The `-wal` file is part of the database: copy or archive with the backup API or after a
  checkpoint, never by copying the main file alone. No WAL on a network drive.
- Caches and temporary stores are bounded by size and say what they evict.

## Files

Read `references/file-formats.md` when designing an export or import format, or choosing
between CSV, a binary format, HDF5 and Parquet.
- Every exported file says what it holds without the program that wrote it: format version,
  units, sample rate, start time with its time zone, source identity, software version.
- CSV: one header block of metadata, then one header row with units (`accel_x_g`), a dot as
  decimal separator, UTF-8, ISO 8601 times. Never localised: a comma decimal breaks readers.
- A binary format starts with a magic, a format version and the header length, so a reader
  skips fields it does not know and refuses a version it cannot read.
- Past what a spreadsheet opens (about a million rows), use HDF5 (arrays, chunked and
  compressed) or Parquet (tables, by column); never invent a container.
- Write to a temporary file in the same folder, flush, then rename over the target: a reader
  never sees half a file.
- Import is idempotent: importing the same file twice adds nothing. Key records by source and
  sequence, not by insertion order.
- Round trip is tested: export, import, compare every value and every metadata field.
- An export reports per source: written, nothing in range, or failed. Every stored record
  type has an export path, tested.

## Time

Read `references/timestamps.md` when timestamping samples, aligning sources or converting
time zones.
- Intervals and ordering come from a monotonic clock; wall-clock time is a label, captured
  with its source and synchronisation state. A wall clock jumps when it is set.
- Store UTC (or a monotonic count with a UTC anchor); convert to local time only for display.
- A device clock drifts: record its tick count and the host receive time together, so drift
  can be measured and corrected later (see `measurement-analysis`).
- A device that lost its time (no battery, fresh boot) says so in the record; it never
  stamps a default date as if true.
- Timestamp a block of samples once, with its first sample index; per-sample times come from
  index and measured rate.

## Tests and golden files

- Keep golden files: small real recordings and their expected output, committed with a note
  of their origin, regenerated only by an explicit command. Changing them is a decision.
- Parsers are tested against truncated, corrupt and wrong-version input: they refuse with a
  reason, never crash or guess.
- A long recording test checks counts end to end: produced on the device equals stored on the
  host, or the difference is explained by a counter.

## Demander

- A record layout, an export format or a schema change: anything a reader already depends on.
- The full-buffer policy of each log, and the durability level (`synchronous`) of the host.
- The storage part and its expected lifetime; a file system or a custom log.
- Deleting or rewriting recorded data, including in a migration.
- The time reference and how devices are synchronised.

## Refus automatique

- A record without CRC or sequence; an in-place flash update of data that must survive.
- A storage path that drops data without counting it.
- Decoded values stored without the raw ones when the decoding can change.
- One transaction per row on a stream; a producer that blocks on the disk.
- A migration that deletes data or has no test; a schema without version.
- An export without units, version or time zone; a localised number format in a data file.
- A file written in place where a reader can see it half done.
- An import that duplicates on a second run; a format change without a round-trip test.
- Wall-clock time used for intervals; local time stored; a default date stamped as real.
- A golden file regenerated by the test that checks it.
