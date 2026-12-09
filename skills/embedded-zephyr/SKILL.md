---
name: embedded-zephyr
description: Domain knowledge for Zephyr RTOS firmware, including Nordic nRF chips with the nRF Connect SDK (west, devicetree overlays, Kconfig, Bluetooth LE). Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing Zephyr or nRF code.
---

# Zephyr and nRF Connect SDK

Project facts (the board, the overlays, the services it exposes) live in the repository and
the host `CLAUDE.md`; this skill holds what is true for any Zephyr project.

## Build and check

- `west build -b <board> <app> [-- -DEXTRA_CONF_FILE=…]`, `west flash`, `west debug`. Never
  call CMake or Ninja directly. The board name and the west workspace come from the project.
- The check command is a pristine build of each target board (`west build -p always …`) and
  the Twister or ztest suites that run on `native_sim` or `qemu_*`: logic is tested off target.
- A build adds no new warning. Flashing and anything on the board, a phone or a radio is a
  `humain` criterion: say the command and what to observe (logs over RTT or UART, the app).

## Configuration

- Hardware is described in devicetree: board specifics go in `boards/<board>.overlay`, never
  in generated files, never as addresses in code. Code reaches hardware through
  `DT_NODELABEL` / `DEVICE_DT_GET` and checks `device_is_ready`.
- Features are Kconfig options in `prj.conf` or a board's `.conf`; a new application option
  is declared in the app's `Kconfig` with a type, a default and help.
- `CMakeLists.txt` structure, partitions (`pm_static.yml`) and the bootloader (MCUboot) are
  design decisions.

## Code

- Logging through `LOG_MODULE_REGISTER` and `LOG_INF/WRN/ERR`, never `printf`.
- Kernel calls: `k_sleep(K_MSEC(x))`, never POSIX sleeps; check the return of every call that
  can fail (`k_sem_take`, `k_mutex_lock`, device and Bluetooth APIs).
- Threads made with `K_THREAD_DEFINE` when static; stack sizes and priorities are Kconfig or
  named constants.
- Interrupts and callbacks are short: hand the work to a `k_work` item or a thread. Never
  block the system work queue with a long operation.
- Fixed-width types for anything that touches hardware or a protocol.

## Bluetooth LE (nRF)

- `bt_enable` is asynchronous: start advertising or scanning from its ready callback.
- UUIDs through `BT_UUID_DECLARE_128(BT_UUID_128_ENCODE(…))` and `BT_UUID_16`, defined once as
  constants; never raw byte arrays scattered in code.
- Handle connection, disconnection and security-change callbacks explicitly; release
  connection references (`bt_conn_unref`).
- No key, bond or secret in source; settings storage for bonds.

## Demander

- A new board, overlay, Kconfig option, partition or bootloader change.
- Thread priorities, stack sizes, work queue use for long jobs.
- Advertising parameters (interval, payload, connectable), pairing and security level, a new
  GATT service and its permissions.
- Cellular (nRF91): power budget, data plan, SIM.

## Refus automatique

- Hardware addresses or board specifics in application code, or a generated devicetree file
  edited instead of an overlay.
- `printf` instead of the logging module.
- A blocking call in an interrupt or a callback, or a long job on the system work queue.
- An unchecked kernel, device or Bluetooth return value.
- A Bluetooth call before `bt_enable` is ready; a raw UUID; a key or secret in source.
