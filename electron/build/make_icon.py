"""Render dashboard/logo.png (32x32 pixel art) as a macOS icon: python3 make_icon.py && iconutil -c icns icon.iconset -o icon.icns"""
import struct
import zlib
from pathlib import Path

LOGO = Path(__file__).resolve().parents[2] / "dashboard" / "logo.png"


def read_png(path):
    d = open(path, 'rb').read(); p = 8; idat = b''
    while p < len(d):
        n, t = struct.unpack('>I4s', d[p:p+8]); c = d[p+8:p+8+n]; p += 12 + n
        if t == b'IHDR': w, h, bd, ct = struct.unpack('>IIBB', c[:10]); assert bd == 8 and ct == 6
        if t == b'IDAT': idat += c
    raw = zlib.decompress(idat); bpp = 4; stride = w * bpp; rows = []; prev = bytearray(stride); i = 0
    for y in range(h):
        f = raw[i]; line = bytearray(raw[i+1:i+1+stride]); i += 1 + stride
        for x in range(stride):
            a = line[x-bpp] if x >= bpp else 0; b = prev[x]; c = prev[x-bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2*c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line)); prev = line
    return w, h, [[tuple(r[x*4:x*4+4]) for x in range(w)] for r in rows]


W, H, LPX = read_png(LOGO)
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
    fx, fy = (u - 0.18) / 0.64 * W, (v - 0.18) / 0.64 * H  # logo fills 64% of the icon, centred
    if 0 <= fx < W and 0 <= fy < H and LPX[int(fy)][int(fx)][3] > 0:
        return LPX[int(fy)][int(fx)][:3]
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
