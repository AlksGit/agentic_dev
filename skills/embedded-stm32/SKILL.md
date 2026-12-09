---
name: embedded-stm32
description: Domain knowledge for STM32 firmware in C with STM32CubeMX, STM32CubeIDE or CMake (STM32CubeCLT, VS Code) and the HAL or LL drivers, bare metal or FreeRTOS, MISRA when required. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing STM32 code.
---

# STM32 (CubeMX, CubeIDE or CMake, HAL/LL)

Project facts (the board, the pin map, the peripherals in use) live in the `.ioc` and the
host `CLAUDE.md`; this skill holds what is true for any STM32 project.

## Generated code

CubeMX regenerates its files from the `.ioc`. Anything outside the protected zones is
silently overwritten at the next generation.
- Write only inside `/* USER CODE BEGIN <x> */` … `/* USER CODE END <x> */`, in the section
  meant for it: includes in `Includes`, globals in `PV`, prototypes in `PFP`, code in the
  numbered sections of `main`, handlers' bodies in the `*_it.c` user sections.
- Never change `MX_*_Init`, `SystemClock_Config`, `Drivers/` or `Middlewares/`: a change of
  peripheral, clock or pin goes through the `.ioc`, which the user edits in CubeMX (standalone
  since CubeIDE 2.0: the IDE no longer embeds it).
- The `.ioc` and the generated files are committed together, in their own commit.
- One API style per file: HAL or LL, as the file already does. LL is thin register access
  with no timeout or state handling: the caller owns both.
- One `.ioc` per hardware target: a superset `.ioc` describes no real board and breaks
  regeneration.
- A HAL setter may store a value the generated init never reads: re-initialise the peripheral
  after `MX_*_Init` and read the register back.
- Record the CubeMX and firmware-pack versions. A file the generator stopped emitting
  (`syscalls.c`, `sysmem.c`) is committed, with the reason.

## Build and check

Read `references/toolchain.md` when setting up or changing the build, the check command, CI
or flashing.
- Prefer CubeMX's CMake output, built with presets and Ninja (STM32CubeCLT on the command
  line). Moving off the IDE build proves parity: same sources, defines, flags, memory regions.
- The check command builds without a GUI: the project's CMake preset, or CubeIDE's headless
  build. Find the exact form on this machine; never guess a path to a tool.
- A build adds no new warning. Host-side unit tests (Unity, CppUTest, plain C on the PC) for
  logic that does not touch registers: parsers, filters, state machines.
- Flashing and anything on the board is a `humain` criterion: the user does it. Say the exact
  command (`STM32_Programmer_CLI -c port=SWD -w <file.elf> -v -rst`) and what to observe.

## C on a microcontroller

