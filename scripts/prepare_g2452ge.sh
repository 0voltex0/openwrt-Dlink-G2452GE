#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OW_DIR="$REPO_ROOT/openwrt"

PATCH_FILE=""
for candidate in "$REPO_ROOT"/0001-*.patch "$REPO_ROOT"/patches/0001-*.patch "$REPO_ROOT"/*.patch "$REPO_ROOT"/patches/*.patch; do
  if [ -f "$candidate" ]; then
    PATCH_FILE="$candidate"
    break
  fi
done

if [ -n "$PATCH_FILE" ]; then
  echo "Applying patch: $PATCH_FILE"
  git -C "$OW_DIR" apply "$PATCH_FILE"
else
  echo "No *.patch file found in repo root or patches/; continuing."
fi

cp "$REPO_ROOT/en751627_dlink_dsl-g2452ge.dts" "$OW_DIR/target/linux/econet/dts/"

cat >> "$OW_DIR/target/linux/econet/image/en751627.mk" << 'EOF'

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
