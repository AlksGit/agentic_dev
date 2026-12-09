# Zephyr and NCS: build, sysbuild, partitions, MCUboot

## west build

- `-p always` (or bare `-p`) forces a pristine build; `-p auto` wipes only when the board or
  the app changes; the default (`build.pristine`) is `never`. The check command uses `always`.
- Extra Kconfig fragments: `-- -DEXTRA_CONF_FILE="a.conf;b.conf"`; extra overlays:
  `-DEXTRA_DTC_OVERLAY_FILE=…`. A different base config: `-DFILE_SUFFIX=<suffix>` picks
  `prj_<suffix>.conf` and matching overlays.
- Per-image options under sysbuild take the image name as prefix:
  `-D<image>_CONF_FILE=…`, `-Dmcuboot_EXTRA_CONF_FILE=…`.
- Inspect, never guess: `west build -t menuconfig` (or `guiconfig`), the merged
  `zephyr/.config` and `zephyr/zephyr.dts` in the build folder of each image.
- Board targets use the hardware model v2 form `<board>/<soc>[/<cpucluster>][/<variant>]`
  (for example `.../cpuapp/ns` for a non-secure build); an old short name may no longer exist.

## Sysbuild

- Sysbuild builds several images (application, MCUboot, network-core image) from one
  command. NCS enables it for every application; `--no-sysbuild` skips it for one build.
- Upstream Zephyr: `--sysbuild` per build, or `west config build.sysbuild True`.
- Settings for sysbuild live in `sysbuild.conf` (or `-DSB_CONF_FILE=…`) and use the
  `SB_CONFIG_` prefix; per-image configuration goes in `sysbuild/<image>.conf` or
  `sysbuild/<image>/` in the application folder.
- nRF5340 radio core: `SB_CONFIG_NETCORE_IPC_RADIO=y` with
  `SB_CONFIG_NETCORE_IPC_RADIO_BT_HCI_IPC=y` for Bluetooth over HCI (`…_BT_RPC`,
  `…_IEEE802154` for other stacks); SDK samples use `SB_CONFIG_NRF_DEFAULT_IPC_RADIO`.
  Check the names on the SDK version in use.

## Partitions

- Upstream Zephyr: fixed partitions in devicetree (`fixed-partitions` under the flash node),
  chosen by `zephyr,code-partition`.
- NCS: the Partition Manager (`pm_static.yml`, generated `partitions.yml`) is deprecated.
  NCS 3.3 keeps it on with a warning; the next major release turns it off by default
  (`SB_CONFIG_PARTITION_MANAGER=n`) and a later one removes it.
- Migrate with the SDK's `scripts/pm_to_dts.py` on a `--cmake-only` build, review its overlay
  by hand, then delete the `pm_static*` files. Never keep both: with the manager on, the
  devicetree partitions are ignored.
- A partition change on a shipped product breaks updates (MCUboot slots, settings storage):
  it is a design decision with a migration plan.

## MCUboot and signed images

- Enable with `SB_CONFIG_BOOTLOADER_MCUBOOT=y` in `sysbuild.conf`; sysbuild builds and signs
  the application (`zephyr.signed.bin`, `.hex`) for the slots.
- The default key is public. Any image that leaves the bench is signed with the project's own
  key: `SB_CONFIG_BOOT_SIGNATURE_KEY_FILE` with an absolute path, and
  `SB_CONFIG_BOOT_SIGNATURE_TYPE_*` matching it. The private key never enters the repository.
- Choose the update mode (swap with revert, overwrite only, direct-xip) as a decision; with
  swap the new image confirms itself (`boot_write_img_confirmed`) only after a self-test,
  otherwise MCUboot reverts at the next reset.
- Bump the image version (`VERSION` file or `CONFIG_MCUBOOT_IMGTOOL_SIGN_VERSION`) on each
  release; enable downgrade prevention when the product needs it.
- The bootloader is rarely updatable in the field: its key, slot layout and options are fixed
  before the first shipment.

## Twister

- Run suites on the host: `west twister -p native_sim -T tests/` (`-T` takes a folder of
  `testcase.yaml` or `sample.yaml`).
- On hardware: `--device-testing` with `--device-serial <port>` or a `--hardware-map` file;
  this is a `humain` step.
- `native_sim` replaced `native_posix` (deprecated in Zephyr 4.0, since removed); symbols
  named `NATIVE_POSIX_*` were renamed `NATIVE_SIM_*`.

## Sources

- https://nrfconnectdocs.nordicsemi.com/ncs/latest/nrf/app_dev/config_and_build/sysbuild/sysbuild_configuring_west.html
- https://nrfconnectdocs.nordicsemi.com/ncs/latest/nrf/releases_and_maturity/migration/migration_partitions.html
- https://nrfconnectdocs.nordicsemi.com/ncs/latest/nrf/app_dev/config_and_build/sysbuild/sysbuild_forced_options.html
- https://nrfconnectdocs.nordicsemi.com/ncs/latest/nrf/applications/ipc_radio/README.html
- https://docs.zephyrproject.org/latest/build/sysbuild/index.html
- https://docs.zephyrproject.org/latest/releases/migration-guide-4.0.html
- https://docs.zephyrproject.org/latest/releases/migration-guide-4.2.html
- https://academy.nordicsemi.com/ (nRF Connect SDK Intermediate, lessons on sysbuild and DFU with custom keys)