- Fixed-width types (`uint8_t`, `uint32_t`) for anything that touches hardware or a protocol.
- Variables shared with an interrupt are `volatile`; read-modify-write on them in a critical
  section (save and restore PRIMASK, or the RTOS's); `volatile` alone is not atomic.
- Every wait has a timeout: `HAL_*` calls with a real timeout, no `while (!flag);`.
- Check every `HAL_StatusTypeDef` return; an ignored one is cast to `(void)` on purpose.
- No `malloc`/`free` without the user's agreement on a strategy.
- Interrupt handlers are short: set a flag, push to a queue, return. No `HAL_Delay`, no
  printing, no blocking call inside.
- A handler's name matches the vector table exactly: a typo silently creates a new weak symbol.
- Linker script, startup file and option bytes change only when the task says so.

## Peripherals and timing

Read `references/peripherals.md` when writing or reviewing a driver, an RTC or clock setup.
- Enable a peripheral's clock before writing its registers: an unclocked peripheral keeps
  nothing and the call still reports success.
- Derive SPI, I2C, UART and timer settings from the clock actually running, never from a
  constant; re-derive them when the system clock changes.
- From about 1 Mbaud, receive by circular DMA into a ring with half, full and idle callbacks;
  one interrupt per byte overruns.
- Bound every DMA wait and abort on timeout; check which DMA channels a request can use before
  assigning any. On cores with a data cache, clean or invalidate DMA buffers.
- Wait the datasheet maximum plus one tick: a 9 ms wait on a 1 ms tick can last 8 ms.

## Memory and storage

- Never trust a length read from external memory: an unpowered or blank chip reads all ones.
  Bound it by the caller's capacity and start empty when it does not fit.
- Check every store and queue push; count every refusal, so lost equals counted.
- State the full-buffer policy (keep oldest or newest) as a decision.

## Faults, asserts and watchdogs

Read `references/robustness.md` when writing a fault handler, an assert policy, a watchdog
scheme or low-power code.
- Every fault handler records the fault (stacked PC, LR, CFSR, HFSR, fault addresses) in a
  `.noinit` RAM region, then resets; the next boot reports it. An empty `while (1)` hides it.
- Asserts stay on in release builds: a failed assert records its location and resets, it does
  not spin. HAL's `assert_param` (`USE_FULL_ASSERT`) is a debug aid, not that policy.
- Once started the IWDG cannot be stopped except by a reset: start it at its longest timeout
  before slow boot steps, then tighten. Freeze it in debug (DBGMCU) so a breakpoint does not
  reset the chip.
- Feed the watchdog from one place that checks every task or loop made progress; never from a
  timer interrupt, which keeps running when the application is stuck.

## Power and boot

- Decide the entry into a stop mode with interrupts masked, just before `WFI`; refuse and count
  the entry when a peripheral that cannot run in it is still on.
- After Stop the core runs on its wake-up oscillator (HSI or MSI): restore the clock tree
  before anything timing-dependent runs, then resume the tick.
- Unused pins, and pins of unpowered parts, in analog mode: never power a part through its
  inputs.
- Stamp the build with `git describe --dirty`; print a boot report (reset cause from the RCC
  flags, then cleared; parts found; version; last fault record).
- Build switches for debugging and measuring (no low power, bench console) are build options,
  never edits.

## With FreeRTOS

- From an interrupt, only the `…FromISR` calls, passing `pxHigherPriorityTaskWoken` to
  `portYIELD_FROM_ISR`.
- An interrupt that calls a `…FromISR` API has a priority numerically at or above
  `configMAX_SYSCALL_INTERRUPT_PRIORITY`; the reset priority 0 is above it and corrupts the
  kernel. Keep all NVIC bits as preemption priority.
- The HAL time base is a spare timer, not SysTick, which the kernel owns.
- `configASSERT` defined and `configCHECK_FOR_STACK_OVERFLOW` at 2 with
  `vApplicationStackOverflowHook` that records and resets, in every build.
- Size stacks from the measured watermark (`uxTaskGetStackHighWaterMark`), not a guess; a task
  that formats text needs much more than one that does not.
- A notification value read without blocking is cleared once read.
- `pvPortMalloc`/`vPortFree`, never `malloc`; prefer static creation. Task stack sizes and
  priorities are named constants; data between tasks and interrupts goes through queues,
  notifications or semaphores.
- `FreeRTOSConfig.h` and task priorities are a design decision: ask.

## With MISRA C:2012 (when the project says so)

No dynamic memory, recursion or `goto`; explicit casts; every `switch` clause ends in an
unconditional `break` (Rule 16.3: a fall-through is a deviation); a deviation only with the
user's agreement, documented on the line above: `/* MISRA C:2012 deviation: Rule x.y — <reason> */`.

## Demander

- A new peripheral, pin, clock or DMA channel: the user changes the `.ioc` first.
- A new task, a priority, a stack size, a heap strategy, an interrupt priority.
- Any change to the linker script, the startup file, the bootloader or option bytes.
- A timeout, a retry policy or a watchdog period the task does not state.
- What to drop when a buffer is full; a change to a wire format.

## Refus automatique

- A change outside a `USER CODE` zone of a generated file, or in `Drivers/`, `Middlewares/`,
  `MX_*_Init`, `SystemClock_Config`.
- A variable shared with an interrupt that is not `volatile`.
- A blocking call or a delay inside an interrupt handler; a blocking RTOS call from one, or a
  `…FromISR` call from an interrupt above `configMAX_SYSCALL_INTERRUPT_PRIORITY`.
- A wait loop without a timeout.
- An ignored HAL or RTOS return value.
- A fault handler or a failed assert that spins without recording; a watchdog fed from a
  timer interrupt.
- `malloc`/`free` not agreed, or a MISRA deviation without its comment when MISRA applies.
- A length read from external memory used without a bound; an unchecked store or queue push.
- A clock-dependent setting computed from a magic constant.
- Removing the counters that found a bug.
