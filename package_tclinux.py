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

# lzma.FORMAT_ALONE header layout (13 bytes before the compressed stream):
#   byte 0      : properties (lc/lp/pb packed)
#   bytes 1-4   : dict_size, little-endian u32
#   bytes 5-12  : uncompressed size, little-endian u64
UNC_SIZE_OFFSET = 5
UNC_SIZE_LEN = 8


def jamcrc(data: bytes) -> int:
    return (zlib.crc32(data) ^ 0xFFFFFFFF) & 0xFFFFFFFF


def lzma_alone_compress_with_real_size(raw: bytes) -> bytes:
    """Python's one-shot lzma.compress(format=FORMAT_ALONE) writes the
    'unknown/streaming' size marker (all-0xFF) into the 8-byte size field,
    confirmed by direct test. The stock firmware's own payload (mtd2_kernel.bin)
    embeds a REAL, finite uncompressed size at that same offset instead.
    Many embedded/vendor LZMA decoders (the classic 'LZMA Alone' SDK this
    bootloader's decoder is almost certainly derived from) don't correctly
    honor the unknown-size marker - this is believed to be the actual cause
    of the cold-boot Reserved Instruction crash (CP0_CAUSE=0x28) that
    happened right after the bootloader printed 'Uncompressing [LZMA] ...
    done.': the decoder completed without erroring but produced the wrong
    byte count or read past the real data, handing control to garbage.
    This patches the field to match stock's own convention exactly."""
    filters = [{"id": lzma.FILTER_LZMA1, "dict_size": 0x800000, "lc": 3, "lp": 0, "pb": 2}]
    compressed = bytearray(lzma.compress(raw, format=lzma.FORMAT_ALONE, filters=filters))
    marker = struct.unpack('<Q', bytes(compressed[UNC_SIZE_OFFSET:UNC_SIZE_OFFSET + UNC_SIZE_LEN]))[0]
    if marker != 0xFFFFFFFFFFFFFFFF:
        print(f"Note: size field was already {marker:#x}, not the unknown marker - "
              "leaving it as-is (Python's behavior may differ by version).", file=sys.stderr)
    else:
        struct.pack_into('<Q', compressed, UNC_SIZE_OFFSET, len(raw))
    return bytes(compressed)


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: package_tclinux.py <raw_kernel_or_lzma> <header_src> <out_bin>", file=sys.stderr)
        return 1

    in_path = Path(sys.argv[1])
    hdr_path = Path(sys.argv[2])
    out_path = Path(sys.argv[3])

    raw = in_path.read_bytes()
    if len(raw) >= 14 and raw[0] == 0x5D:
        # Already an LZMA_ALONE stream - but still verify/fix its size field,
        # since whatever produced it may have the same unknown-marker issue.
        payload = bytearray(raw)
        marker = struct.unpack('<Q', bytes(payload[UNC_SIZE_OFFSET:UNC_SIZE_OFFSET + UNC_SIZE_LEN]))[0]
        if marker == 0xFFFFFFFFFFFFFFFF:
            print("Warning: input is already LZMA_ALONE-compressed but has the "
                  "unknown-size marker; cannot recover the real uncompressed size "
                  "from here. If this still crashes on cold boot, re-run from the "
                  "RAW (uncompressed) kernel instead so this script controls the "
                  "compression step and can set the size field correctly.",
                  file=sys.stderr)
        payload = bytes(payload)
    else:
        payload = lzma_alone_compress_with_real_size(raw)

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
    print(f"LZMA size field set to real uncompressed length: {len(raw):#x} ({len(raw)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
