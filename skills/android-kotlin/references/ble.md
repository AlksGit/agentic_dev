# Bluetooth LE on Android: details and pitfalls

Read with the `Bluetooth LE` section of `SKILL.md`. "Unofficial" marks behaviour seen in AOSP
sources or reputable field guides, not in the Android documentation: treat it as likely, verify
it on the target devices.

## Permissions and setup

- API 31+: `BLUETOOTH_SCAN` to scan, `BLUETOOTH_CONNECT` to talk to a device,
  `BLUETOOTH_ADVERTISE` only to advertise. All three are runtime permissions ("Nearby devices").
- Declare legacy `BLUETOOTH` and `BLUETOOTH_ADMIN` with `maxSdkVersion="30"`.
- `ACCESS_FINE_LOCATION` with `maxSdkVersion="30"` when scans never derive location; keep it
  unbounded only if the app really uses scan results for location.
- `neverForLocation` on `BLUETOOTH_SCAN` filters some beacons out of results: do not use it in
  an app that looks for beacons.
- API 29-30 with scanning from a service: `ACCESS_BACKGROUND_LOCATION` is also required.
- Declare `<uses-feature android:name="android.hardware.bluetooth_le">`; `required="true"` hides
  the app on Play for devices without BLE, so use `false` if the app works without it and check
  `FEATURE_BLUETOOTH_LE` at runtime.
- `getBluetoothLeScanner()` returns `null` while Bluetooth is off: check before every scan.

## Companion device pairing

- Prefer `CompanionDeviceManager` (API 26+) to pick the device: the system shows the chooser and
  scans with filters, with no location permission (Location Services must still be on).
- CDM does not connect or keep scanning: connect with the GATT APIs after association.
- An association unlocks `REQUEST_COMPANION_RUN_IN_BACKGROUND` and
  `REQUEST_COMPANION_START_FOREGROUND_SERVICES_FROM_BACKGROUND`, the legitimate way to restart
  collection when the device comes back.
- API 36: use `startObservingDevicePresence(ObservingDevicePresenceRequest)` with a
  `CompanionDeviceService`; the `String` overload and `onDeviceAppeared` are deprecated.
- On API 36+ targets, connection-parameter requests (`requestConnectionPriority`) for a device
  associated with another app are ignored: associate your own app.
- `AssociationInfo.getDeviceMacAddress().toString()` is lowercase; uppercase it before
  `getRemoteDevice()`, which throws otherwise.
- Clear associations (`disassociate`) when the user removes a device.

## Scanning

- Stop as soon as the device is found; always set a time limit. Never scan in a loop.
- Unofficial: more than 5 `startScan` calls in 30 s and the stack silently ignores new scans
  (only a logcat line). Count starts and wait out the window.
- Unofficial: a scan running about 30 minutes without a stop is downgraded to opportunistic
  (results only when another app scans). Restart long scans before that.
- Unofficial: with the screen off, unfiltered scans return nothing; always pass a `ScanFilter`.
  Some controllers cannot filter on service data: filter on address or service UUID.
- Unofficial: recent versions force background scans to low-power mode whatever the settings
  ask.
- `SCAN_MODE_LOW_LATENCY` only while searching in the foreground; `LOW_POWER` or `BALANCED`
  for long or background scans.
- Up to API 30, a scan with Location Services off returns nothing and reports no error: check
  `LocationManager.isLocationEnabled()` and tell the user.
- Read a device address from the scan result; never hard-code an address that can rotate
  (resolvable private addresses change unless the device is bonded).

## Connecting

- `connectGatt(context, false, callback, TRANSPORT_LE)`: pass `TRANSPORT_LE`; unofficial: with
  the default transport, dual-mode devices may connect over classic and fail.
- `autoConnect = false` for a user-initiated connection: fast, times out (about 30 s, shorter on
  some devices). `autoConnect = true` is a background connection with no timeout, slower, and
  not a reconnection policy: on disconnect, reconnect yourself.
- API 37 deprecates the `connectGatt(Context, Boolean, ...)` overloads for
  `connectGatt(BluetoothGattConnectionSettings, Executor, callback)`; keep the old call behind a
  version check while minSdk is below 37.
- Call `discoverServices()` from the main thread; unofficial: some stacks drop
  `onServicesDiscovered` otherwise.
- After discovery, request MTU once. API 34+: the stack negotiates 517 on the first request and
  ignores later ones. If `onMtuChanged` never comes, assume 23 (20 bytes of payload).
