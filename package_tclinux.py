#!/usr/bin/env python3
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
MAX_TCLINUX_SIZE = 0x1900000  # 25 MiB


def jamcrc(data: bytes) -> int:
    return (zlib.crc32(data) ^ 0xFFFFFFFF) & 0xFFFFFFFF


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: package_tclinux.py <raw_kernel_or_lzma> <header_src> <out_bin>", file=sys.stderr)
        return 1

    in_path = Path(sys.argv[1])
    hdr_path = Path(sys.argv[2])
    out_path = Path(sys.argv[3])

    raw = in_path.read_bytes()
    if len(raw) >= 14 and raw[0] == 0x5D:
        payload = raw
    else:
        filters = [{"id": lzma.FILTER_LZMA1, "dict_size": 0x800000, "lc": 3, "lp": 0, "pb": 2}]
        payload = lzma.compress(raw, format=lzma.FORMAT_ALONE, filters=filters)

    header = bytearray(hdr_path.read_bytes()[:HEADER_SIZE])
    if len(header) != HEADER_SIZE:
        print("Invalid 256-byte donor header", file=sys.stderr)
        return 1

    klen = len(payload)
    rlen = 0
    total = HEADER_SIZE + klen + rlen
    crc = jamcrc(payload)

    header[KLEN_OFFSET : KLEN_OFFSET + 4] = struct.pack(">I", klen)
    header[RLEN_OFFSET : RLEN_OFFSET + 4] = struct.pack(">I", rlen)
    header[TOTAL_SIZE_OFFSET : TOTAL_SIZE_OFFSET + 4] = struct.pack(">I", total)
    header[CRC_OFFSET : CRC_OFFSET + 4] = struct.pack(">I", crc)

    out = bytes(header) + payload
    if len(out) > MAX_TCLINUX_SIZE:
        print(f"Image too large for mtd2: {len(out)} > {MAX_TCLINUX_SIZE}", file=sys.stderr)
        return 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(out)
    print(f"Built {out_path} ({len(out)} bytes, klen={klen}, crc={crc:#010x})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
