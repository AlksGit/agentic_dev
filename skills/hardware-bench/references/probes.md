# Probes, serial adapters and live reads

Tool facts checked against vendor documentation. Re-check the installed version's help: CLI
options change between releases.

## Selecting a probe by serial number

| Tool | Select | List |
|------|--------|------|
| SEGGER J-Link Commander (`JLink.exe` / `JLinkExe`) | `-USB <serial>` on the command line, or `SelectEmuBySN <serial>` as the first line of a command file | `ShowEmuList` command |
| STM32CubeProgrammer CLI (`STM32_Programmer_CLI`) | `-c port=SWD sn=<serial>`; never with `index=` | `-l` (or `-l st-link`) |
| OpenOCD | `adapter serial <serial>` in the config, before `init` | driver log at startup |
| Nordic nRF Util | `nrfutil device <cmd> --serial-number <serial>` | `nrfutil device list` |
| pyserial | match `ListPortInfo.serial_number` from `serial.tools.list_ports.comports()` | same |

- Without a serial, every tool above picks "the first" probe, which changes with USB order.
- J-Link: `-USB` also accepts a nickname; OpenOCD compares the J-Link serial and nickname.
  Use the serial anyway: nicknames are edited by hand.
- pyserial: USB fields are `None` on platforms without extended info and the same device may
  report different strings per OS; `comports()` order is arbitrary; with
  `include_links=True` one device appears twice. Fail if zero or two ports match.
- A probe with an integrated serial bridge exposes its serial on the probe and the COM port;
  pair them by serial, not by enumeration order.

## Batch mode, no dialogs

- J-Link Commander: `-CommandFile <file> -ExitOnError 1 -NoGui 1 -AutoConnect 1 -Device <d>
  -If SWD -Speed <kHz>`. End the file with `exit`. The process returns 1 on error, 0
  otherwise; check it, and parse the log as well.
- J-Link: `loadfile` verifies by default; `verifybin <file> <addr>` does no flash
  initialisation, so the target must already be connected. `savebin <file> <addr> <n>` is
  the backup read.
- STM32CubeProgrammer CLI: `-vb 3` for verbose output on a failed connect. Its default
  connect mode (`NORMAL`) resets and halts the target.
- nRF Util: `--json` gives machine-readable output; parse it rather than the text.
- `nrfutil device recover` and vendor "unsecure" steps erase all flash (and the config
  page): back up first, and treat them as destructive choices with no default.
- OpenOCD: `adapter speed` is in kHz and is an upper bound; the probe may run slower.

## Reading without halting

- On Cortex-M the debug port reaches memory through the AHB-AP, alongside the CPU, without
  halting it. Accesses can collide with the CPU on the bus and must be retried; on small
  cores the CPU has priority, so a busy loop can starve the read.
- J-Link: background memory access is supported on all Cortex-M cores; on Cortex-A/R and
  RISC-V it falls back to stop mode, which halts the CPU for each access. The Commander's
  `mem` commands halt the CPU "if necessary": confirm a counter advances across the read.
- STM32CubeProgrammer CLI: `mode=HOTPLUG` connects without halt or reset; check it on your
  part, errata list parts where it fails.
- Data caches: a live read sees RAM, not a dirty cache line. Read variables the firmware
  writes through, or place them in a non-cacheable region.
- Low-power modes can drop the debug link: a target that sleeps may look dead to the probe.

## RTT

- A control block in target RAM holds ring buffers; the probe finds it by scanning RAM or at
  a given address, and reads it in the background on Cortex-M.
- Background RTT does not affect timing; stop-mode RTT (cores without background access)
  halts the CPU for about a millisecond per access.
- Buffer modes: blocking (no loss, the firmware waits), skip (drops the whole message), trim
  (drops the excess). Record which one the firmware uses with the data.
- One host reader at a time (viewer, logger or the telnet port 19021), or the stream is
  split between them.
- With caches, align and size the buffers on cache lines and use an uncached alias.

## Power, ground and ESD

- USB allocates current in 100 mA units: a bus-powered hub gives 100 mA per port, a
  self-powered one up to 500 mA (USB 2.0). Some hubs claim self-powered and are not; some
  cannot give full current on every port at once.
- A ground loop through two USB hosts or a scope ground lead adds noise and can corrupt
  links when grounds differ by about a volt. A USB isolator breaks the loop; check that it
  supports the speed the device needs (many are full-speed only).
- ESD: wrist strap with its 1 MOhm series resistor, worksurface and strap bonded to one
  common ground point, never daisy-chained; test straps periodically. Bag boards in
  shielding bags off the bench.

## Sources

- https://kb.segger.com/J-Link_Commander
- https://kb.segger.com/Memory_accesses
- https://kb.segger.com/RTT
- https://dev.st.com/stm32cube-docs/prog/2.23.0/en/docs/markup/CubeProg_Command_Lines.html
- https://wiki.st.com/stm32mcu/wiki/STM32CubeProgrammer_errata_2.21.x
- https://openocd.org/doc/html/Debug-Adapter-Configuration.html
- https://docs.nordicsemi.com/bundle/nrfutil/page/nrfutil-device/nrfutil-device.html
- https://docs.nordicsemi.com/r/bundle/nrfutil/page/nrfutil-device/guides/programming_recovery.html
- https://pyserial.readthedocs.io/en/latest/tools.html
- https://interrupt.memfault.com/blog/a-deep-dive-into-arm-cortex-m-debug-interfaces
- https://research.kudelskisecurity.com/2019/07/31/swd-part-2-the-mem-ap
- https://en.wikipedia.org/wiki/USB_hub
- https://www.analog.com/en/resources/technical-articles/breaking-ground-loops-with-functional-isolation.html
- https://esda.org/assets/Documents/Fundamentals-of-ESD-Part-3-Basic-ESD-Control-Procedures-and-Materials.pdf
