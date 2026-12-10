---
name: hardware-bench
description: Domain knowledge for work on a hardware bench - flashing and configuring real boards, probes and serial adapters, bring-up of a silent target, reading counters on target, long unattended (soak) runs and their watchers. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing tools that touch real hardware, or framing, doing or reviewing work on a bench.
---

# Hardware bench

What is wired to what lives in the project's bench inventory (see below); this skill holds
what is true on any bench. Every rule here comes from a write that went wrong or a day lost.

## Inventory

- The project keeps one bench file: each probe, board, adapter and supply with its full serial
  number, what it is wired to, the command that re-reads that fact, and the date last checked.
- A fact older than the last rewiring is unverified: re-read it before relying on it.

## Identify before touching

- Address probes, boards and serial adapters by their full USB serial number, never by COM
  port, device path or friendly name: ports move, identical boards share a name.
- Compare serial numbers in full, never by their tail: two can differ by one character.
- Confirm which target is selected by reading an identity register, never by an LED or a
  switch label. An identity shared by two boards proves nothing: read a distinguishing value.
- Ask the device what it supports (a `HELP` or version command) instead of assuming: its
  firmware changes on its own schedule.
- A port held by another program refuses to open: find who holds it, never force it.
- Pass the serial to the tool's own selector, and check the tool echoes the probe it opened:
  some modes (shared, index) ignore or override it.
- Some probes reset their USB serial after a firmware update or on old firmware: re-read the
  inventory after any probe update.
- Read `references/probes.md` when scripting a probe or serial adapter: selectors, batch
  mode, exit codes, reading without halting, RTT.

## Prove the link, then write

- Before any write: read the identity several times and a bulk block twice; all identical, or
  stop. A bad ground flips bits and gives nearly right values.
- After any rewiring, check the ground first. Wire the target's supply to the probe's
  reference input.
- Several USB-powered pieces on one target make ground loops: power the target from one
  place, and break a noisy loop with a USB isolator rather than by lifting a ground.
- Power boards from a self-powered hub or a bench supply: a bus-powered hub gives each port
  100 mA, and a brown-out looks like a firmware bug.
- Handle boards grounded (wrist strap through its 1 MOhm resistor, grounded mat, one common
  point); an ESD hit can leave a part half-working for weeks.
- Back up before writing: read twice, both identical, a timestamped file never overwritten,
  with a note of what and where it came from.
- Read back every write and compare byte for byte; without it a failed write passes.
- Write only images that are traced (a catalogue with SHA-256 and source commit). An untraced
  image needs a stated reason and warns on every use.
- A destructive choice has no default: the operator states it.
- A vendor tool that offers to "unsecure", erase or mass-erase fails the operation; run vendor
  tools without their GUI so such a dialog cannot be clicked through.
- Battery-powered boards: charger connected before flashing.
- Tools that write offer `--dry-run` listing every step, and distinct exit codes for
  "untouched", "stopped before writing" and "failed after writing started", plus the command
  that restores the backup.

## Reading a running target

- Before reading memory by symbol, check that the target runs the image you built: symbols
  move on every rebuild.
- Never halt a core that holds a radio link or a real-time loop to read it: read without
  halting, or not at all.
- A default connect often resets and halts the target. Use the tool's non-intrusive mode
  (attach without reset, background memory access) and prove it: a counter keeps counting
  across the read.
- Prefer RTT or a log channel to repeated memory polling for live values; one host reader
  per RTT channel.
- Read counters before a disturbance and well after it, never just after: a reset reads zero
  and looks like success.
- Put counters on both sides of every hop (taken, handed over, refused): they say which hop
  loses data. Do not remove them once the bug is found.
- Prefer evidence that does not touch the device (logs, host traces) to evidence that does.

## A silent target

Before any theory: cut its power, watch it disappear, restore it, watch it come back. Then the
ground, then the supply voltage, then the probe. A board with no supply looks locked.

## Long runs

- A watcher observes and never repairs. A restart destroys the evidence: run the read-only
  check first.
- A watchdog that restarts something is capped and logs every restart; the count is a result.
  "Recovered" is not "stayed up".
- Append each sample as it is taken, so an interrupted run keeps its data.
- Read a copy of a live database, never the file being written.
- Tell quiet from dead with a second channel (a heartbeat).
- Order records by arrival, not by device timestamps: device clocks drift.

## Tests and tasks

- Tests never touch the bench unless asked: hardware targets are named as such and are not
  part of the check command. A fake bench built from recorded real output covers the logic,
  and powers a `--demo` mode.
- Recorded output is kept byte for byte: its folder is `-text` in `.gitattributes`
  (`tests/recorded/** -text`), or git rewrites its line endings and a test that passes on one
  machine fails after a checkout or a merge on another.
- A task that uses the bench ends with a criterion "bench left as found" (wiring, power,
  images, switches).
- Everything observed on real hardware is a `humain` or `mesure` criterion, with the command
  and what to look at.
- A measurement is not taken by the same hands as the fix it judges.
- Hardware to buy is a task, or it is never ordered.

## Demander

- Any write, erase, flash or configuration change on a real board, and which board.
- Power-cycling a target, pressing a selection switch, unplugging an adapter.
- Restarting or killing a running acquisition or soak run.
- Using an untraced image; accepting any erase or unsecure prompt.
- Rewiring the bench.

## Refus automatique

- A device addressed by port, path or name, or a serial number compared partially.
- A write without a verified backup or without read-back.
- A default value for a destructive choice.
- A watcher that repairs, or a watchdog that restarts without a cap and a log.
- A test in the check command that touches real hardware.
- Reading by symbol without checking the running image.
- A read on a live target with a tool mode that resets or halts it.
- A "recover" or "unsecure" step run without a backup: it erases the whole flash.
