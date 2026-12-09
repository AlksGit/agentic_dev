# Finding and talking to devices: serial, USB, BLE

Detail behind the Talking to devices section of `SKILL.md`.

## Serial ports (pyserial)

- `serial.tools.list_ports.comports()` returns `ListPortInfo` objects, in no fixed order.
- Fields: `device` (`COM7`, `/dev/ttyUSB0`), `name`, `description`, `hwid`, and for USB
  devices `vid`, `pid` (ints), `serial_number`, `location`, `manufacturer`, `product`,
  `interface`. The USB fields are `None` for non-USB ports; `description` and `hwid` can be
  `n/a` on some systems; strings differ between operating systems for the same device.
- Match a device by `(vid, pid, serial_number)`; fall back to `location` (the physical USB
  port) only for devices without a serial number, and say so.
- `list_ports.grep(regex)` searches `name`, `description` and `hwid`; fine for a picker
  filter, not for identity.
- Composite devices expose several ports with the same serial number: tell them apart by
  `interface` or `location`, documented per device in the host project.
- Re-enumerate after a reset or firmware update: the port name may change.
- Open with an explicit `timeout` (read) and `write_timeout`; a read without timeout blocks
  forever when the device stops talking.
- Close in `finally` or a `with` block: on Windows a port left open stays locked until the
  process dies ("Access is denied").
- Line protocols: read until a terminator with a deadline, never `readline()` without timeout.

## Fakes and recordings

- The fake implements the same small interface as the real link (`open`, `read`, `write`,
  `close`), replays recorded exchanges and injects faults: timeout, garbage, disconnect.
- The port picker is tested with a fake `comports()` list including a non-USB port and two
  identical devices with different serial numbers.

## BLE with bleak

- bleak is asyncio-only. In a Qt app run it on a dedicated thread that owns an asyncio loop
  (`asyncio.run` in a `QThread` or `threading.Thread`), and talk to it through thread-safe
  queues or `asyncio.run_coroutine_threadsafe`; results come back to the UI by Qt signals.
- Windows backend (WinRT): bleak needs the calling thread in the COM multithreaded apartment
  (MTA). A thread already initialised as STA (by a GUI toolkit or `pywin32`) hangs it;
  bleak offers `uninitialize_sta()` / `allow_sta()` for those cases. A dedicated worker
  thread avoids the problem.
- Scan with `BleakScanner` filtered by `service_uuids`; identify the device by address plus
  advertised name or data, never by name alone.
- Windows caches GATT values; reads default to the device (`use_cached=False`).
- `connect(timeout=...)` always; handle `disconnected_callback`; reconnect with backoff.
- Windows reports scan response and advertisement separately; do not assume all fields
  arrive in one callback.
- Pairing: `client.pair()` exists on Windows (no `protection_level` needed since bleak 1.0);
  `unpair()` also disconnects. If a device must be paired in the OS settings, document it.

## Vendor command-line tools

- One runner object launches them (`subprocess.run([...], timeout=..., capture_output=True,
  text=True, encoding=...)`), list form, never `shell=True`.
- Parse output defensively; record real output under `tests/recorded/` for each tool version.
- Check the exit code and the output: some tools exit 0 on failure.
- From a frozen app, launch tools with a clean environment (see
  `references/packaging-windows.md`).

## Sources

- https://pyserial.readthedocs.io/en/latest/tools.html
- https://pyserial.readthedocs.io/en/latest/pyserial_api.html
- https://bleak.readthedocs.io/en/latest/backends/windows.html
- https://bleak.readthedocs.io/en/latest/api/client.html
- https://docs.python.org/3/library/subprocess.html
