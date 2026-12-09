---
name: embedded-zephyr
description: Domain knowledge for Zephyr RTOS firmware, including Nordic nRF chips with the nRF Connect SDK (west, sysbuild, devicetree overlays, Kconfig, MCUboot, Bluetooth LE). Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing Zephyr or nRF code.
---

# Zephyr and nRF Connect SDK

Project facts (the board, the overlays, the services it exposes) live in the repository and
the host `CLAUDE.md`; this skill holds what is true for any Zephyr project.

## Build and check

Read `references/build-and-boot.md` when touching the build, sysbuild, partitions, MCUboot or
image signing.
- `west build -b <board> <app> [-- -DEXTRA_CONF_FILE=…]`, `west flash`, `west debug`. Never
  call CMake or Ninja directly. The board target and the west workspace come from the project.
- Sysbuild is on by default in the nRF Connect SDK (`--no-sysbuild` turns it off); upstream
  Zephyr needs `--sysbuild` or `west config build.sysbuild True`. Multi-image settings
  (`SB_CONFIG_*`) go in `sysbuild.conf`, never in `prj.conf`.
- The check command is a pristine build of each target board (`west build -p always …`) and
  the Twister suites (ztest) on `native_sim` or `qemu_*`: logic is tested off target.
  `native_posix` is gone: use `native_sim`.
- Pin every Kconfig value that matters in `prj.conf`: a changed default silently changes the
  image. Check the merged result in `build/<app>/zephyr/.config`.
- SDK patches live in the repository; the build fails, printing the command to apply them,
  when they are missing.
- On Windows, build into a short out-of-tree folder and run `west` from the SDK workspace.
- A build adds no new warning. Flashing and anything on the board, a phone or a radio is a
  `humain` criterion: say the command and what to observe (logs over RTT or UART, the app).

## Configuration

- Hardware is described in devicetree: board specifics go in `boards/<board>.overlay`, never
  in generated files, never as addresses in code. Code reaches hardware through
  `DEVICE_DT_GET(DT_NODELABEL(x))` or `DT_ALIAS`, `GPIO_DT_SPEC_GET` for pins, and checks
  `device_is_ready` (or `gpio_is_ready_dt`) before first use.
- Features are Kconfig options in `prj.conf` or a board's `.conf`; a new application option
  is declared in the app's `Kconfig` with a type, a default and help.
- `CMakeLists.txt` structure, partitions and the bootloader (MCUboot) are design decisions.

## nRF specifics

- nRF5340: the network core runs the radio image (`ipc_radio`), added by sysbuild in
  `sysbuild.conf`; data length and buffer sizes are set on both cores.
- Partitions: the Partition Manager (`pm_static.yml`) is deprecated in favour of devicetree
  partitions; follow the SDK version's migration guide, never mix the two.
- EasyDMA length registers may be 8 bits wide: a 256-byte buffer is written as 0. Check the
  width.
- From about 1 Mbaud on UARTE: hardware byte counting on a free timer, the HF crystal held on;
  restart reception from a thread, never from the RX-disabled callback.
- Disable an idle SPIS or UART receiver: each draws hundreds of µA. A TX-only console has
  `disable-rx`. Release clocks you requested.
- A retained boot counter lets a peer detect restarts.

## Code

- Logging through `LOG_MODULE_REGISTER(name, level)` and `LOG_INF/WRN/ERR`, never `printf`;
  the level is a per-module Kconfig.
- Kernel calls: `k_sleep(K_MSEC(x))`, never POSIX sleeps; check the return of every call that
  can fail (`k_sem_take`, `k_mutex_lock`, device and Bluetooth APIs).
- Threads made with `K_THREAD_DEFINE` when static; stack sizes and priorities are Kconfig or
  named constants.
