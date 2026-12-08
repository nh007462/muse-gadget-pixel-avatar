"""The pixel renderer's palette, mirrored from muse_pixel.c (fork commit
3e2dd9c). Index order is the C enum order; FIXED holds the fixed 0xRRGGBB
colours. Mode-dependent entries (glow ramp, accent, rim, aura, speaker) are
computed with the IDLE scheme and a black background, exactly as
update_palette() computes them, so PNG colours can be matched to indices.

Used by extract_templates.py (which cross-checks FIXED against the C source)
and convert.py (nearest-colour quantisation).
"""

NAMES = [
    "C_BG", "C_OUT", "C_OUT2", "C_BD", "C_BM", "C_BL", "C_BH", "C_RIM",
    "C_SKIND", "C_SKIN", "C_BELT", "C_IRIS", "C_IRIS2", "C_SHINE", "C_BROW",
    "C_BLUSH", "C_MOUTH", "C_TONGUE", "C_G0", "C_G1", "C_G2", "C_G3",
    "C_AURA1", "C_AURA2", "C_SPK", "C_ACC", "C_SHADOW", "C_HEART", "C_WHITE",
    "C_COAT", "C_COATD", "C_DRESS",
]
IDX = {name: i for i, name in enumerate(NAMES)}
COUNT = len(NAMES)

FIXED = {
    "C_BG": 0x000000,
    "C_OUT": 0x16525b,
    "C_OUT2": 0x3e6c70,
    "C_BD": 0x3b6567,
    "C_BM": 0x7b9b9c,
    "C_BL": 0x90afaf,
    "C_BH": 0xa9c4c2,
    "C_SKIND": 0xf4c6ae,
    "C_SKIN": 0xfce2cd,
    "C_BELT": 0x8ccbe6,
    "C_IRIS": 0x221f25,
    "C_IRIS2": 0xd2e394,
    "C_SHINE": 0xffffff,
    "C_BROW": 0x33464a,
    "C_BLUSH": 0xf7b4c0,
    "C_MOUTH": 0xec955a,
    "C_TONGUE": 0xe86a7a,
    "C_SHADOW": 0x16101f,
    "C_HEART": 0xff4f8b,
    "C_WHITE": 0xffffff,
    "C_COAT": 0xded0c0,
    "C_COATD": 0xbcab98,
    "C_DRESS": 0x2f5574,
}

# IDLE scheme (SCHEMES[MUSE_MODE_IDLE]) for the mode-dependent entries.
_IDLE_F = [0xf4e8ff, 0xc7a4ff, 0x9a6bff, 0x5b3fd9]
_IDLE_ACC = 0xa77dff


def _rgb(h):
    return ((h >> 16) & 0xFF, (h >> 8) & 0xFF, h & 0xFF)


def _mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def effective_palette():
    """32 (r, g, b) int tuples: fixed colours verbatim, mode-dependent ones
    computed from the IDLE scheme over a black background (the renderer's
    power-on default), rounded the way to565() rounds (+0.5)."""
    pal = [None] * COUNT
    for name, h in FIXED.items():
        pal[IDX[name]] = _rgb(h)
    acc = _rgb(_IDLE_ACC)
    bg = _rgb(FIXED["C_BG"])
    for i, h in enumerate(_IDLE_F):
        pal[IDX[f"C_G{i}"]] = _rgb(h)
    pal[IDX["C_ACC"]] = acc
    derived = {
        "C_RIM": _mix(_rgb(FIXED["C_BL"]), acc, 0.45),
        "C_AURA1": _mix(bg, acc, 0.16),
        "C_AURA2": _mix(bg, acc, 0.34),
        "C_SPK": _mix(acc, _rgb(FIXED["C_WHITE"]), 0.45),
    }
    for name, rgb in derived.items():
        pal[IDX[name]] = tuple(int(v + 0.5) for v in rgb)
    assert all(c is not None for c in pal)
    return pal
