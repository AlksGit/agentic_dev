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

## Build and check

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

## With FreeRTOS

- From an interrupt, only the `…FromISR` calls, with `portYIELD_FROM_ISR`.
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

## Refus automatique

- A change outside a `USER CODE` zone of a generated file, or in `Drivers/`, `Middlewares/`,
  `MX_*_Init`, `SystemClock_Config`.
- A variable shared with an interrupt that is not `volatile`.
- A blocking call or a delay inside an interrupt handler; a blocking RTOS call from one.
- A wait loop without a timeout.
- An ignored HAL or RTOS return value.
- `malloc`/`free` not agreed, or a MISRA deviation without its comment when MISRA applies.
