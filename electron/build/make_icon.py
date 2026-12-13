"""Render the dashboard's pixel fox as a macOS icon: python3 make_icon.py && iconutil -c icns icon.iconset -o icon.icns"""
import struct
import zlib
from pathlib import Path

FOX = ["..o.....o..", ".oOo...oOo.", ".oOOooOOOo.", ".oOOOOOOOo.", ".oOkOOOkOo.", ".oOOOnOOOo.", "..oOWWWOo..", "...obbbo...", "....bbb...."]
FC = {"o": (0x5d, 0x27, 0x5d), "O": (0xef, 0x7d, 0x57), "k": (0x1a, 0x1c, 0x2c), "n": (0x1a, 0x1c, 0x2c), "W": (0xf4, 0xf4, 0xf4), "b": (0x41, 0xa6, 0xf6)}
BORDER, PANEL = (0x56, 0x6c, 0x86), (0x26, 0x2b, 0x44)


def pixel(u, v):
    """Colour at normalised (u, v), or None outside the rounded square. Hard edges, no smoothing: pixel art."""
    r, m = 0.2, 0.09  # corner radius, margin
    dx = max(m + r - u, u - (1 - m - r), 0); dy = max(m + r - v, v - (1 - m - r), 0)
    if not (m <= u <= 1 - m and m <= v <= 1 - m) or dx * dx + dy * dy > r * r:
        return None
    edge = min(u - m, 1 - m - u, v - m, 1 - m - v)
    if dx * dx + dy * dy > (r - 0.03) ** 2 or edge < 0.03:
        return BORDER
    fx, fy = (u - 0.18) / 0.64 * 11, (v - 0.238) / 0.64 * 11
    if 0 <= fx < 11 and 0 <= fy < 9:
        c = FC.get(FOX[int(fy)][int(fx)])
        if c:
            return c
    return PANEL


def png(size, path):
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            c = pixel((x + .5) / size, (y + .5) / size)
            raw += bytes(c + (255,)) if c else b"\0\0\0\0"
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


d = Path(__file__).parent / "icon.iconset"
for s in (16, 32, 128, 256, 512):
    png(s, d / f"icon_{s}x{s}.png")
    png(s * 2, d / f"icon_{s}x{s}@2x.png")
