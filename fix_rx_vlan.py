#!/usr/bin/env python3
import sys

def main():
    if len(sys.argv) != 2:
        print("Usage: fix_rx_vlan.py <econet_qdma.c>")
        sys.exit(1)

    file_path = sys.argv[1]
    with open(file_path, 'r') as f:
        content = f.read()

    marker = 'napi_gro_receive(&q->napi, skb);'
    if marker not in content:
        print(f"ERROR: marker '{marker}' not found in {file_path}")
        sys.exit(1)

    # Already patched?
    if 'is_erx_untag(&desc.msg.erx)' in content:
        print("RX VLAN tag code already present – skipping.")
        return

    lines = content.splitlines(keepends=True)
    new_lines = []
    inserted = False
    for line in lines:
        if marker in line and not inserted:
            indent = line[:len(line) - len(line.lstrip())]
            block = (
                f"{indent}if (is_erx_untag(&desc.msg.erx))\n"
                f"{indent}\t__vlan_hwaccel_put_tag(skb, htons(ETH_P_8021Q),\n"
                f"{indent}\t\t\t       get_erx_tci(&desc.msg.erx));\n"
            )
            new_lines.append(block)
            inserted = True
        new_lines.append(line)

    if not inserted:
        print("ERROR: failed to insert RX VLAN tag block")
        sys.exit(1)

    with open(file_path, 'w') as f:
        f.writelines(new_lines)
    print(f"Successfully patched {file_path}")

if __name__ == '__main__':
    main()
