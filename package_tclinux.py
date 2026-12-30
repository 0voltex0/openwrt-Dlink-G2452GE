#!/usr/bin/env python3
import argparse
import lzma
import struct
import sys
import zlib
from pathlib import Path

HEADER_SIZE = 256
TOTAL_SIZE_OFFSET = 0x08
CRC_OFFSET = 0x0C
KLEN_OFFSET = 0x50
RLEN_OFFSET = 0x54
MAX_TCLINUX_SIZE = 0x1900000  # 25 MiB (matches tclinux partition size)
ELF_MAGIC = b"\x7fELF"


def jamcrc(data: bytes) -> int:
    return (zlib.crc32(data) ^ 0xFFFFFFFF) & 0xFFFFFFFF


def crc32_ieee(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def compress_kernel_if_needed(raw: bytes) -> bytes:
    if raw.startswith(ELF_MAGIC):
        raise ValueError(
            "Input kernel is an ELF binary (vmlinux), not a flat raw binary. "
            "Convert vmlinux to a flat binary first (e.g. objcopy -O binary)."
        )
    # LZMA-alone header starts with properties byte (0x5d for lc=3,lp=0,pb=2) + 4-byte dict + 8-byte size
    if len(raw) >= 13 and raw[0] == 0x5D:
        return raw
    filters = [{"id": lzma.FILTER_LZMA1, "dict_size": 0x800000, "lc": 3, "lp": 0, "pb": 2}]
    return lzma.compress(raw, format=lzma.FORMAT_ALONE, filters=filters)


def compute_crc(mode: str, header: bytearray, kernel_payload: bytes, rootfs_bytes: bytes) -> int | None:
    if mode == "none":
        return None
    if mode == "jamcrc":
        return jamcrc(kernel_payload)
    if mode == "jamcrc-all":
        return jamcrc(kernel_payload + rootfs_bytes)
    if mode == "crc32":
        return crc32_ieee(kernel_payload)
    if mode == "crc32-all":
        return crc32_ieee(kernel_payload + rootfs_bytes)
    if mode == "jamcrc-full":
        # Zero out CRC field before computing full-image JAMCRC
        tmp = bytearray(header)
        tmp[CRC_OFFSET : CRC_OFFSET + 4] = b"\x00\x00\x00\x00"
        return jamcrc(bytes(tmp) + kernel_payload + rootfs_bytes)
    raise ValueError(f"Unsupported CRC mode: {mode}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Package EN751627 tclinux container (256B header + LZMA kernel + optional rootfs)"
    )
    parser.add_argument("kernel", type=Path, help="Raw flat kernel binary or pre-compressed LZMA kernel")
    parser.add_argument("header_src", type=Path, help="256-byte donor header file")
    parser.add_argument("out_bin", type=Path, help="Output tclinux image path")
    parser.add_argument(
        "--rootfs",
        type=Path,
        default=None,
        help="Optional rootfs image (e.g. squashfs) appended after kernel (sets rlen)",
    )
    parser.add_argument(
        "--crc-mode",
        choices=["jamcrc", "jamcrc-all", "jamcrc-full", "crc32", "crc32-all", "none"],
        default="jamcrc",
        help="CRC calculation mode written to offset 0x0C (default: jamcrc over kernel payload)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    if not args.kernel.is_file():
        print(f"Kernel file not found: {args.kernel}", file=sys.stderr)
        return 1
    if not args.header_src.is_file():
        print(f"Header file not found: {args.header_src}", file=sys.stderr)
        return 1

    hdr_bytes = args.header_src.read_bytes()[:HEADER_SIZE]
    if len(hdr_bytes) != HEADER_SIZE:
        print(f"Invalid donor header: expected {HEADER_SIZE} bytes, got {len(hdr_bytes)}", file=sys.stderr)
        return 1

    rootfs_bytes = b""
    if args.rootfs is not None:
        if not args.rootfs.is_file():
            print(f"Rootfs file not found: {args.rootfs}", file=sys.stderr)
            return 1
        rootfs_bytes = args.rootfs.read_bytes()

    try:
        kernel_payload = compress_kernel_if_needed(args.kernel.read_bytes())
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    header = bytearray(hdr_bytes)
    klen = len(kernel_payload)
    rlen = len(rootfs_bytes)
    total = HEADER_SIZE + klen + rlen

    header[KLEN_OFFSET : KLEN_OFFSET + 4] = struct.pack(">I", klen)
    header[RLEN_OFFSET : RLEN_OFFSET + 4] = struct.pack(">I", rlen)
    header[TOTAL_SIZE_OFFSET : TOTAL_SIZE_OFFSET + 4] = struct.pack(">I", total)

    try:
        crc_val = compute_crc(args.crc_mode, header, kernel_payload, rootfs_bytes)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if crc_val is not None:
        header[CRC_OFFSET : CRC_OFFSET + 4] = struct.pack(">I", crc_val)

    out = bytes(header) + kernel_payload + rootfs_bytes
    if len(out) > MAX_TCLINUX_SIZE:
        print(
            f"Image too large for tclinux partition: {len(out)} > {MAX_TCLINUX_SIZE} bytes",
            file=sys.stderr,
        )
        return 1

    args.out_bin.parent.mkdir(parents=True, exist_ok=True)
    args.out_bin.write_bytes(out)
    crc_msg = f"{crc_val:#010x}" if crc_val is not None else "unchanged"
    print(
        f"Built {args.out_bin} ({len(out)} bytes total: hdr={HEADER_SIZE}, "
        f"klen={klen}, rlen={rlen}, crc={crc_msg}, mode={args.crc_mode})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
