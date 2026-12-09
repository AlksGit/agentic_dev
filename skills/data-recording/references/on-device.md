# On-device logs: flash, FRAM, EEPROM

## Choosing the medium

- NOR flash: erase by sector (4 KiB typical) to all ones, program bits to zero only. Endurance
  is in the order of 10^4 to 10^5 erases per sector: check the datasheet of the part.
- FRAM: byte writes, no erase, endurance many orders above flash; small and costly per bit.
  Fits counters, state blocks and high-rate rings rewritten in place.
- EEPROM: byte or page writes with an internal erase; a page write takes milliseconds and
  wraps at the page boundary: split writes on page boundaries.
- Lifetime estimate: `cycles x sectors / erases_per_day / 365`. A ring rewriting the same
  address once a second on a 10^4-cycle flash dies in hours: count the real write rate.

## Record layout

- Header: magic (not 0x00 or 0xFF patterns), format version, length, sequence, flags; then
  payload; then CRC-32 (or CRC-16 for tiny records) over header and payload.
- Write the CRC (or a "committed" marker) last: a record cut mid-write fails its check.
- Sequence numbers are compared with wrap-safe arithmetic: `(int32_t)(b - a) > 0` means b is
  newer.
- Length 0, or a length beyond what remains, is corruption: skip or reformat in a controlled
  way and count it; never block on it and never read it into a buffer unbounded.
- Version the layout from the first release; a reader refuses a version it does not know.

## State blocks (dual copy)

- The store's state (head, tail, used bytes, record count, refused count) lives in two slots,
  each with magic, sequence and CRC. Write the older slot; on boot take the valid slot with the
  newest sequence.
- Never overwrite the newer slot until the other is written and verified.
- On mount check consistency: head and tail below capacity, used at most capacity, count
  compatible with used and the minimum record size. Inconsistent: reformat, count the event,
  report it at next contact.
- If persisting the state after a push fails, roll back the RAM copy too: data must not be
  reported stored when it would not survive a reset.
- Batch the removal of several acknowledged records into one state write: fewer writes, less
  wear, shorter windows of vulnerability.

## Settings

- Same dual-copy scheme. Skip the write when nothing persistent changed (a timestamp field
  alone is not a reason): otherwise every boot wears the sector.
- Validate on load: an impossible stored value is clamped or refused, and the outcome
  (applied, clamped, refused) is reported. A bad stored rate otherwise floods the device at
  every boot. A period of 0 means "off", never "as fast as possible".

## Flash specifics

- An erase then a program is two steps: a cut between them loses the old and the new. Never
  update in place what must survive; append and compact into a spare sector.
- Garbage collection copies live records to a fresh sector, commits the switch with a state
  write, then erases the old one; a cut at any point leaves one complete copy.
- Write whole program pages from a RAM buffer; single-byte writes multiply time and wear.
- On a file system (littlefs, FatFs) data counts as stored only after the sync or close call
  returns. littlefs is copy-on-write and keeps the last committed state across a cut; FatFs
  can lose the file being written or corrupt the FAT: keep files open for write briefly and
  call `f_sync` after each batch.
- An erase or program can take tens of milliseconds and stalls the bus: never from an
  interrupt, and size the RAM buffer to cover the worst erase time at the full data rate.

## Power-cut tests

- Host model of the memory that can stop after the n-th write (or mid-write, leaving a torn
  page), for every n in a scripted sequence; after each, mount and check: no record lost
  that was reported stored, no corrupt record accepted.
- Model blank and broken parts: all ones, all zeros, random bytes, a part that does not
  answer for the first reads after power-up.
- On the bench: the device cuts its own supply (or triggers a relay) at random points in the
  write path, hundreds of cycles, then reads back and checks every sequence number. Bench
  work follows `hardware-bench`.
- A brown-out detector set above the memory's minimum write voltage, so no write starts on a
  falling supply; check the hold-up time covers one complete write.

## Full policy

- Stop (keep the oldest, refuse new) or overwrite (keep the newest, drop the oldest): a
  decision per log, written down, and counted either way.
- A refusal is reported to the producer, which counts it by reason.

## Sources

- https://github.com/littlefs-project/littlefs/blob/master/DESIGN.md
- https://github.com/littlefs-project/littlefs/blob/master/README.md
- http://elm-chan.org/fsw/ff/doc/appnote.html (FatFs: critical sections, `f_sync`, flash wear)
- https://www.ti.com/lit/pdf/slaa502 (FRAM and flash endurance in data logging)
