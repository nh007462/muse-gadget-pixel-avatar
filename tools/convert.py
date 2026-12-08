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
import json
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
    if len(sys.argv) > 1 and sys.argv[1] == "--pack":
        if len(sys.argv) < 3:
            fail("usage: convert.py --pack <id>")
        pack_main(sys.argv[2])
        return
    legacy_main()


def legacy_main():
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


# ---------------------------------------------------------------------------
# Pack mode (multi-art): convert.py --pack <id>
#
# Reads packs/<id>/pack.json + part PNGs and writes
# firmware/muse_pixel_art_<id>.h (prefixed tables + a full
# muse_pixel_artpack_t descriptor), then regenerates the aggregator
# firmware/muse_pixel_artpacks.h (legacy header + every pack in packs/).
# The generation rules mirror the device-side pack production
# (gadget-chibi-preview make_header2.py): quantise with the pack's
# exclusion set, force the eye/mouth footprints skin-clean, build the
# part map from colour families, derive EYEW, transcribe the descriptor
# from pack.json verbatim. Geometry lives in pack.json only.
# ---------------------------------------------------------------------------

PACK_STAMPS = [  # (part id, table name, role colours, required)
    ("eye_happy", "HAPPY", {"#": "C_IRIS"}, False),
    ("eye_shut", "SHUT", EYE_COLORS, False),
    ("eye_x", "XS", {"#": "C_IRIS"}, False),
    ("cheek", "CHEEK", {"#": "C_BLUSH"}, False),
    ("mouth_smile", "M_SMILE", {"#": "C_MOUTH"}, True),
    ("mouth_o", "M_O", {"#": "C_MOUTH", "o": "C_TONGUE"}, True),
    ("mouth_hmm", "M_HMM", {"#": "C_MOUTH"}, True),
    ("mouth_grin", "M_GRIN", {"#": "C_MOUTH", "o": "C_TONGUE"}, True),
    ("mouth_flat", "M_FLAT", {"#": "C_MOUTH"}, True),
    ("mouth_tiny", "M_TINY", {"#": "C_MOUTH"}, True),
]
PACK_FILES = {
    "eye_open": "eye_open.png", "eye_happy": "eye_happy.png",
    "eye_shut": "eye_shut.png", "eye_x": "eye_x.png", "cheek": "cheek.png",
    "mouth_smile": "mouth_smile.png", "mouth_o": "mouth_o.png",
    "mouth_hmm": "mouth_hmm.png", "mouth_grin": "mouth_grin.png",
    "mouth_flat": "mouth_flat.png", "mouth_tiny": "mouth_tiny.png",
}
M_NONE, M_BODY, M_HAIR, M_FACE = 0, 1, 2, 3


