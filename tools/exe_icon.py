"""Turn the icon inside a Windows .exe into Android launcher icons (pure stdlib).

usage: python -I tools/exe_icon.py <Game.exe> <apktool-decoded-dir>
       python -I tools/exe_icon.py <Game.exe> --list      # show the icon resources it holds

Writes into <decoded-dir>/res/mipmap-<density>/:
  ic_launcher.png             legacy icon, 48dp
  ic_launcher_foreground.png  adaptive-icon foreground, 108dp canvas with the
                              artwork fitted into the 72dp safe zone (66%)
  ic_launcher_monochrome.png  same shape as an alpha mask (themed icons)
The adaptive background layer and mipmap-anydpi-v26/ic_launcher.xml are left as
they are, so only the artwork changes.  Only existing icon files are replaced.

The exe is only read.  Icons embedded as PNG are used as-is; classic DIB icons
are decoded here (4/8/24/32 bpp with AND mask).
"""
import struct
import sys
import zlib
from pathlib import Path

RT_ICON, RT_GROUP_ICON = 3, 14
DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}
LEGACY_DP, CANVAS_DP, SAFE_DP = 48, 108, 72


# --- PE resources -----------------------------------------------------------------------


def pe_resources(data):
    """Yield (type, id, payload) for every entry of the resource directory."""
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise SystemExit("not a PE file")
    section_count = struct.unpack_from("<H", data, pe + 6)[0]
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    optional = pe + 24
    magic = struct.unpack_from("<H", data, optional)[0]
    directories_at = optional + (96 if magic == 0x10B else 112)
    if struct.unpack_from("<I", data, directories_at - 4)[0] < 3:
        raise SystemExit("no resource directory")
    res_rva, _res_size = struct.unpack_from("<II", data, directories_at + 16)
    section_table = optional + optional_size

    def file_offset(rva):
        for i in range(section_count):
            _name, vsize, va, rsize, raw = struct.unpack_from("<8sIIII", data, section_table + 40 * i)
            if va <= rva < va + max(vsize, rsize):
                return raw + (rva - va)
        raise SystemExit(f"RVA {rva:#x} is not in any section")

    base = file_offset(res_rva)

    def walk(offset, path):
        named, ids = struct.unpack_from("<HH", data, base + offset + 12)
        for i in range(named + ids):
            name, target = struct.unpack_from("<II", data, base + offset + 16 + 8 * i)
            if target & 0x80000000:
                yield from walk(target & 0x7FFFFFFF, path + [name & 0x7FFFFFFF])
            else:
                rva, size = struct.unpack_from("<II", data, base + target)
                start = file_offset(rva)
                yield path, name & 0x7FFFFFFF, data[start:start + size]

    for path, _language, payload in walk(0, []):
        if len(path) == 2:  # (resource type, resource id); the leaf entry is only the language
            yield path[0], path[1], payload


def largest_icon(data):
    """(width, height, RGBA rows top-down) of the biggest icon of the largest group."""
    resources = list(pe_resources(data))
    groups = [p for kind, _id, p in resources if kind == RT_GROUP_ICON]
    if not groups:
        raise SystemExit("the exe has no icon group")
    icons = {_id: p for kind, _id, p in resources if kind == RT_ICON}
    group = max(groups, key=len)
    _reserved, _type, count = struct.unpack_from("<HHH", group, 0)
    candidates = []
    for i in range(count):
        width, height, _colors, _reserved, _planes, _bpp, _size, icon_id = struct.unpack_from("<BBBBHHIH", group, 6 + 14 * i)
        if icon_id in icons:
            candidates.append(((width or 256) * (height or 256), icons[icon_id]))
        else:
            print(f"warning: icon #{icon_id} ({width}x{height}) referenced by the group is missing", file=sys.stderr)
    if not candidates:
        raise SystemExit("icon group references icons that are not in the exe")
    return decode_dib(max(candidates, key=lambda c: c[0])[1])


