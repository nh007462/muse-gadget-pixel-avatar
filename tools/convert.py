#!/usr/bin/env python3
"""Convert the art PNGs into firmware/muse_pixel_art.h.

  base.png        -> ART_BASE (palette indices) + ART_PART (part ids)
  eye_open.png    -> ART_EYE, and ART_EYEW derived from it (see below)
  eye_happy.png   -> ART_HAPPY   (optional; built-in stamp when absent)
  eye_shut.png    -> ART_SHUT    (optional; built-in when absent)
  eye_x.png       -> ART_XS      (optional; built-in when absent)
  cheek.png       -> ART_CHEEK   (optional; built-in when absent)
  mouth_*.png     -> ART_M_*     (required, one per mouth shape)

Base quantisation: nearest effective-palette colour (tools/palette.py);
ties go to the higher index (C_WHITE over C_SHINE, both #ffffff). Part ids
are inherited from tools/template_part.bin (the current renderer's own
geometry): a painted pixel over a template figure pixel takes that part id,
a painted pixel elsewhere is generic figure (2 = M_HAIR value), a
transparent pixel is 0 (nothing). Only part 0 vs M_BODY vs other matters to
the patched renderer (arm seams), so redrawing colours never breaks it.

EYEW derivation (the wide eye is the open eye with a taller iris): copy the
row above the first 'g' row in front of it, and insert after the first 'g'
row a copy of it whose first green run is extended one pixel to the left.
On the current art this reproduces the built-in EYEW exactly (15 -> 17 rows).

Deterministic: same inputs give a byte-identical header.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import palette as pal
from PIL import Image

W = H = 128
MAX_STAMP_DIST2 = 60 * 60   # a stamp pixel must sit near its role colour

# stamp spec: (art file, header name, size, {char: palette name}, required)
EYE_COLORS = {"#": "C_IRIS", "g": "C_IRIS2", "o": "C_SHINE"}
STAMPS = [
    ("eye_happy.png", "HAPPY", (11, 3), {"#": "C_IRIS"}, False),
    ("eye_shut.png", "SHUT", (16, 3), EYE_COLORS, False),
    ("eye_x.png", "XS", (7, 7), {"#": "C_IRIS"}, False),
    ("cheek.png", "CHEEK", (7, 4), {"#": "C_BLUSH"}, False),
    ("mouth_smile.png", "M_SMILE", (5, 2), {"#": "C_MOUTH"}, True),
    ("mouth_o.png", "M_O", (4, 4), {"#": "C_MOUTH", "o": "C_TONGUE"}, True),
    ("mouth_hmm.png", "M_HMM", (5, 2), {"#": "C_MOUTH"}, True),
    ("mouth_grin.png", "M_GRIN", (7, 3), {"#": "C_MOUTH", "o": "C_TONGUE"}, True),
    ("mouth_flat.png", "M_FLAT", (5, 1), {"#": "C_MOUTH"}, True),
    ("mouth_tiny.png", "M_TINY", (4, 1), {"#": "C_MOUTH"}, True),
]


def fail(msg):
    print(f"convert: error: {msg}", file=sys.stderr)
    sys.exit(1)


def quantize_base(img, template_part):
    if img.size != (W, H):
        fail(f"base.png must be {W}x{H}, got {img.size[0]}x{img.size[1]}")
    eff = pal.effective_palette()
    base = bytearray(W * H)
    part = bytearray(W * H)
    img = img.convert("RGBA")
    for y in range(H):
        for x in range(W):
            i = y * W + x
            r, g, b, a = img.getpixel((x, y))
            if a < 128:
                continue
            best, bestd = 0, None
            for idx, (pr, pg, pb) in enumerate(eff):
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if bestd is None or d < bestd or (d == bestd and idx > best):
                    best, bestd = idx, d
            base[i] = best
            tp = template_part[i]
            part[i] = tp if tp != 0 else 2   # 2 = M_HAIR: generic figure
    return bytes(base), bytes(part)


def stamp_rows(img, name, size, colors):
    if img.size != size:
        fail(f"{name} must be {size[0]}x{size[1]}, got {img.size[0]}x{img.size[1]}")
    img = img.convert("RGBA")
    targets = {ch: pal.effective_palette()[pal.IDX[cname]]
               for ch, cname in colors.items()}
    rows = []
    for y in range(size[1]):
        row = ""
        for x in range(size[0]):
            r, g, b, a = img.getpixel((x, y))
            if a < 128:
                row += "."
                continue
            best, bestd = None, None
            for ch, (pr, pg, pb) in targets.items():
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if bestd is None or d < bestd:
                    best, bestd = ch, d
            if bestd > MAX_STAMP_DIST2:
                fail(f"{name} pixel ({x},{y}) colour #{r:02x}{g:02x}{b:02x} "
                     f"is not near any role colour {sorted(colors.values())}")
            row += best
        rows.append(row)
    return rows


def derive_wide(rows):
    g0 = next(i for i, r in enumerate(rows) if "g" in r)
    out = rows[:g0] + [rows[g0 - 1]] + rows[g0:]
    first = out[g0 + 1]
    j = first.index("g")
    if j > 0 and first[j - 1] == "#":
        first = first[:j - 1] + "g" + first[j:]
    out = out[:g0 + 2] + [first] + out[g0 + 2:]
    return out


def c_bytes(name, data):
    lines = [f"static const uint8_t {name}[{len(data)}] = {{"]
    for i in range(0, len(data), 16):
        lines.append("    " + ",".join(str(v) for v in data[i:i + 16]) + ",")
    lines.append("};")
    return "\n".join(lines)


def c_stamp(name, rows):
    body = ",\n    ".join(f'"{r}"' for r in rows)
    return (f"static const char *const ART_{name}[] = {{\n    {body}\n}};\n"
            f"#define ART_{name}_N {len(rows)}")


def main():
    root = Path(__file__).resolve().parent.parent
    art = root / "art"
    out_path = root / "firmware" / "muse_pixel_art.h"
    if len(sys.argv) > 1:
        out_path = Path(sys.argv[1])

    import builtin_stamps
    template_part = (root / "tools/template_part.bin").read_bytes()
    if len(template_part) != W * H:
        fail("tools/template_part.bin has the wrong size")

    base_png = art / "base.png"
    if not base_png.exists():
        fail("art/base.png is required")
    base, part = quantize_base(Image.open(base_png), template_part)

    eye_png = art / "eye_open.png"
    if not eye_png.exists():
        fail("art/eye_open.png is required")
    eye = stamp_rows(Image.open(eye_png), "eye_open.png", (18, 15), EYE_COLORS)
    eyew = derive_wide(eye)
    if len(eyew) != 17:
        fail(f"derived wide eye has {len(eyew)} rows, expected 17")

    tables = {"EYE": eye, "EYEW": eyew}
    for fname, tname, size, colors, required in STAMPS:
        p = art / fname
        if p.exists():
            tables[tname] = stamp_rows(Image.open(p), fname, size, colors)
        elif required:
            fail(f"art/{fname} is required")
        else:
            tables[tname] = builtin_stamps.TABLES[tname]
            print(f"convert: {fname} absent, using the built-in stamp")

    parts = [
        "/* Generated by tools/convert.py from the art PNG files - do not edit by hand. */",
        "#pragma once",
        "",
        "#include <stdint.h>",
        "",
        c_bytes("ART_BASE", base),
        "",
        c_bytes("ART_PART", part),
        "",
    ]
    for tname in ["EYE", "EYEW", "SHUT", "HAPPY", "XS", "CHEEK",
                  "M_SMILE", "M_O", "M_HMM", "M_GRIN", "M_FLAT", "M_TINY"]:
        parts.append(c_stamp(tname, tables[tname]))
        parts.append("")
    out_path.write_text("\n".join(parts))
    print(f"convert: wrote {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
