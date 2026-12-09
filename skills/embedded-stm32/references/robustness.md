# STM32 robustness: faults, asserts, watchdogs, stack, low power

## Fault handlers (Cortex-M3/M4/M7/M33)

- One assembly shim per fault picks the active stack (`EXC_RETURN` bit 2: MSP or PSP) and
  passes the stacked frame to a C handler; C code alone cannot find the frame reliably.
- Record: stacked PC and LR, xPSR, CFSR (`0xE000ED28`), HFSR, MMFAR and BFAR (valid only when
  CFSR says so), the reset reason, a build id. Cortex-M0/M0+ have no CFSR: record PC and LR.
- Store the record in a RAM section the startup code does not zero (`.noinit`), with a magic
  and a CRC; the next boot validates it, reports it (log, flash, uplink), then clears it.
- Reset after recording (`NVIC_SystemReset`); in a debug build, `__BKPT` first when a
  debugger is attached (`CoreDebug->DHCSR & C_DEBUGEN`).
- Enable the configurable faults (`SCB->SHCSR` MEMFAULTENA, BUSFAULTENA, USGFAULTENA) and
  divide-by-zero trapping (`SCB->CCR` DIV_0_TRP): a precise fault beats an escalated HardFault.
- An imprecise bus fault points past the faulting store; while debugging, disable write
  buffering (`ACTLR` DISDEFWBUF, where it exists) to make it precise.
- Decode a recorded PC with `arm-none-eabi-addr2line -e <elf> <pc>` against the exact ELF
  that ran: keep every released ELF.
- A full crash dump (registers plus stacks) uploaded and decoded on a host, as Memfault-style
  tools do, is a design decision; the minimal record above is not.

## Asserts

- One project assert macro: records file id and line (not the full path: it costs flash and
  leaks build paths) plus the caller's PC into the fault record, then resets.
- Keep it in release builds. An assert removed in release turns a detected bug into silent
  corruption; budget its flash cost instead.
- No side effects inside an assert expression.
- HAL's `assert_param` is enabled by `USE_FULL_ASSERT`; route its `assert_failed` to the
  project assert when it is on.
- `configASSERT` in FreeRTOS maps to the same macro: it catches wrong interrupt priorities
  and API misuse from an ISR.

## FreeRTOS stack and interrupt checks

- `configCHECK_FOR_STACK_OVERFLOW 2`: the kernel fills each stack with a pattern and checks
  the last 16 bytes at each switch. It catches most overflows, not all, and only after the
  fact: treat the hook as a fault (record the task name, reset).
- `uxTaskGetStackHighWaterMark` returns the minimum free space seen, in words; log it per task
  on a bench run under worst load and keep a margin.
- `configMAX_SYSCALL_INTERRUPT_PRIORITY` is never 0 and is written pre-shifted
  (`<< (8 - configPRIO_BITS)`). Cortex-M0/M0+ ports have no BASEPRI: this rule does not apply.
- Set `NVIC_PRIORITYGROUP_4` (all bits preemption); the CubeMX default does.
- After moving the HAL time base to a timer, check after each regeneration that
  `SysTick_Handler` still calls the kernel's tick handler.

## Watchdogs

- IWDG: clocked by the LSI, independent of the main clock; once started (by software or by
  the hardware option byte) only a reset stops it. LSI tolerance is wide: size the timeout
  from the datasheet's worst-case LSI frequency.
- WWDG: clocked from APB; it resets when refreshed too early (before the window) or too late.
  Its early-wakeup interrupt is the last chance to record state, not to refresh.
- Debug: freeze both with the DBGMCU freeze bits (enable the DBGMCU clock first on some
  families), so a breakpoint does not reset the target.
- Low power: whether the IWDG runs in Stop and Standby is an option byte on many parts
  (inverted logic on some); if it runs, wake up to refresh it.
- Refresh from one supervisor that checks a check-in from every task or main-loop stage in
  the period; a stuck task then causes a reset. Record the watchdog reset cause at boot
  (`RCC_FLAG_IWDGRST`, `RCC_FLAG_WWDGRST`) and clear the flags.

## Stop modes

- Typical sequence: mask interrupts, `HAL_SuspendTick()`, clear pending wake-up flags, enter
  (`HAL_PWREx_EnterSTOP2Mode(PWR_STOPENTRY_WFI)` or the part's equivalent), then on wake-up
  restore the clock tree (`SystemClock_Config()` or a lighter restore), `HAL_ResumeTick()`,
  unmask.
- Masking with PRIMASK still lets a pending interrupt wake the core; its handler then runs
  after the clocks are restored, not on the wake-up oscillator.
- A wake-up source not cleared before entry makes the next entry return at once: check and
  count early returns.
- Wake-up on UART or I2C in Stop needs a kernel clock that runs in Stop (HSI or LSE) selected
  for that peripheral.
- Measure the current: a floating input, a debug probe attached, or a clock request left on
  can add more than the Stop mode saves. Debug in Stop needs the DBGMCU low-power bits, which
  raise consumption: never measure with them set.

## Sources

- https://interrupt.memfault.com/blog/cortex-m-fault-debug
- https://docs.memfault.com/docs/mcu/reboot-reason-tracking
- https://community.st.com/t5/stm32-mcus/how-to-debug-a-hardfault-on-an-arm-cortex-m-stm32/ta-p/672235
- https://www.freertos.org/Documentation/02-Kernel/02-Kernel-features/09-Memory-management/02-Stack-usage-and-stack-overflow-checking
- https://freertos.org/RTOS-Cortex-M3-M4.html
- https://community.st.com/stm32-mcus-products-25/how-to-freeze-iwdg-without-resetting-mcu-149732
- https://community.st.com/stm32-mcus-embedded-software-32/is-it-mandatory-to-reconfigure-clocks-after-stop-mode-166833
- https://community.st.com/stm32cubemx-mcus-29/cubemx-freertos-using-systick-85361
