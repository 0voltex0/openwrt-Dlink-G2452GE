# OpenWrt Support for D-Link DSL-G2452GE (EcoNet EN751627)

Initial OpenWrt port (based on OpenWrt SNAPSHOT, Linux 6.18.x, target `econet/en751627`, adapted from GalacticHyena's EN751627 port) for the **D-Link DSL-G2452GE**.

## Hardware Specifications

| Component | Details |
| :--- | :--- |
| **SoC** | EcoNet EN751627 (MIPS 1004Kc, 4 VPEs, big-endian) |
| **RAM** | 256 MB |
| **Flash** | 128 MB SPI NAND (EcoNet BMT) |
| **Wi-Fi (2.4 GHz)** | MediaTek MT7603E (PCIe0 `0000:01:00.0`) |
| **Wi-Fi (5 GHz)** | MediaTek MT7663 (PCIe1 `0001:01:00.0`) |
| **Ethernet** | Integrated MT7530-class GSW + 4× 1 Gbps RJ45 |
| **USB** | 1× USB 3.0 (`xhci-mtk`) |
| **Serial (UART)** | 115200 8N1 (`free bootbase` v1.1 `bldr>` bootloader) |

## NAND Flash Layout

| Partition | Offset | Size | Notes |
| :--- | :--- | :--- | :--- |
| `bootloader` | `0x0000000` | `0x0040000` (256 KB) | Read-only (`free bootbase` v1.1) |
| `romfile` | `0x0040000` | `0x0040000` (256 KB) | Read-only (stock default config) |
| `tclinux` | `0x0080000` | `0x1900000` (25 MB) | Stock PRIMARY firmware (kept untouched!) |
| `tclinux_slave` | `0x1980000` | `0x0400000` (4 MB) | OpenWrt kernel (replaces backup slave firmware) |
| `openwrt_ubi` | `0x1d80000` | `0x1500000` (21 MB) | OpenWrt SquashFS + UBIFS overlay |
| `reservearea` | `0x3280000` | `0x0120000` (1.125 MB) | Read-only (factory XML config, MACs & calibration) |

## Stock NAND Partitions (`mtd0` – `mtd8`)
1. `mtd0` (`bootloader`): `0x0000000` – `0x0040000` (256 KB, bootbase)
2. `mtd1` (`romfile`): `0x0040000` – `0x0080000` (256 KB, default settings)
3. `mtd2` (`kernel`): `0x0080000` – `0x04642b5` (~3.89 MB, primary kernel)
4. `mtd3` (`rootfs`): `0x0480000` – `0x1430000` (~15.69 MB, primary root filesystem)
5. `mtd4` (`tclinux`): `0x0080000` – `0x1980000` (25 MB, primary firmware container)
6. `mtd5` (`kernel_slave`): `0x1980000` – `0x1d642b5` (~3.89 MB, backup kernel)
7. `mtd6` (`rootfs_slave`): `0x1d80000` – `0x2d30000` (~15.69 MB, backup root filesystem)
8. `mtd7` (`tclinux_slave`): `0x1980000` – `0x3280000` (25 MB, backup firmware container)
9. `mtd8` (`reservearea`): `0x3280000` – `0x33a0000` (1.125 MB, calibration and factory XML)

## GPIO Mapping (Extracted from Stock `/proc/tc3162/led_def`)

### LEDs (all Active-Low)
- `GPIO 5` (`&gpio0 5`): `green:power` (default-state: `on`)
- `GPIO 4` (`&gpio0 4`): `red:power` (Power/Status red)
- `GPIO 11` (`&gpio0 11`): `green:dsl`
- `GPIO 6` (`&gpio0 6`): `green:wan` (Internet green)
- `GPIO 10` (`&gpio0 10`): `red:wan` (Internet red)
- `GPIO 8` (`&gpio0 8`): `green:phone`
- `GPIO 7` (`&gpio0 7`): `green:usb`
- `GPIO 9` (`&gpio0 9`): `green:wlan-2g`
- `GPIO 22` (`&gpio0 22`): `green:wlan-5g`

### Buttons (`gpio-keys-polled`, Active-Low)
- `GPIO 28` (`&gpio0 28`): `reset` (`KEY_RESTART`)
- `GPIO 26` (`&gpio0 26`): `wps` (`KEY_WPS_BUTTON`)

*(Note: `gpio-keys-polled` is required because the EN751627 GPIO controller does not expose per-pin IRQs.)*

## What Works
- RAM boot (`initramfs`) via `bldr>` bootloader TFTP server (`jump 80020000`)
- Clean software `reboot` via EN751627 Watchdog Timer 5 (`0004-mips-econet-en751627-wdt-reboot.patch`)
- Dual-band Wi-Fi (`MT7603E` 2.4 GHz via `kmod-mt7603` + `MT7663` 5 GHz via `kmod-mt7615e` / `kmod-mt7663-firmware-ap`)
- Gigabit Ethernet (`econet,en751221-eth` in dumb-switch mode with TX padding & RX VLAN fixes)
- Front-panel LEDs and physical Reset/WPS buttons
- USB 3.0 host (`xhci-mtk`), LuCI web interface

## Known Limitations / TODO
1. **xDSL / GPON modem:** Not supported (proprietary EcoNet binary firmware/drivers).
2. **DSA switch (`mt7530`):** `mt7530-mmio` for `econet,en7528-switch` hangs on `EN751627`. Currently uses `econet,en751221-eth` in dumb-switch mode (with `LAN2` inactive). Full DSA support for EN751627's integrated MT7530 switch is still needed.
3. **Wi-Fi EEPROM & MAC:** Uses default driver EEPROMs (`mt7603e_e2p.bin` / `mt7663_e2p.bin`); mapping board-specific calibration and MAC offsets from `reservearea` (`0x3280000`) is TODO.

## Files Included
- `en751627_dlink_dsl-g2452ge.dts` — Device Tree source for D-Link DSL-G2452GE
- `.github/workflows/build-g2452ge.yml` — GitHub Actions automated OpenWrt build workflow
- `0001-econet-en751627-add-tplink-archer-vx1800v.patch` — OpenWrt target patch (`en751627.mk` + SoC DTSI)
- `0002-econet-eth-tx-pad-and-rx-vlan.patch` — Upstream bugfix patch for `econet-eth` (TX padding & RX VLAN tag)
- `0003-econet-eth-fix-tx-busy-uaf-and-napi-lock.patch` — Upstream bugfix patch for `econet-eth` (TX `-EBUSY` UAF & NAPI lock)
- `0004-mips-econet-en751627-wdt-reboot.patch` — EN751627 Watchdog Timer 5 hardware reboot fix (`arch/mips/econet/init.c`)

## Bootloader (`bldr>`) Notes
- Interrupt boot on UART (`115200 8N1`) at `Press any key`.
- `xmdm` and `jump` take hex addresses/lengths **without** `0x` prefix (e.g., `jump 80020000`).
- **RAM Boot via TFTP:** Set `ipaddr 192.168.1.1` in `bldr>`, push the `initramfs` `.bin` file via TFTP client from `192.168.1.2` (the bootloader loads it to `0x80020000` and prints `Invalid filename`—ignore this warning), then run `jump 80020000`.
- **Stock Image Header (`HDR2`):** Stock `tclinux` / `tclinux_slave` partitions use a 256-byte (`0x100`) big-endian `HDR2` (`0x32524448`) header (`0x00=0x32524448`, `0x04=0x100`, `0x08=total_size`, `0x0C=crc32`, `0x50=kernel_size`, `0x54=rootfs_size`, `0x7C=0x80002000`) followed by the LZMA kernel.