- Interrupts and callbacks are short: hand the work to a `k_work` item or a thread.
- System work queue handlers never sleep or wait: it is shared by the kernel, drivers and the
  Bluetooth host, and every item behind a blocked one waits. Try locks with `K_NO_WAIT` and
  reschedule a `k_work_delayable`; a long job gets its own work queue (a decision).
- `k_work_schedule` keeps an earlier deadline, `k_work_reschedule` replaces it; cancel a
  delayable item with `k_work_cancel_delayable_sync` before freeing what it uses.
- Fixed-width types for anything that touches hardware or a protocol.

## Robustness and debug

Read `references/robustness.md` when enabling asserts, stack protection, the thread analyzer,
core dumps, a fatal error handler or power management.
- `CONFIG_ASSERT=y` in every build that is tested; a release without asserts is a decision
  with its flash cost measured.
- Stack overflow detection on: `CONFIG_HW_STACK_PROTECTION` where the MPU supports it,
  otherwise `CONFIG_STACK_SENTINEL`.
- Size stacks from the thread analyzer (`CONFIG_THREAD_ANALYZER`) under worst load, never by
  guess.
- Override `k_sys_fatal_error_handler` to record the fault and reboot in the field; the
  default halts.
- Devices that idle use device runtime PM (`pm_device_runtime_get/put`) rather than ad hoc
  enable flags.

## Bluetooth LE (nRF)

Read `references/bluetooth.md` when changing MTU, data length, PHY, connection parameters,
or notification throughput.
- `bt_enable(cb)` with a callback is asynchronous: start advertising or scanning from it.
  Load settings (`settings_load`) after `bt_enable` and before advertising when bonding.
- UUIDs through `BT_UUID_DECLARE_128(BT_UUID_128_ENCODE(…))` and `BT_UUID_DECLARE_16`,
  defined once as constants; never raw byte arrays scattered in code.
- Handle connection, disconnection and security-change callbacks explicitly. Keep a
  connection pointer only with `bt_conn_ref`; release it with `bt_conn_unref` on disconnect.
- No key, bond or secret in source; settings storage for bonds.
- A subscription belongs to a connection: clear it on disconnect. Check `bt_gatt_is_subscribed`
  before notifying: a notify with no subscriber sends nothing.
- A notification longer than `bt_gatt_get_mtu(conn) - 3` fails: check the size first, then
  read `-ENOMEM` as out of buffers and `-ENOTCONN` as gone.
- From the system work queue `bt_gatt_notify` does not wait for buffers and returns an error;
  from another thread it can block until the host frees them. Never block a thread the work
  queue depends on; retry from a delayable work item.
- Host-side completion does not prove the peer received the data: no-loss delivery needs an
  application-level acknowledgement.
- Streaming: ATT MTU 247, data length 251, 2M PHY, one message per notification (MTU − 3).
  Request an interval range, not one value; a long peripheral latency can starve a stream.
  Measure the power cost of the chosen parameters.
- Each device advertises a unique name (from the end of its address).

## Demander

- A new board, overlay, Kconfig option, partition, bootloader or signing-key change.
- Thread priorities, stack sizes, a dedicated work queue for long jobs.
- Advertising parameters (interval, payload, connectable), pairing and security level, a new
  GATT service and its permissions.
- Disabling asserts or stack protection in a shipped build; the fatal-error policy.
- Cellular (nRF91): power budget, data plan, SIM.

## Refus automatique

- Hardware addresses or board specifics in application code, or a generated devicetree file
  edited instead of an overlay; a device used without its ready check.
- `printf` instead of the logging module.
- A blocking call in an interrupt or a callback, or a sleeping or long job on the system work
  queue.
- An unchecked kernel, device or Bluetooth return value.
- A Bluetooth call before `bt_enable` is ready; a raw UUID; a key or secret in source.
- A signed image built with the default MCUboot key for anything leaving the bench.
- A modified SDK without its build guard; a Kconfig value that matters left to its default.
- A subscription kept across connections; a notify that blocks a thread fed by the work queue.
