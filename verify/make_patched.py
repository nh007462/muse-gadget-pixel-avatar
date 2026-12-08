#!/usr/bin/env python3
"""Produce firmware/muse_pixel.c from verify/original/muse_pixel.c.

The patch is deliberately minimal and delimited (marker: PIXEL-ART PATCH):
  1. an include block for the generated art header (optional, __has_include);
  2. draw_avatar_art(): the base composition sampled from the art bitmap
     (the polygon composition's replacement), arms and the outline pass
     carried over unchanged in behaviour;
  3. a delegation at the head of draw_avatar();
  4. stamp table *declarations* in draw_eye / draw_blush / draw_mouth point
     at the ART_* tables when the header is present. Every logic line —
     lid/lash handling, mirroring, mouth selection — stays byte-identical.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / "verify/original/muse_pixel.c").read_text()

INCLUDE_BLOCK = '''
/* ==== PIXEL-ART PATCH: optional generated art (tools/convert.py) ====
 * When muse_pixel_art.h sits next to this file, the base composition and
 * the eye / mouth / cheek stamps come from the art PNGs instead of the
 * built-in polygons and tables. All state logic is unchanged; without the
 * header this file renders exactly as before. */
#if defined(__has_include) && __has_include("muse_pixel_art.h")
#include "muse_pixel_art.h"
#define MUSE_PIXEL_HAVE_ART 1
#endif
'''
anchor = '#include "muse_speaking.h"\n'
assert src.count(anchor) == 1
src = src.replace(anchor, anchor + INCLUDE_BLOCK, 1)

ART_FN = '''
/* ==== PIXEL-ART PATCH: bitmap base composition ====
 * The polygons' replacement: ART_PART / ART_BASE hold the figure in rest
 * pose grid coordinates (centre 64, soles 112, unit scale). Sampling runs
 * through the closed-form inverse of avatar_xf, so the bitmap breathes,
 * leans and bobs with the same deformation the polygons had; at the rest
 * pose the inverse is the identity. The arms and the outline pass below
 * are behaviour-identical to draw_avatar()'s: the outline is a function
 * of the mask only, so re-running it over the art mask (arms included)
 * reproduces the outline baked into the bitmap and adds the arm seams. */
#ifdef MUSE_PIXEL_HAVE_ART
static void art_sample_pos(const avatar_t *j, int x, int y, int *col, int *row)
{
    float z = (y + 0.5f + j->hop - j->foot) / j->sy + FIG_H;   /* dy + (bob/sy) * w(dy) */
    float bs = j->bob / j->sy;
    float dy;
    if (z >= FIG_H) {
        dy = z;                    /* w = 0 below the soles */
    } else if (z <= bs) {
        dy = z - bs;               /* w = 1 above the crown */
    } else {
        dy = (z - bs) / (1.0f - bs / FIG_H);
    }
    float w = clampf((FIG_H - dy) / FIG_H, 0, 1);
    float dx = (x + 0.5f - j->cx - j->lean * w) / j->sx;
    *col = (int)floorf(64.0f + dx);
    *row = (int)floorf(14.0f + dy);
}

static void draw_avatar_art(const avatar_t *j, const limb_t arms[2])
{
    memset(s_mask, 0, sizeof(s_mask));

    limb_q_t arm_q[2];
    for (int i = 0; i < 2; i++) {
        limb_setup(&arms[i], ARM_RX, ARM_RY, &arm_q[i]);
    }
    /* Only rows/columns that can hold the figure are sampled. */
    int x0 = (int)(j->cx - j->a - 6), x1 = (int)(j->cx + j->a + 6);
    int y0 = (int)(j->top - 3), y1 = (int)(j->foot - j->hop + 3);
    for (int i = 0; i < 2; i++) {
        int lx = (int)(arms[i].x - 11), rx = (int)(arms[i].x + 11);
        int ty = (int)(arms[i].y - 11), by = (int)(arms[i].y + 11);
        if (lx < x0) x0 = lx;
        if (rx > x1) x1 = rx;
        if (ty < y0) y0 = ty;
        if (by > y1) y1 = by;
    }
    x0 = x0 < 0 ? 0 : x0;
    y0 = y0 < 0 ? 0 : y0;
    x1 = x1 >= W ? W - 1 : x1;
    y1 = y1 >= H ? H - 1 : y1;

    for (int y = y0; y <= y1; y++) {
        for (int x = x0; x <= x1; x++) {
            int col, row;
            art_sample_pos(j, x, y, &col, &row);
            if ((unsigned)col >= (unsigned)W || (unsigned)row >= (unsigned)H) {
                continue;
            }
            uint8_t part = ART_PART[row * W + col];
            if (part == M_NONE) {
                continue;
            }
            s_mask[y * W + x] = part;
            px(x, y, ART_BASE[row * W + col]);
        }
    }

    /* Arms sit in front of everything: jacket sleeves (as draw_avatar). */
    for (int y = y0; y <= y1; y++) {
        int32_t fy = y * ONE + ONE / 2;
        for (int x = x0; x <= x1; x++) {
            int32_t fx = x * ONE + ONE / 2;
            int32_t lx, ly;
            for (int a = 0; a < 2; a++) {
                if (in_limb(&arm_q[a], fx, fy, &lx, &ly)) {
                    s_mask[y * W + x] = M_ARM;
                    /* The +v end of the ellipse is the hand: a jacket sleeve,
                     * a cuff, and a round skin-coloured tip like the plush. */
                    uint8_t c;
                    if (ly > QF(0.46f)) {
                        c = (a ? lx : -lx) > QF(0.35f) ? C_SKIND : C_SKIN;
                    } else if (ly > QF(0.28f)) {
                        c = C_COATD;
                    } else {
                        int32_t nx = ((lx * QF(0.85f)) >> Q) + (a ? QF(0.25f) : -QF(0.25f));
                        c = coat(nx, (ly * QF(0.8f)) >> Q, x, y);
                    }
                    px(x, y, c);
                    break;
                }
            }
        }
    }

    /* Hard outline on the silhouette, and seams where parts overlap:
     * the same pass as draw_avatar(). */
    static const int8_t N4[4][2] = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } };
    for (int y = y0 > 0 ? y0 - 1 : 0; y <= y1 && y < H; y++) {
        for (int x = x0 > 0 ? x0 - 1 : 0; x <= x1 && x < W; x++) {
            uint8_t m = s_mask[y * W + x];
            if (m == M_NONE) {
                continue;
            }
            for (int k = 0; k < 4; k++) {
                uint8_t n = get_mask(x + N4[k][0], y + N4[k][1]);
                if (n == m) {
                    continue;
                }
                if (n == M_NONE) {
                    px(x, y, C_OUT);
                    break;
                }
                if (m == M_ARM && n == M_BODY) {
                    px(x, y, C_COATD);   /* a sleeve over the jacket: a soft seam */
                    break;
                }
                /* Every edge of the hair gets the same dark line: against the
                 * body, the face, and where a front lock crosses the back hair. */
                if (m == M_ARM || ((m == M_HAIR || m == M_BACK) && n == M_BODY) ||
                    (m == M_HAIR && (n == M_FACE || n == M_BACK))) {
                    px(x, y, C_OUT);
                    break;
                }
                if (m == M_FACE && n == M_BODY) {
                    px(x, y, C_SKIND);   /* the soft line under the chin */
                    break;
                }
            }
        }
    }
}
#endif
/* ==== /PIXEL-ART PATCH ==== */

'''
anchor = "static void draw_avatar(const avatar_t *j, const limb_t arms[2])\n{"
assert src.count(anchor) == 1
src = src.replace(anchor, ART_FN + anchor + """
#ifdef MUSE_PIXEL_HAVE_ART
    /* PIXEL-ART PATCH: the base composition comes from the art bitmap. */
    draw_avatar_art(j, arms);
    return;
