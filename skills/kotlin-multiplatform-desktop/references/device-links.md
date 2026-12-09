# Device links on the desktop: Bluetooth LE and serial

## One link interface for both apps

```kotlin
interface DeviceLink {
    val devices: StateFlow<List<LinkedDevice>>      // address, name, state, signal
    val messages: SharedFlow<Received>              // address, bytes, time
    suspend fun write(address: Long, bytes: ByteArray): Boolean   // false on timeout or failure
}
```

- Android implements it over `BluetoothGatt`, the desktop over its helper or serial port, tests
  and demos over a simulated device. Decoding, storage and UI only see the interface.
- Several links combine into one (`CombinedLink(simulated + real)`) so a development build shows
  simulated and real devices side by side.
- Messages go out with `tryEmit` on a `MutableSharedFlow(extraBufferCapacity = large)`; copy
  the bytes first. A slow consumer never blocks the reader thread.

## Bluetooth LE on a PC

- The JDK has no Bluetooth API at all. Options, in order of control:
  1. A small native helper program on the OS stack (on Windows, the WinRT
     `Windows.Devices.Bluetooth` API from a .NET or C++ program), started by the app and driven
     over stdin/stdout with one text line per command and per event.
  2. A Kotlin or Java library binding the native stacks. Check its current support for each OS
     you ship and its maintenance before choosing; older KMP BLE libraries had no JVM backend.
- Prove the chosen route holds a real device on the real PC (connect, subscribe, a long run,
  power cycle the device) before building features on it.

### Helper process protocol

```
app -> helper   scan <name-prefix> | open <addr> | close <addr> | write <addr> <hex> | quit
helper -> app   seen <addr> <rssi> <name> | state <addr> <Connected|Disconnected>
                ready <addr> | failed <addr> <reason> | n <addr> <time> <hex> | written <addr> ok|err
```

- One line per message, hex for bytes, address as fixed-width hex: trivial to log, replay and
  fake in a test.
- Read the helper's stdout on `Dispatchers.IO` in one loop; parse each line under `runCatching`
  so one bad line never kills the reader.
- Writes to stdin under a lock, flushed after each line.
- Each command is independent in the helper: opening one device never blocks another.
- Pair each `write` with its `written` answer through a per-device queue of
  `CompletableDeferred`, with a timeout; fail all pending writes when the link drops.
- Redirect or drain the helper's stderr: a full pipe blocks the helper.
- On close: send `quit`, wait briefly, then `destroyForcibly()`. A helper left running holds
  the devices and the next start finds none.
- Ship the helper self-contained (no runtime to install) under `appResourcesRootDir`, built by a
  Gradle `Exec` task the package depends on; find it in
  `compose.application.resources.dir`, else in the build output under `run`.

### Reconnection

- OS stacks can take tens of seconds to notice a lost device or to give up on an open. Reopen
  yourself: short delay after a drop, then again after a patience limit, only while the device
  is heard advertising.
- Never reopen on every advertisement: an open still pending is cancelled and never completes.
- Record each reconnection time; a real device that drops regularly is the test bench for it.
- After reconnecting, redo what a fresh link needs (subscriptions, settings, clock) as on
  Android.

## Serial ports (jSerialComm)

- Dependency `com.fazecast:jSerialComm`; it carries native libraries for Windows, macOS, Linux
  and loads the right one at runtime. On Java 24+ the JVM may require
  `--enable-native-access=com.fazecast.jSerialComm` (or `ALL-UNNAMED`) in the launcher args.
- List with `SerialPort.getCommPorts()`; pick the device by USB serial number or port location
  and description, never by `COM3` or `/dev/ttyUSB0`, which change between plugs and reboots.
- Set baud rate, data bits, parity and stop bits explicitly; never rely on defaults.
- Choose one mode per port: event-driven (`addDataListener`) or blocking reads with
  `setComPortTimeouts`; never mix them on the same port.
- Event listener: `getListeningEvents()` returns the mask; `LISTENING_EVENT_DATA_RECEIVED`
  hands the bytes (`event.receivedData`), `LISTENING_EVENT_DATA_AVAILABLE` needs your own read;
  `DATA_RECEIVED` wins when both are set.
- Framed protocols: `SerialPortMessageListener` (delimiter) or `SerialPortPacketListener`
  (fixed size) instead of reassembling by hand.
- `LISTENING_EVENT_PORT_DISCONNECTED`: close the port in the callback, reopen from your own
  loop or coroutine, never inside the callback.
- Keep callbacks short: copy the bytes, emit, return.
- Linux users need the serial group (`dialout`, `uucp`, depending on the distribution); macOS
  may need a USB driver for the bridge chip. Write it in the install notes.
- Close every port on exit: an open handle keeps the port busy for other programs.

## Testing links

- Unit-test the line parser and the reconnect logic with a fake process (piped streams) and a
  virtual clock; no hardware.
- A test against real devices runs only when asked (environment variable with the duration),
  and records the numbers (drops, reconnect times, lost messages).
- Anything on a real device or a real PC Bluetooth adapter is a `humain` criterion: say what to
  observe.

## Sources

- https://fazecast.github.io/jSerialComm/
- https://github.com/Fazecast/jSerialComm/wiki/Usage-Examples
- https://github.com/Fazecast/jSerialComm/wiki/Event-Based-Reading-Usage-Example
- https://learn.microsoft.com/en-us/windows/uwp/devices-sensors/bluetooth-low-energy-overview
- https://github.com/JuulLabs/kable
