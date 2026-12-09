# Zephyr robustness: asserts, faults, stacks, core dumps, power

## Asserts

- `CONFIG_ASSERT=y` turns on `__ASSERT()` and `__ASSERT_NO_MSG()`; off, they compile to
  nothing, so no side effects inside them.
- A failed assert calls `assert_post_action()`, which by default raises a fatal error
  (`k_panic`, or `k_oops` in user mode); override it only to record more context.
- `CONFIG_ASSERT_NO_FILE_INFO` and `CONFIG_ASSERT_NO_COND_INFO` cut the flash cost of asserts
  in a release build while keeping them active. Recent Zephyr adds per-module levels and
  deprecates some older assert symbols: check the version in use.
- `BUILD_ASSERT()` for anything checkable at compile time (sizes, alignments, Kconfig ranges).

## Fatal errors

- The default `k_sys_fatal_error_handler()` flushes the log (`LOG_PANIC`) and halts: right on
  the bench, wrong in the field.
- In the field, override it: record the reason and the faulting thread in retained RAM or
  flash, then `sys_reboot(SYS_REBOOT_COLD)`. If it returns instead, only the faulting thread
  is aborted and the system goes on in an unknown state: never return on `K_ERR_KERNEL_PANIC`.
- Read the reset cause at boot (`hwinfo_get_reset_cause`, then `hwinfo_clear_reset_cause`)
  and report it with the last fault record and the build version.
- `k_oops()` for an unrecoverable state in application logic; `k_panic()` only when the whole
  system is unrecoverable.

## Stacks

- `CONFIG_HW_STACK_PROTECTION`: an MPU guard below each stack catches overflow in supervisor
  mode on arches that support it; data next to the stack may already be corrupt, so treat it
  as fatal.
- `CONFIG_STACK_SENTINEL`: software check of a pattern at the stack end, mostly at interrupt
  exit; works everywhere, detects late, protects nothing.
- `CONFIG_STACK_CANARIES`: compiler canaries per function frame; costs flash and cycles.
- `CONFIG_THREAD_ANALYZER` (with `CONFIG_THREAD_ANALYZER_USE_LOG` or `_USE_PRINTK`,
  `CONFIG_THREAD_ANALYZER_AUTO`, `CONFIG_THREAD_ANALYZER_AUTO_INTERVAL`, `CONFIG_THREAD_NAME`)
  prints per-thread stack use and CPU share. Run it under worst load, keep a margin
  (20-30 %), and turn it off in release.
- The system work queue, the logging thread and the Bluetooth threads have their own stack
  Kconfigs (`CONFIG_SYSTEM_WORKQUEUE_STACK_SIZE`, …): measure them too.

## Core dumps

- `CONFIG_DEBUG_COREDUMP=y` dumps registers and memory on a fatal error. Backends:
  `CONFIG_DEBUG_COREDUMP_BACKEND_LOGGING` (over the log) or
  `CONFIG_DEBUG_COREDUMP_BACKEND_FLASH_PARTITION` (needs a partition labelled
  `coredump-partition`).
- Scope: `CONFIG_DEBUG_COREDUMP_MEMORY_DUMP_MIN` (faulting thread only) fits small flash;
  `_THREADS` or `_LINKER_RAM` dump more.
- Decode on the host: `scripts/coredump/coredump_serial_log_parser.py` (log backend), then
  `scripts/coredump/coredump_gdbserver.py <zephyr.elf> <dump.bin>` and GDB `target remote
  :1234`, against the exact ELF that ran: keep every released ELF.
- Uploading dumps from the field (a Memfault-style service, or the product's own uplink) is a
  design decision: storage, privacy, bandwidth.

## Power management

- Device runtime PM (`CONFIG_PM_DEVICE`, `CONFIG_PM_DEVICE_RUNTIME`): a driver calls
  `pm_device_runtime_get()` before using the device and `pm_device_runtime_put()` or
  `pm_device_runtime_put_async()` after; the device suspends when its count drops to zero.
- Enable it per device with the devicetree property `zephyr,pm-device-runtime-auto`, or
  `pm_device_runtime_enable()` at init; applications do not suspend devices by hand once it
  is on.
- Suspend actions must not block on the system work queue; slow ones use the async put.
- Dependencies other than power domains are not managed: a driver gets and puts them itself.
- System PM (`CONFIG_PM`) picks CPU low-power states from the idle time; on nRF it is handled
  by the SoC layer. Measure the current on the board with the final configuration: logging
  over UART, a debugger or a `CONFIG_SERIAL` console can dominate it.

## Sources

- https://docs.zephyrproject.org/latest/kernel/services/other/fatal.html
- https://docs.zephyrproject.org/latest/kernel/services/other/assert.html
- https://docs.zephyrproject.org/latest/services/debugging/thread-analyzer.html
- https://docs.zephyrproject.org/latest/services/debugging/coredump.html
- https://docs.zephyrproject.org/latest/services/pm/device_runtime.html
- https://docs.zephyrproject.org/latest/kernel/services/threads/workqueue.html
- https://interrupt.memfault.com/blog/cortex-m-fault-debug