def pack_quantize_base(img, pdef):
    """base.png -> (base, part) for a pack. Transparent = background
    (base C_BG, part M_NONE); opaque pixels quantise to the effective
    palette minus the pack's exclusion set (ties to the higher index)."""
    if img.size != (W, H):
        fail(f"base.png must be {W}x{H}, got {img.size[0]}x{img.size[1]}")
    cfg = pdef.get("base", {})
    excluded = set(cfg.get("quantize_exclude", []))
    eff = pal.effective_palette()
    img = img.convert("RGBA")
    base = bytearray(W * H)
    is_bg = bytearray(W * H)
    for y in range(H):
        for x in range(W):
            i = y * W + x
            r, g, b, a = img.getpixel((x, y))
            if a < 128:
                is_bg[i] = 1
                continue
            best, bestd = 0, None
            for j, (pr, pg, pb) in enumerate(eff):
                if j in excluded:
                    continue
                d = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
                if bestd is None or d < bestd or (d == bestd and j > best):
                    best, bestd = j, d
            base[i] = best
    # socket cleanup: no hair/iris-family colour inside the footprints
    clean = cfg.get("socket_clean")
    if clean:
        from_set = {pal.IDX[n] for n in clean["from"]}
        to = pal.IDX[clean["to"]]
        for (x0, y0, x1, y1) in clean["boxes"]:
            for y in range(max(0, y0), min(H, y1 + 1)):
                for x in range(max(0, x0), min(W, x1 + 1)):
                    i = y * W + x
                    if base[i] in from_set:
                        base[i] = to
            for y in range(max(0, y0), min(H, y1 + 1)):
                for x in range(max(0, x0), min(W, x1 + 1)):
                    if base[y * W + x] in from_set:
                        fail(f"socket_clean: footprint ({x},{y}) still "
                             f"holds a hair/iris colour after cleaning")
    if cfg.get("part_mode", "geo") != "geo":
        fail(f"unsupported part_mode {cfg.get('part_mode')!r}")
    hair = {pal.IDX[n] for n in ("C_OUT", "C_OUT2", "C_BD", "C_BM",
                                 "C_BL", "C_BH", "C_BROW")}
    skin = {pal.IDX[n] for n in ("C_SKIND", "C_SKIN", "C_BLUSH")}
    outline = {pal.IDX[n] for n in ("C_IRIS", "C_SHADOW")}
    part = bytearray(W * H)
    for y in range(H):
        for x in range(W):
            i = y * W + x
            c = base[i]
            if is_bg[i]:
                part[i] = M_NONE
            elif c in hair:
                part[i] = M_HAIR
            elif c in skin:
                part[i] = M_FACE if y < 90 else M_BODY
            elif c in outline:
                part[i] = 0xFF
            else:
                part[i] = M_BODY
    prio = [M_FACE, M_HAIR, M_BODY]
    for y in range(H):
        for x in range(W):
            i = y * W + x
            if part[i] != 0xFF:
                continue
            cnt = {}
            for ny in (y - 1, y, y + 1):
                for nx in (x - 1, x, x + 1):
                    if 0 <= nx < W and 0 <= ny < H:
                        v = part[ny * W + nx]
                        if v != 0xFF:
                            cnt[v] = cnt.get(v, 0) + 1
            part[i] = (max(prio, key=lambda p: (cnt.get(p, 0),
                                                -prio.index(p)))
                       if cnt else M_BODY)
    return bytes(base), bytes(part)


def pack_stamp(name, rows, prefix):
    body = ",\n    ".join(f'"{r}"' for r in rows)
    return (f"static const char *const {prefix}_{name}[] = {{\n    {body}\n}};\n"
            f"#define {prefix}_{name}_N {len(rows)}")


