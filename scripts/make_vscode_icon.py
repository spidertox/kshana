#!/usr/bin/env python3
"""Render vscode-kshana/icon.png (512x512 gold clock logo).

The marketplace icon is a binary PNG, so it is not part of the
UTF-8 snapshot pushed to GitHub; generate it before packaging the
extension:  python3 scripts/make_vscode_icon.py
Geometry and colours match logo.svg (clock ring, 12 ticks, hands
at 8 and 4 forming the ^ sigil, gold gradient on deep black-brown).
Pure stdlib (zlib/struct PNG writer, signed-distance anti-aliasing).
"""
import math
import struct
import zlib
from pathlib import Path

S = 512
BG = (20, 14, 4)
STOPS = [(0.0, (245, 158, 11)), (0.55, (251, 191, 36)),
         (1.0, (253, 230, 138))]
TICKS = [((256, 104), (256, 124)), ((332, 124), (322, 142)),
         ((388, 180), (370, 190)), ((408, 256), (388, 256)),
         ((388, 332), (370, 322)), ((332, 388), (322, 370)),
         ((256, 408), (256, 388)), ((180, 388), (190, 370)),
         ((124, 332), (142, 322)), ((104, 256), (124, 256)),
         ((124, 180), (142, 190)), ((180, 124), (190, 142))]
HANDS = [((146, 320), (256, 256)), ((256, 256), (366, 320))]


def seg_dist(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy)
                     / (dx * dx + dy * dy)))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy)


def gold(x, y):
    t = (x + (S - y)) / (2 * S)
    for i in range(len(STOPS) - 1):
        if STOPS[i][0] <= t <= STOPS[i + 1][0]:
            f = (t - STOPS[i][0]) / (STOPS[i + 1][0] - STOPS[i][0])
            return tuple(int(STOPS[i][1][j]
                             + f * (STOPS[i + 1][1][j] - STOPS[i][1][j]))
                         for j in range(3))
    return STOPS[-1][1]


def cover(d):
    """Anti-aliased coverage for signed distance d (inside < 0)."""
    return max(0.0, min(1.0, 0.5 - d))


def pixel(x, y):
    px, py = x + 0.5, y + 0.5
    # rounded-rect background (rx=112), transparent outside
    qx = max(abs(px - 256) - (256 - 112), 0.0)
    qy = max(abs(py - 256) - (256 - 112), 0.0)
    bg_a = cover(math.hypot(qx, qy) - 112)
    if bg_a <= 0:
        return (0, 0, 0, 0)
    # gold shapes: ring, ticks, hands (min signed distance)
    d = abs(math.hypot(px - 256, py - 256) - 176) - 15
    for a, b in TICKS:
        d = min(d, seg_dist(px, py, a, b) - 5.5)
    for a, b in HANDS:
        d = min(d, seg_dist(px, py, a, b) - 19)
    g_a = cover(d)
    col = gold(px, py)
    # centre dot (solid #FBBF24) over the gradient
    dot_a = cover(math.hypot(px - 256, py - 256) - 20)
    if dot_a > 0:
        col = tuple(int(col[j] + dot_a * ((251, 191, 36)[j] - col[j]))
                    for j in range(3))
        g_a = max(g_a, dot_a)
    rgb = tuple(int(BG[j] + g_a * (col[j] - BG[j])) for j in range(3))
    return rgb + (int(bg_a * 255),)


def chunk(kind, data):
    body = kind + data
    return (struct.pack(">I", len(data)) + body
            + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))


def main():
    raw = bytearray()
    for y in range(S):
        raw.append(0)
        for x in range(S):
            raw += bytes(pixel(x, y))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", S, S, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    out = Path(__file__).resolve().parent.parent / "vscode-kshana" / "icon.png"
    out.write_bytes(png)
    print(f"wrote {out} ({len(png)} bytes)")


if __name__ == "__main__":
    main()
