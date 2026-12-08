#!/usr/bin/env python3
"""Extract the starter art templates from the current renderer.

Inputs:
  - the extractor dump (base_idx.bin / part.bin) produced by verify/extract.c
    running the UNMODIFIED muse_pixel.c at the rest pose, arms off-canvas;
  - the C source itself, parsed for the FIXED palette (cross-check against
    tools/palette.py) and for the stamp tables (EYE, SHUT, HAPPY, XS, CHEEK
    and the draw_mouth() S tables).

Outputs:
  - art/base.png, art/eye_open.png, art/eye_happy.png, art/eye_shut.png,
    art/eye_x.png, art/cheek.png, art/mouth_*.png  (the starter templates)
  - tools/template_part.bin   (part geometry the converter inherits)
  - tools/builtin_stamps.py   (fallback stamp data for convert.py)

Colours: '.' in a stamp is transparent; base pixels with part id 0 are
transparent. Every figure pixel of the base must carry a FIXED palette
colour (the composition uses no scheme colours) — asserted here.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import palette as pal
from PIL import Image

W = H = 128

# char -> palette name, per stamp family
EYE_COLORS = {"#": "C_IRIS", "g": "C_IRIS2", "o": "C_SHINE"}
FLAT_COLORS = {"#": "C_IRIS"}
CHEEK_COLORS = {"#": "C_BLUSH"}
MOUTH_COLORS = {"#": "C_MOUTH", "o": "C_TONGUE"}


def parse_fixed(src):
    out = {}
    for name, hexv in re.findall(r"\[(\w+)\] = (0x[0-9a-fA-F]+),", src):
        if name.startswith("C_"):
            out[name] = int(hexv, 16)
    return out


def parse_named_table(src, name):
    m = re.search(r"static const char \*const " + name + r"\[\] = \{(.*?)\};",
                  src, re.S)
    assert m, f"table {name} not found"
    return re.findall(r'"([^"]*)"', m.group(1))


def parse_mouth_table(src, case):
    m = re.search(r"case " + case + r": \{(.*?)break;", src, re.S)
    assert m, f"case {case} not found"
    t = re.search(r"static const char \*const S\[\] = \{(.*?)\};", m.group(1), re.S)
    assert t, f"S table in {case} not found"
    return re.findall(r'"([^"]*)"', t.group(1))


def stamp_png(rows, colors, path):
    h = len(rows)
    w = max(len(r) for r in rows)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fixed = pal.FIXED
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            rgb = fixed[colors[ch]]
            img.putpixel((x, y), ((rgb >> 16) & 0xFF, (rgb >> 8) & 0xFF,
                                  rgb & 0xFF, 255))
    img.save(path)
    print(f"  {path.name}: {w}x{h}")


def main():
    root = Path(__file__).resolve().parent.parent
    dump_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "verify/build/extract"
    src_path = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "verify/original/muse_pixel.c"
    src = src_path.read_text()

    # Cross-check the mirrored palette against the source of truth.
    parsed = parse_fixed(src)
    for name, h in pal.FIXED.items():
        assert parsed.get(name) == h, f"FIXED mismatch {name}: source {parsed.get(name):#x} != palette.py {h:#x}"
    print("palette cross-check: OK")

    idx = (dump_dir / "base_idx.bin").read_bytes()
    part = (dump_dir / "part.bin").read_bytes()
    assert len(idx) == W * H and len(part) == W * H

    eff = pal.effective_palette()
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    used = {}
    for i in range(W * H):
        if part[i] == 0:
            continue
        c = idx[i]
        name = pal.NAMES[c]
        assert name in pal.FIXED, f"figure pixel uses non-fixed colour {name}"
        r, g, b = eff[c]
        img.putpixel((i % W, i // W), (r, g, b, 255))
        used[name] = used.get(name, 0) + 1
    art = root / "art"
    img.save(art / "base.png")
    n_fig = sum(1 for p in part if p != 0)
    print(f"  base.png: {W}x{H}, figure pixels {n_fig}, colours {sorted(used)}")

    (root / "tools/template_part.bin").write_bytes(part)
    print("  template_part.bin written")

    tables = {
        "EYE": parse_named_table(src, "EYE"),
        "SHUT": parse_named_table(src, "SHUT"),
        "HAPPY": parse_named_table(src, "HAPPY"),
        "XS": parse_named_table(src, "XS"),
        "CHEEK": parse_named_table(src, "CHEEK"),
        "M_SMILE": parse_mouth_table(src, "MOUTH_SMILE"),
        "M_O": parse_mouth_table(src, "MOUTH_O"),
        "M_HMM": parse_mouth_table(src, "MOUTH_HMM"),
        "M_GRIN": parse_mouth_table(src, "MOUTH_GRIN"),
        "M_FLAT": parse_mouth_table(src, "MOUTH_FLAT"),
        "M_TINY": parse_mouth_table(src, "MOUTH_TINY"),
    }
    stamp_png(tables["EYE"], EYE_COLORS, art / "eye_open.png")
    stamp_png(tables["SHUT"], EYE_COLORS, art / "eye_shut.png")
    stamp_png(tables["HAPPY"], FLAT_COLORS, art / "eye_happy.png")
    stamp_png(tables["XS"], FLAT_COLORS, art / "eye_x.png")
    stamp_png(tables["CHEEK"], CHEEK_COLORS, art / "cheek.png")
    stamp_png(tables["M_SMILE"], MOUTH_COLORS, art / "mouth_smile.png")
    stamp_png(tables["M_O"], MOUTH_COLORS, art / "mouth_o.png")
    stamp_png(tables["M_HMM"], MOUTH_COLORS, art / "mouth_hmm.png")
    stamp_png(tables["M_GRIN"], MOUTH_COLORS, art / "mouth_grin.png")
    stamp_png(tables["M_FLAT"], MOUTH_COLORS, art / "mouth_flat.png")
    stamp_png(tables["M_TINY"], MOUTH_COLORS, art / "mouth_tiny.png")

    with open(root / "tools/builtin_stamps.py", "w") as f:
        f.write('"""Built-in stamp tables, extracted verbatim from muse_pixel.c\n'
                '(fork commit 3e2dd9c) by tools/extract_templates.py.\n'
                'convert.py uses these when an optional art PNG is absent.\n"""\n\nTABLES = {\n')
        for name, rows in tables.items():
            f.write(f"    {name!r}: {rows!r},\n")
        f.write("}\n")
    print("  builtin_stamps.py written")


if __name__ == "__main__":
    main()