def pack_descriptor(pdef):
    d = pdef["descriptor"]
    p = pdef["prefix"]
    lines = [
        f"static const muse_pixel_artpack_t MUSE_ART_{p} = {{",
        f'    .name = "{pdef["name"]}",',
        f"    .base = {p}_BASE, .part = {p}_PART,",
        f"    .eye = {p}_EYE, .eye_n = {p}_EYE_N, .eyew = {p}_EYEW, .eyew_n = {p}_EYEW_N,",
        f"    .shut = {p}_SHUT, .shut_n = {p}_SHUT_N, .happy = {p}_HAPPY, .happy_n = {p}_HAPPY_N,",
        f"    .xs = {p}_XS, .xs_n = {p}_XS_N, .cheek = {p}_CHEEK, .cheek_n = {p}_CHEEK_N,",
        f"    .cheek_w = {d['cheek_w']},",
        f"    .m_smile = {p}_M_SMILE, .m_smile_n = {p}_M_SMILE_N,",
        f"    .m_o = {p}_M_O, .m_o_n = {p}_M_O_N,",
        f"    .m_hmm = {p}_M_HMM, .m_hmm_n = {p}_M_HMM_N,",
        f"    .m_grin = {p}_M_GRIN, .m_grin_n = {p}_M_GRIN_N,",
        f"    .m_flat = {p}_M_FLAT, .m_flat_n = {p}_M_FLAT_N,",
        f"    .m_tiny = {p}_M_TINY, .m_tiny_n = {p}_M_TINY_N,",
        f"    .eye_x0_l = {d['eye_x0_l']}, .eye_x0_r = {d['eye_x0_r']}, "
        f".eye_top_n = {d['eye_top_n']}, .eye_top_w = {d['eye_top_w']}, "
        f".eye_band = {d['eye_band']},",
        f"    .happy_dx = {d['happy_dx']}, .happy_dy = {d['happy_dy']}, "
        f".xs_dx = {d['xs_dx']}, .xs_dy = {d['xs_dy']},",
        f"    .shut_dx_l = {d['shut_dx_l']}, .shut_dx_r = {d['shut_dx_r']}, "
        f".shut_dy = {d['shut_dy']},",
        f"    .m_smile_dx = {d['m_smile_dx']}, .m_smile_dy = {d['m_smile_dy']}, "
        f".m_o_dx = {d['m_o_dx']}, .m_o_dy = {d['m_o_dy']},",
        f"    .m_hmm_dx = {d['m_hmm_dx']}, .m_hmm_dy = {d['m_hmm_dy']}, "
        f".m_grin_dx = {d['m_grin_dx']}, .m_grin_dy = {d['m_grin_dy']},",
        f"    .m_flat_dx = {d['m_flat_dx']}, .m_flat_dy = {d['m_flat_dy']}, "
        f".m_tiny_dx = {d['m_tiny_dx']}, .m_tiny_dy = {d['m_tiny_dy']},",
    ]
    if "flags" in d:
        flags = " | ".join("MUSE_PACK_F_" + f for f in d["flags"]) or "0"
        lines.append(f"    .flags = {flags},")
    if "fig_h" in d:
        lines += [
            f"    .fig_h = {d['fig_h']}, .foot = {d['foot']}, .fig_a = {d['fig_a']},",
            f"    .eye_dx = {d['eye_dx']}, .eye_dy = {d['eye_dy']}, "
            f".mouth_dx = {d['mouth_dx']}, .mouth_dy = {d['mouth_dy']},",
            f"    .brow_dy = {d['brow_dy']}, .blush_dx = {d['blush_dx']}, "
            f".blush_dy = {d['blush_dy']},",
            f"    .eye_iris_l = {d['eye_iris_l']}, .eye_iris_r = {d['eye_iris_r']},",
        ]
    lines.append("};")
    return "\n".join(lines)