- `requestConnectionPriority(CONNECTION_PRIORITY_HIGH)` only for a burst transfer, then back to
  `BALANCED`: high priority costs battery on both sides.
- Handle `onServiceChanged`: the peripheral's database changed, run discovery again.

## Operations

- No queue in the stack: one operation in flight per connection, the next starts in the
  previous callback, each with a timeout. Includes MTU, priority, descriptor writes.
- API 33+: `writeCharacteristic(char, value, type)` and `writeDescriptor(desc, value)` return a
  status code; `ERROR_GATT_WRITE_REQUEST_BUSY` means an operation is in flight, retry after a
  short delay. The old overloads return only a boolean.
- API 33+ callbacks: the stack calls the new `onCharacteristicChanged(gatt, char, value)` and
  `onCharacteristicRead(gatt, char, value, status)`; their default bodies forward to the old
  overloads. Override both for older devices but never call `super` in the new ones, or each
  event is handled twice. Below 33, read the value from the characteristic and copy it at once.
- Enable notifications in two steps: `setCharacteristicNotification(true)` then write the CCCD
  descriptor; a failed CCCD write means no data will ever come.
- `WRITE_TYPE_NO_RESPONSE` has no flow control from the peer: pace writes, or use
  `onCharacteristicWrite` as the signal to send the next.

## Errors and recovery

- Status 133 (`GATT_ERROR`, undocumented): usually out of range, connect timeout, or the
  peripheral refused. `close()`, drop the reference, retry a few times with backoff, then tell
  the user.
- Always `disconnect()` then `close()`; unofficial: each leaked `BluetoothGatt` holds one of the
  stack's limited client slots, and once they run out new connections fail with 133 until
  Bluetooth restarts.
- Unofficial workaround: calling the hidden `BluetoothGatt.refresh()` by reflection clears a
  stale cached GATT database. Non-SDK interface, may be blocked: last resort, behind a check,
  never the normal path.
- `GATT_INSUFFICIENT_AUTHENTICATION` or `GATT_INSUFFICIENT_ENCRYPTION`: call `createBond()`,
  wait for `ACTION_BOND_STATE_CHANGED` to `BOND_BONDED`, then repeat the operation.
- Do not bond unless the peripheral needs it: bonding shows a system dialog and its state lives
  outside the app.
- API 36 targets: `ACTION_KEY_MISSING` signals the peer lost its bond keys; ask the user to
  check the device is near before re-pairing. `ACTION_ENCRYPTION_CHANGE` with encryption on
  means the bond is restored. OEMs vary: keep the old bond-loss handling too.
- API 37 adds autonomous re-pairing on bond loss: test the bonded path on a recent device.
- Listen to `BluetoothAdapter.ACTION_STATE_CHANGED`: on `STATE_TURNING_OFF` close every
  `BluetoothGatt`; some versions never deliver the disconnect callback.

## Background

- Foreground service type `connectedDevice` with `FOREGROUND_SERVICE_CONNECTED_DEVICE` declared
  (API 34+), started only once a Bluetooth runtime permission is granted; otherwise
  `startForeground` throws `SecurityException`.
- Declare the foreground service types in Play Console (Policy, App content) when targeting 34+.
- Without `POST_NOTIFICATIONS`, the service still runs; its notification only shows in the Task
  Manager, not the drawer.

## Sources

- https://developer.android.com/develop/connectivity/bluetooth/bt-permissions
- https://developer.android.com/develop/connectivity/bluetooth/ble/find-ble-devices
- https://developer.android.com/develop/connectivity/bluetooth/companion-device-pairing
- https://developer.android.com/reference/android/bluetooth/BluetoothGatt
- https://developer.android.com/reference/android/bluetooth/BluetoothGattCallback
- https://developer.android.com/reference/android/bluetooth/BluetoothDevice
- https://android.googlesource.com/platform/packages/modules/Bluetooth/+/refs/heads/main/framework/java/android/bluetooth/BluetoothGattCallback.java
- https://developer.android.com/about/versions/14/behavior-changes-all#mtu-set-to-517
- https://developer.android.com/about/versions/16/behavior-changes-16
- https://developer.android.com/about/versions/17/behavior-changes-all
- https://developer.android.com/develop/background-work/services/fgs/service-types
- https://developer.android.com/develop/ui/views/notifications/notification-permission
- https://punchthrough.com/android-ble-guide/
