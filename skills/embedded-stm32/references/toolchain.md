# STM32 toolchain, build and flashing

## The tools today

- STM32CubeMX is standalone: since STM32CubeIDE 2.0 (late 2025) the IDE no longer embeds
  the device configurator. Open the `.ioc` in CubeMX, generate, then refresh the IDE project
  by hand: the IDE does not see new files on its own.
- CubeMX generates an IDE project, a Makefile or a CMake project (with `CMakePresets.json`).
  Pick one per project and record it; switching later is a decision.
- STM32CubeCLT is the command-line bundle (GCC for Arm, CMake, Ninja, GDB server,
  `STM32_Programmer_CLI`, SVD files). CI and the check command use it, not the IDE.
- "STM32CubeIDE for Visual Studio Code" builds CubeMX CMake projects. ST names it the
  future direction; the Eclipse IDE still debugs better today. There is no converter from an
  IDE project to CMake: porting is manual, and proves parity (below).
- Record the versions of CubeMX, the firmware pack, the toolchain and the IDE or CLT in the
  repository; a silent upgrade changes generated code and flags.

## Building without a GUI

- CMake: `cmake --preset <preset>` then `cmake --build --preset <preset>`. CI builds every
  preset the project lists, plus the host tests.
- CubeIDE headless build: the IDE ships a `headless-build` script (`.bat` / `.sh`) wrapping
  `stm32cubeide -nosplash -application org.eclipse.cdt.managedbuilder.core.headlessbuild`.
  Typical form: `-data <fresh-workspace> -import <project-dir> -build <project>/<config>`
  (`-cleanBuild` to clean first). Read its `-help` on this machine: flags and paths changed
  between versions.
- Use a fresh, throwaway workspace for headless builds and close the IDE first: a workspace
  open in the GUI is locked, and stale `.metadata` makes "No project matched" errors.
- On Windows keep build paths short (a short folder or `subst`): long paths break the tools.

## Parity when leaving the IDE build

- Same source list, include paths, defines (`USE_HAL_DRIVER`, the part define), optimisation
  and warning flags, FPU and float ABI flags, linker script and `--specs`.
- Compare the map files: memory regions identical, FLASH and RAM use recorded; a difference of
  more than a few bytes is explained before the switch.

## Flashing with STM32_Programmer_CLI

- Form: `STM32_Programmer_CLI -c port=SWD [freq=<kHz>] [mode=UR] -w <file> [address] -v -rst`.
- `.elf` and `.hex` carry their addresses; a `.bin` needs the start address (`0x08000000`
  on most parts) after the file name.
- `-v` verifies after writing; `-rst` resets and runs; `-e all` erases the whole flash first.
- `mode=UR` (connect under reset) recovers a chip whose firmware disables SWD pins or sleeps
  at once; `mode=HOTPLUG` attaches without resetting a running target.
- Option bytes (`-ob`), read protection and mass erase are irreversible or brick-prone: only
  on an explicit task, the user runs them.
- Check `STM32_Programmer_CLI --help` on this machine before giving a command: options vary
  by version and probe.

## Sources

- https://community.st.com/t5/developer-news/stm32cubeide-2-0-0-interoperability-instead-of-integration/ba-p/856658
- https://www.st.com/content/st_com/en/campaigns/stm32-vs-code-extension-z11.html
- https://www.st.com/en/development-tools/stm32cubeclt.html
- https://community.st.com/t5/stm32cubeide-mcus/how-to-use-headless-build-for-continuous-integration/td-p/234016
- https://community.st.com/t5/stm32cubeide-mcus/stm32cubeide-line-command-build-on-windows/m-p/772145
- https://dev.st.com/stm32cube-docs/prog/latest/en/index.html (UM2237, STM32CubeProgrammer)