def write_aggregator(root):
    packs = []
    pdir = root / "packs"
    if pdir.is_dir():
        for child in sorted(pdir.iterdir()):
            pj = child / "pack.json"
            if pj.is_file():
                packs.append(json.loads(pj.read_text()))
    inc = ['#include "muse_pixel_art.h"']
    for pk in packs:
        inc.append(f'#include "muse_pixel_art_{pk["id"]}.h"')
    names = ", ".join(f'&MUSE_ART_{pk["prefix"]}' for pk in packs)
    text = f"""/* muse_pixel_artpacks.h - the art packs compiled into this build.
 *
 * Generated by tools/convert.py (pack mode) - do not edit by hand.
 * The aggregator: it includes the pack headers and lists their
 * descriptors in MUSE_ARTPACKS[], in picker order. The renderer
 * (muse_pixel.c) includes this file when it sits next to it and then
 * prefers the list over the legacy single-pack form; with neither file
 * present the renderer is the Built-in avatar alone.
 *
 * This build carries the legacy Tema art (muse_pixel_art.h, described
 * here as MUSE_ART_LEGACY) plus every pack under packs/ in this
 * repository, in id order. (The SDK-side verification-only test pack
 * is not product art and is not generated here.)
 */
#pragma once

{chr(10).join(inc)}

/* The generated header's set as a pack. The name is the header's
 * ART_PACK_NAME when it carries one, else "Tema". Geometry comes from
 * the header's ART_* constants on geometry headers, else the authored
 * 128-grid literals. (The renderer keeps the same descriptor as
 * s_legacy_pack for builds without this aggregator.) */
#ifdef MUSE_PIXEL_ART_GEOMETRY
#define LG(v, lit) (v)
#else
#define LG(v, lit) (lit)
#endif
#ifdef ART_PACK_NAME
#define MUSE_ART_LEGACY_NAME ART_PACK_NAME
#else
#define MUSE_ART_LEGACY_NAME "Tema"
#endif
static const muse_pixel_artpack_t MUSE_ART_LEGACY = {{
    .name = MUSE_ART_LEGACY_NAME,
    .base = ART_BASE, .part = ART_PART,
    .eye = ART_EYE, .eye_n = ART_EYE_N, .eyew = ART_EYEW, .eyew_n = ART_EYEW_N,
    .shut = ART_SHUT, .shut_n = ART_SHUT_N, .happy = ART_HAPPY, .happy_n = ART_HAPPY_N,
    .xs = ART_XS, .xs_n = ART_XS_N, .cheek = ART_CHEEK, .cheek_n = ART_CHEEK_N,
#ifdef ART_HAS_SPIRAL
    .spiral = {{ ART_SPIRAL_0, ART_SPIRAL_1, ART_SPIRAL_2, ART_SPIRAL_3 }},
    .spiral_n = ART_SPIRAL_N,
#endif
    .cheek_w = LG(ART_CHEEK_W, 7),
    .m_smile = ART_M_SMILE, .m_smile_n = ART_M_SMILE_N,
    .m_o = ART_M_O, .m_o_n = ART_M_O_N,
    .m_hmm = ART_M_HMM, .m_hmm_n = ART_M_HMM_N,
    .m_grin = ART_M_GRIN, .m_grin_n = ART_M_GRIN_N,
    .m_flat = ART_M_FLAT, .m_flat_n = ART_M_FLAT_N,
    .m_tiny = ART_M_TINY, .m_tiny_n = ART_M_TINY_N,
    .eye_x0_l = LG(ART_EYE_X0_L, 10), .eye_x0_r = LG(ART_EYE_X0_R, 7),
    .eye_top_n = LG(ART_EYE_TOP_N, 8), .eye_top_w = LG(ART_EYE_TOP_W, 9),
    .eye_band = LG(ART_EYE_BAND, 5),
    .happy_dx = LG(ART_HAPPY_DX, 5), .happy_dy = LG(ART_HAPPY_DY, 1),
    .xs_dx = LG(ART_XS_DX, 3), .xs_dy = LG(ART_XS_DY, 3),
#ifdef ART_HAS_SPIRAL
    .spiral_dx = LG(ART_SPIRAL_DX, 9), .spiral_dy = LG(ART_SPIRAL_DY, 7),
#endif
    .shut_dx_l = LG(ART_SHUT_DX_L, 8), .shut_dx_r = LG(ART_SHUT_DX_R, 7),
    .shut_dy = LG(ART_SHUT_DY, 1),
    .m_smile_dx = LG(ART_M_SMILE_DX, 2), .m_smile_dy = LG(ART_M_SMILE_DY, 1),
    .m_o_dx = LG(ART_M_O_DX, 2), .m_o_dy = LG(ART_M_O_DY, 1),
    .m_hmm_dx = LG(ART_M_HMM_DX, 2), .m_hmm_dy = LG(ART_M_HMM_DY, 1),
    .m_grin_dx = LG(ART_M_GRIN_DX, 3), .m_grin_dy = LG(ART_M_GRIN_DY, 1),
    .m_flat_dx = LG(ART_M_FLAT_DX, 2), .m_flat_dy = LG(ART_M_FLAT_DY, 0),
    .m_tiny_dx = LG(ART_M_TINY_DX, 2), .m_tiny_dy = LG(ART_M_TINY_DY, 0),
}};
#undef LG

static const muse_pixel_artpack_t *const MUSE_ARTPACKS[] = {{
    &MUSE_ART_LEGACY,{(" " + names + ",") if names else ""}
}};
#define MUSE_ARTPACKS_COUNT ((int)(sizeof(MUSE_ARTPACKS) / sizeof(MUSE_ARTPACKS[0])))
"""
    out = root / "firmware" / "muse_pixel_artpacks.h"
    out.write_text(text)
    print(f"convert: wrote {out} ({out.stat().st_size} bytes)")