#endif""", 1)


def swap_decl(decl, art_name, indent="        "):
    global src
    assert src.count(decl) == 1, f"decl not unique: {decl[:60]}"
    var = decl.split("const ")[-1].split("[")[0].strip()  # HAPPY / XS / S ...
    repl = (f"#ifdef MUSE_PIXEL_HAVE_ART\n"
            f"{indent}const char *const *{var} = {art_name};\n"
            f"#else\n"
            f"{decl}\n"
            f"#endif")
    src = src.replace(decl, repl, 1)


swap_decl('        static const char *const HAPPY[] = { "...#####...", ".##.....##.", "##.......##" };', "ART_HAPPY")
swap_decl('        static const char *const XS[] = { "#.....#", ".#...#.", "..#.#..", "...#...", "..#.#..", ".#...#.", "#.....#" };', "ART_XS")
swap_decl('        static const char *const SHUT[] = { "#...............", ".############...", "...#########...." };', "ART_SHUT")
swap_decl('    static const char *const CHEEK[] = { ".#####.", "#######", "#######", ".#####." };', "ART_CHEEK", indent="    ")
swap_decl('        static const char *const S[] = { "#...#", ".###." };', "ART_M_SMILE")
swap_decl('        static const char *const S[] = { ".##.", "#oo#", "#oo#", ".##." };', "ART_M_O")
swap_decl('        static const char *const S[] = { "...##", "###.." };', "ART_M_HMM")
swap_decl('        static const char *const S[] = { "#######", ".##o##.", "..###.." };', "ART_M_GRIN")
swap_decl('        static const char *const S[] = { "#####" };', "ART_M_FLAT")
swap_decl('        static const char *const S[] = { "####" };', "ART_M_TINY")

# EYE / EYEW: wrap the two tables, keep the rows line, swap the n line.
m = re.search(r"(    static const char \*const EYE\[\] = \{.*?\n    \};\n)"
              r"(    static const char \*const EYEW\[\] = \{.*?\n    \};\n)"
              r"(    const char \*const \*rows = style == EYES_WIDE \? EYEW : EYE;\n)"
              r"(    int n = style == EYES_WIDE \? 17 : 15;\n)", src, re.S)
assert m, "EYE/EYEW block not found"
eye_t, eyew_t, rows_line, n_line = m.groups()
repl = ("#ifdef MUSE_PIXEL_HAVE_ART\n"
        "    const char *const *EYE = ART_EYE;\n"
        "    const char *const *EYEW = ART_EYEW;\n"
        "#else\n"
        + eye_t + eyew_t +
        "#endif\n"
        + rows_line +
        "#ifdef MUSE_PIXEL_HAVE_ART\n"
        "    int n = style == EYES_WIDE ? ART_EYEW_N : ART_EYE_N;\n"
        "#else\n"
        + n_line +
        "#endif\n")
src = src.replace(m.group(0), repl, 1)

out = ROOT / "firmware/muse_pixel.c"
out.write_text(src)
print(f"wrote {out} ({len(src)} bytes, original {len((ROOT / 'verify/original/muse_pixel.c').read_text())})")
