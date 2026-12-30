#!/usr/bin/env bash
set -euo pipefail

cp en751627_dlink_dsl-g2452ge.dts openwrt/target/linux/econet/dts/

cat >> openwrt/target/linux/econet/image/en751627.mk << 'EOF'

define Build/squashfs
	cp $(KDIR)/root.squashfs $@ 2>/dev/null || cp $(BIN_DIR)/$(ROOTFS/squashfs/$(DEVICE_IMG_PREFIX)-rootfs.squashfs) $@
endef

define Device/dlink_dsl-g2452ge
  $(Device/dsa-migration)
  DEVICE_VENDOR := D-Link
  DEVICE_MODEL := DSL-G2452GE
  DEVICE_DTS := en751627_dlink_dsl-g2452ge
  SUPPORTED_DEVICES += dlink,dsl-g2452ge
  IMAGES := sysupgrade.bin rootfs.squashfs
  IMAGE/sysupgrade.bin := sysupgrade-tar | append-metadata
  IMAGE/rootfs.squashfs := squashfs
  DEVICE_PACKAGES := kmod-mt7603 kmod-mt7615e kmod-mt7663-firmware-ap kmod-usb-storage kmod-fs-vfat
endef
TARGET_DEVICES += dlink_dsl-g2452ge
EOF