def pack_main(pack_id):
    root = Path(__file__).resolve().parent.parent
    pdir = root / "packs" / pack_id
    pj = pdir / "pack.json"
    if not pj.is_file():
        fail(f"packs/{pack_id}/pack.json not found")
    pdef = json.loads(pj.read_text())
    if pdef.get("id") != pack_id:
        fail(f"pack.json id {pdef.get('id')!r} != {pack_id!r}")
    prefix = pdef["prefix"]
    sizes = pdef["stamps"]
    geo = "GEO" in pdef["descriptor"].get("flags", [])

    base_png = pdir / "base.png"
    if not base_png.exists():
        fail(f"packs/{pack_id}/base.png is required")
    base, part = pack_quantize_base(Image.open(base_png), pdef)

    def load_stamp(pid, tname, colors, required):
        spec = sizes[pid]
        size = (spec["w"], spec["h"])
        path = pdir / PACK_FILES[pid]
        if path.exists():
            return stamp_rows(Image.open(path), PACK_FILES[pid], size, colors)
        if required:
            fail(f"packs/{pack_id}/{PACK_FILES[pid]} is required")
        if geo:
            fail(f"packs/{pack_id}/{PACK_FILES[pid]} is required for a "
                 f"GEO pack (built-in stamps are legacy-sized)")
        import builtin_stamps
        print(f"convert: {PACK_FILES[pid]} absent, using the built-in stamp")
        return builtin_stamps.TABLES[tname]

    eye_path = pdir / PACK_FILES["eye_open"]
    if not eye_path.exists():
        fail(f"packs/{pack_id}/eye_open.png is required")
    espec = sizes["eye_open"]
    eye = stamp_rows(Image.open(eye_path), "eye_open.png",
                     (espec["w"], espec["h"]), EYE_COLORS)
    eyew = derive_wide(eye)
    if len(eyew) != len(eye) + 2:
        fail(f"derived wide eye has {len(eyew)} rows, expected {len(eye) + 2}")

    tables = {"EYE": eye, "EYEW": eyew}
    for pid, tname, colors, required in PACK_STAMPS:
        tables[tname] = load_stamp(pid, tname, colors, required)

    parts = [
        f"/* muse_pixel_art_{pack_id}.h - the \"{pdef['name']}\" art pack.",
        " *",
        f" * Generated by tools/convert.py --pack {pack_id} from packs/{pack_id}/",
        " * (pack.json + part PNGs) - do not edit by hand. The descriptor",
        " * below is transcribed from pack.json; geometry lives there, not",
        " * in this file.",
        " */",
        "#pragma once",
        "",
        c_bytes(f"{prefix}_BASE", base),
        "",
        c_bytes(f"{prefix}_PART", part),
        "",
    ]
    for tname in ["EYE", "EYEW", "SHUT", "HAPPY", "XS", "CHEEK",
                  "M_SMILE", "M_O", "M_HMM", "M_GRIN", "M_FLAT", "M_TINY"]:
        parts.append(pack_stamp(tname, tables[tname], prefix))
        parts.append("")
    parts.append(pack_descriptor(pdef))
    parts.append("")
    out_path = root / "firmware" / f"muse_pixel_art_{pack_id}.h"
    out_path.write_text("\n".join(parts))
    print(f"convert: wrote {out_path} ({out_path.stat().st_size} bytes)")
    write_aggregator(root)


if __name__ == "__main__":
    main()
