#!/usr/bin/env python3
"""Compare baseline and round-trip renders state by state.

Usage: compare.py <baseline_dir> <roundtrip_dir>
Reads <state>.ppm from both, prints the differing-pixel count per state
(a pixel differs if any RGB channel differs), and writes side-by-side PNG
evidence plus a diff heat PNG per state into the round-trip dir's sibling
"diff" folder (pass --diffdir). Exit status 0 iff every state matches.
"""
import sys
from pathlib import Path
from PIL import Image, ImageChops

STATES = ["idle_open", "thinking", "mid_blink", "sleepy_shut",
          "speaking_talk", "speaking_o", "happy", "wide_listening"]


def load_ppm(path):
    with open(path, "rb") as f:
        data = f.read()
    # Header: whitespace-separated tokens P6 <w> <h> <maxval>, then one
    # whitespace byte, then the binary payload.
    parts = data.split(b"\n", 1)
    tokens = parts[0].split()
    assert tokens[0] == b"P6" and len(tokens) == 4, path
    w, h = int(tokens[1]), int(tokens[2])
    return Image.frombytes("RGB", (w, h), parts[1][: w * h * 3])


def main():
    base_dir, rt_dir = Path(sys.argv[1]), Path(sys.argv[2])
    diffdir = None
    if "--diffdir" in sys.argv:
        diffdir = Path(sys.argv[sys.argv.index("--diffdir") + 1])
        diffdir.mkdir(parents=True, exist_ok=True)
    total = 0
    ok = True
    for name in STATES:
        a = load_ppm(base_dir / f"{name}.ppm")
        b = load_ppm(rt_dir / f"{name}.ppm")
        diff = ImageChops.difference(a, b).convert("L")
        n = sum(1 for px in diff.getdata() if px != 0)
        total += n
        if n:
            ok = False
        print(f"{name}: {n} differing pixels")
        if diffdir is not None:
            combo = Image.new("RGB", (a.width * 2 + 8, a.height), (255, 0, 255))
            combo.paste(a, (0, 0))
            combo.paste(b, (a.width + 8, 0))
            combo.save(diffdir / f"{name}.png")
            heat = diff.point(lambda v: 255 if v else 0)
            heat.save(diffdir / f"{name}_diff.png")
    print(f"TOTAL: {total}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