def decode_dib(blob):
    """Icon bitmap (PNG-compressed or classic DIB) -> (width, height, RGBA rows top-down)."""
    if blob[:8] == b"\x89PNG\r\n\x1a\n":
        return decode_png(blob)
    _size, width, height2, _planes, bpp, _compression = struct.unpack_from("<IiiHHI", blob, 0)
    height = height2 // 2
    colors = struct.unpack_from("<I", blob, 32)[0] or (1 << bpp if bpp <= 8 else 0)
    palette = [blob[40 + 4 * i: 43 + 4 * i] for i in range(colors)]
    row, and_row = ((width * bpp + 31) // 32) * 4, ((width + 31) // 32) * 4
    xor_at, and_at = 40 + 4 * colors, 40 + 4 * colors + ((width * bpp + 31) // 32) * 4 * height
    rows = []
    for y in range(height):
        src, line = height - 1 - y, bytearray()  # bottom-up
        for x in range(width):
            at = xor_at + src * row
            if bpp == 32:
                b, g, r, a = blob[at + 4 * x: at + 4 * x + 4]
            elif bpp == 24:
                b, g, r = blob[at + 3 * x: at + 3 * x + 3]
                a = 255
            elif bpp == 8:
                b, g, r = palette[blob[at + x]][:3]
                a = 255
            elif bpp == 4:
                b, g, r = palette[blob[at + x // 2] >> (4 * (1 - x % 2)) & 0xF][:3]
                a = 255
            else:
                raise SystemExit(f"unsupported icon depth {bpp} bpp")
            masked = blob[and_at + src * and_row + x // 8] >> (7 - x % 8) & 1
            line += bytes((r, g, b, 0 if masked and bpp != 32 else a))
        rows.append(bytes(line))
    return width, height, rows


def png_chunks(blob):
    """(type, payload) for each chunk of a PNG file."""
    pos = 8
    while pos + 12 <= len(blob):
        (length,), kind = struct.unpack_from(">I", blob, pos), blob[pos + 4: pos + 8]
        yield kind, blob[pos + 8: pos + 8 + length]
        pos += 12 + length


def decode_png(blob):
    """Minimal RGB/RGBA 8-bit non-interlaced PNG reader (for PNG-compressed icons)."""
    header = next((payload for kind, payload in png_chunks(blob) if kind == b"IHDR"), None)
    if header is None:
        raise SystemExit("unexpected PNG layout")
    width, height, depth, color, _comp, _filt, interlace = struct.unpack(">IIBBBBB", header)
    if depth != 8 or color not in (2, 6) or interlace:
        raise SystemExit(f"unsupported PNG icon (depth {depth}, colour type {color})")
    bpp = 4 if color == 6 else 3
    raw = zlib.decompress(b"".join(payload for kind, payload in png_chunks(blob) if kind == b"IDAT"))
    stride, previous, rows = width * bpp, bytes(width * bpp), []
    for y in range(height):
        kind = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1: (y + 1) * (stride + 1)])
        for x in range(stride):
            left = line[x - bpp] if x >= bpp else 0
            up = previous[x]
            corner = previous[x - bpp] if x >= bpp else 0
            if kind == 1:
                line[x] = (line[x] + left) & 255
            elif kind == 2:
                line[x] = (line[x] + up) & 255
            elif kind == 3:
                line[x] = (line[x] + (left + up) // 2) & 255
            elif kind == 4:
                p = left + up - corner
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - corner)
                line[x] = (line[x] + (left if pa <= pb and pa <= pc else up if pb <= pc else corner)) & 255
        previous = bytes(line)
        rows.append(bytes(v for x in range(0, stride, 3) for v in line[x:x + 3] + b"\xff") if bpp == 3 else bytes(line))
    return width, height, rows


# --- pixel plumbing ---------------------------------------------------------------------


def resample(image, new_width, new_height):
    """Two-pass linear resample of premultiplied RGBA; transparent pixels do not bleed."""
    width, height, rows = image
    pm = [[tuple(c * a // 255 for c in (r, g, b)) + (a,)
           for r, g, b, a in zip(row[0::4], row[1::4], row[2::4], row[3::4])] for row in rows]

    def weights(length, new_length):
        """For every output index: [(source index, weight)] - a triangle kernel one pixel wide."""
        scale, support = new_length / length, max(1.0, length / new_length)
        for i in range(new_length):
            center = (i + 0.5) / scale - 0.5
            yield [(m, 1.0 - abs(m - center) / support)
                   for m in range(max(0, int(center - support)), min(length, int(center + support) + 1))
                   if abs(m - center) < support]

    def mix(weighted):
        total = sum(w for _, w in weighted)
        return tuple(int(round(sum(p[k] * w for p, w in weighted) / total)) for k in range(4)) if total else (0,) * 4

    horizontal = [[mix([(row[m], w) for m, w in column]) for column in weights(width, new_width)] for row in pm]
    out = [[mix([(horizontal[m][x], w) for m, w in span]) for x in range(new_width)] for span in weights(height, new_height)]
    return new_width, new_height, [bytes(v for r, g, b, a in row for v in (r * 255 // a if a else 0, g * 255 // a if a else 0, b * 255 // a if a else 0, a)) for row in out]


def fit(image, box):
    """Scale `image` to fit inside a box×box square, keeping its aspect ratio."""
    width, height, _ = image
    ratio = box / max(width, height)
    return resample(image, max(1, round(width * ratio)), max(1, round(height * ratio)))


def place(image, canvas):
    """Centre `image` on a transparent canvas×canvas square."""
    width, height, rows = image
    top, left = (canvas - height) // 2, (canvas - width) // 2
    blank, pad = bytes(canvas * 4), bytes(left * 4)
    padded = [pad + row + bytes((canvas - left - width) * 4) for row in rows]
    return canvas, canvas, [blank] * top + padded + [blank] * (canvas - top - height)


def silhouette(image):
    """Same alpha, flat white: what Android's themed-icon layer needs."""
    width, height, rows = image
    return width, height, [bytes(v for a in row[3::4] for v in (255, 255, 255, a)) for row in rows]


def encode_png(image):
    width, height, rows = image

    def chunk(kind, payload):
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + row for row in rows), 9))
            + chunk(b"IEND", b""))


# --- main --------------------------------------------------------------------------------


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if len(args) != 2:
        sys.exit(__doc__)

    # The exe named on the command line is only ever read.
    exe = Path(args[0]).resolve()
    if not exe.is_file():
        sys.exit(f"not a file: {args[0]}")
    data = exe.read_bytes()

    if args[1] == "--list":  # diagnose: what icons does this exe carry?
        for kind, entry_id, payload in pe_resources(data):
            print(f"type={kind} id={entry_id} size={len(payload)}")
        return

    root = Path(args[1]).resolve()
    if not root.is_dir():
        sys.exit(f"not a directory: {args[1]}")
    art = largest_icon(data)
    print(f"exe icon: {art[0]}x{art[1]}")
    outputs = []
    for density, factor in DENSITIES.items():
        canvas, safe = round(CANVAS_DP * factor), round(SAFE_DP * factor)
        folder = Path("res") / f"mipmap-{density}"
        outputs += [
            (folder / "ic_launcher.png", fit(art, round(LEGACY_DP * factor))),
            (folder / "ic_launcher_foreground.png", place(fit(art, safe), canvas)),
            (folder / "ic_launcher_monochrome.png", silhouette(place(fit(art, safe), canvas))),
        ]
    for rel, image in outputs:
        target = (root / rel).resolve()
        if not target.is_relative_to(root):
            sys.exit(f"refusing to write outside the decoded directory: {rel}")
        if not target.is_file():
            sys.exit(f"expected an existing launcher icon to replace: {rel}")
        target.write_bytes(encode_png(image))
        print(f"wrote {rel}  {image[0]}x{image[1]}")


main()
