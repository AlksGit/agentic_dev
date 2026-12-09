---
name: embedded-stm32
description: Domain knowledge for STM32 firmware in C with STM32CubeIDE / STM32CubeMX and the HAL or LL drivers, bare metal or FreeRTOS, MISRA when required. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing STM32 code.
---

# STM32 (CubeIDE, CubeMX, HAL)

Project facts (the board, the pin map, the peripherals in use) live in the `.ioc` and the
host `CLAUDE.md`; this skill holds what is true for any STM32 project.

## Generated code

CubeMX regenerates its files from the `.ioc`. Anything outside the protected zones is
silently overwritten at the next generation.
- Write only inside `/* USER CODE BEGIN <x> */` … `/* USER CODE END <x> */`, in the section
  meant for it: includes in `Includes`, globals in `PV`, prototypes in `PFP`, code in the
  numbered sections of `main`, handlers' bodies in the `*_it.c` user sections.
- Never change `MX_*_Init`, `SystemClock_Config`, `Drivers/` or `Middlewares/`: a change of
  peripheral, clock or pin goes through the `.ioc`, which the user edits in CubeMX.
- The `.ioc` and the generated files are committed together, in their own commit.
- One API style per file: HAL or LL, as the file already does.
- One `.ioc` per hardware target: a superset `.ioc` describes no real board and breaks
  regeneration.
- A HAL setter may store a value the generated init never reads: re-initialise the peripheral
  after `MX_*_Init` and read the register back.
- Record the CubeMX and firmware-pack versions. A file the generator stopped emitting
  (`syscalls.c`, `sysmem.c`) is committed, with the reason.

## Build and check

- Prefer CubeMX's CMake toolchain output, built with presets and Ninja. Moving a project off
  the IDE build proves parity: same sources, defines and flags, identical memory regions,
  FLASH and RAM sizes recorded.
- On Windows keep build paths short (a short folder or `subst`): long paths break the tools.
- CI builds every preset, listed from the project, plus the host tests.
- The check command builds without the IDE: STM32CubeIDE's headless build
  (`stm32cubeide … -application org.eclipse.cdt.managedbuilder.core.headlessbuild -build
  <project>/<config>`) or the project's CMake preset. Find the exact form with `--help` on
  this machine; never guess a path to the IDE.
- A build adds no new warning. Host-side unit tests (Unity, CppUTest, plain C on the PC) for
  logic that does not touch registers: parsers, filters, state machines.
- Flashing and anything on the board is a `humain` criterion: the user does it. Say the exact
  command (`STM32_Programmer_CLI -c port=SWD -w <elf> -v -rst`) and what to observe.

## C on a microcontroller

- Fixed-width types (`uint8_t`, `uint32_t`) for anything that touches hardware or a protocol.
- Variables shared with an interrupt are `volatile`; read-modify-write on them in a critical
  section (`__disable_irq()` / `__enable_irq()`, or the RTOS's).
- Every wait has a timeout: `HAL_*` calls with a real timeout, no `while (!flag);`.
- Check every `HAL_StatusTypeDef` return; an ignored one is cast to `(void)` on purpose.
- No `malloc`/`free` without the user's agreement on a strategy.
- Interrupt handlers are short: set a flag, push to a queue, return. No `HAL_Delay`, no
  printing, no blocking call inside.
- A handler's name matches the vector table exactly: a typo silently creates a new weak symbol.
- Linker script, startup file and option bytes change only when the task says so.

## Peripherals and timing

- Enable a peripheral's clock before writing its registers: an unclocked peripheral keeps
  nothing and the call still reports success.
- Derive SPI, I2C, UART and timer settings from the clock actually running, never from a
  constant; re-derive them when the system clock changes.
- Choose the SPI clock from the datasheet: data-valid time plus setup time fit in half a period.
- Lower the GPIO speed of lines next to a fast UART: the fastest setting causes framing errors.
- From about 1 Mbaud, receive by circular DMA into a ring with half, full and idle callbacks;
  one interrupt per byte overruns.
- Bound every DMA wait and abort on timeout; check which DMA channels a request can use before
  assigning any.
- Wait the datasheet maximum plus one tick: a 9 ms wait on a 1 ms tick can last 8 ms.
- Read back a sensor's mode register after configuring it: some parts drop a write made too
  soon.
- A datasheet erratum found by measurement is written next to the constant, so nobody
  "corrects" it back.
- Re-check the level of an edge-triggered FIFO line after each drain, or the stream stops
  under load. Drain at a fixed cadence that includes the drain time.
- Split each driver into a portable core, tested on the host against a model of the part, and
  a thin board port.
- Host tests of a wire format assert literal bytes, not a round trip; compile them with the
  target's enum size (`-fshort-enums`).

## Memory and storage

- Never trust a length read from external memory: an unpowered or blank chip reads all ones.
  Bound it by the caller's capacity and start empty when it does not fit.
- Check every store and queue push; count every refusal, so lost equals counted.
- State the full-buffer policy (keep oldest or newest) as a decision.

## Power and boot

- Decide the entry into a stop mode with interrupts masked, just before `WFI`; refuse and count
  the entry when a peripheral that cannot run in it is still on.
- Unused pins, and pins of unpowered parts, in analog mode: never power a part through its
  inputs.
- Start the LSE at a drive level guaranteed for the crystal.
- Write the RTC calendar once; guard `HAL_RTC_Init` from resetting it at every boot.
- Start the independent watchdog at its longest timeout before slow boot steps, then tighten.
- Stamp the build with `git describe --dirty`; print a boot report (reset cause, parts found,
  version).
- Build switches for debugging and measuring (no low power, bench console) are build options,
  never edits.

## With FreeRTOS

- From an interrupt, only the `…FromISR` calls, with `portYIELD_FROM_ISR`.
- Size stacks from the measured watermark, not a guess; a task that formats text needs much
  more than one that does not.
- A notification value read without blocking is cleared once read.
- `pvPortMalloc`/`vPortFree`, never `malloc`. Task stack sizes and priorities are named
  constants; data between tasks and interrupts goes through queues or semaphores.
- `FreeRTOSConfig.h` and task priorities are a design decision: ask.

## With MISRA C:2012 (when the project says so)

No dynamic memory, recursion or `goto`; explicit casts; every `switch` case ends in `break`
or a `/* falls through */`; a deviation only with the user's agreement, documented on the
line above: `/* MISRA C:2012 deviation: Rule x.y — <reason> */`.

## Demander

- A new peripheral, pin, clock or DMA channel: the user changes the `.ioc` first.
- A new task, a priority, a stack size, a heap strategy.
- Any change to the linker script, the startup file, the bootloader or option bytes.
- A timeout or a retry policy the task does not state.
- What to drop when a buffer is full; a change to a wire format.

## Refus automatique

- A change outside a `USER CODE` zone of a generated file, or in `Drivers/`, `Middlewares/`,
  `MX_*_Init`, `SystemClock_Config`.
- A variable shared with an interrupt that is not `volatile`.
- A blocking call or a delay inside an interrupt handler; a blocking RTOS call from one.
- A wait loop without a timeout.
- An ignored HAL or RTOS return value.
- `malloc`/`free` not agreed, or a MISRA deviation without its comment when MISRA applies.
- A length read from external memory used without a bound; an unchecked store or queue push.
- A clock-dependent setting computed from a magic constant.
- Removing the counters that found a bug.
