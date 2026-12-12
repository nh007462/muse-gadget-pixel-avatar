# muse-gadget-pixel-avatar

[日本語 README](README.md)

A repository for **redrawing the base art** of the Muse Gadget's pixel avatar
(Tema) yourself. Draw PNGs in a pixel editor, push them, and GitHub Actions
builds a flashable gadget firmware image (`.bin`) automatically.

Blinking, eyelids and lashes, how far the eyes open when sleepy / thinking /
listening, the speaking mouth, and the per-mode colour schemes — **the motion
system stays exactly as it is**. Only the base picture and the eye / mouth /
cheek shapes change.

## What to draw (the art/ folder)

| File | Size | Required | Contents |
|---|---|---|---|
| `base.png` | 128×128 | yes | The whole figure (hair, face, clothes, outline). Leave the eye and mouth areas skin-coloured or transparent |
| `eye_open.png` | 18×15 | yes | One open eye. The other side is mirrored automatically |
| `mouth_smile.png` | 5×2 | yes | Smiling mouth |
| `mouth_o.png` | 4×4 | yes | "O" mouth (surprise / listening) |
| `mouth_hmm.png` | 5×2 | yes | Sulky mouth (thinking) |
| `mouth_grin.png` | 7×3 | yes | Grin (happy) |
| `mouth_flat.png` | 5×1 | yes | Flat mouth |
| `mouth_tiny.png` | 4×1 | yes | The usual tiny mouth |
| `eye_happy.png` | 11×3 | optional | ^^ eyes. The current art is used when absent |
| `eye_shut.png` | 16×3 | optional | Shut eye. The current art is used when absent |
| `eye_x.png` | 7×7 | optional | >< eyes. The current art is used when absent |
| `cheek.png` | 7×4 | optional | Blush. The current art is used when absent |

The speaking mouth (whose shape follows how open it is) and the blink motion
are code-side systems, so they need no art. Hearts, the "!" mark and the
sleepy "Zzz" also stay code-side. Do not draw the arms either — their pose
depends on the state and the code draws them.

`art/` starts out holding **the current face, extracted as-is**. The easiest
way to begin is to edit that a little at a time.

## Canvas and palette

- The internal grid is **128×128**, blown up to the 466×466 screen.
  Draw `base.png` on this grid directly (standing figure, centre x=64,
  soles at y=112).
- Draw with the palette colours below. At conversion time every colour is
  snapped to the nearest palette colour (quantisation), so off-palette
  colours shift to an approximation. Drawing in exact palette colours is
  error-free.

| Use | Colour |
|---|---|
| Hair (mid) | `#7b9b9c` |
| Hair (dark) / (light) / highlight | `#3b6567` / `#90afaf` / `#a9c4c2` |
| Outline / inner hair lines | `#16525b` / `#3e6c70` |
| Skin / skin shade | `#fce2cd` / `#f4c6ae` |
| Eye (black) / eye (pale green) / shine | `#221f25` / `#d2e394` / `#ffffff` |
| Mouth / tongue | `#ec955a` / `#e86a7a` |
| Blush | `#f7b4c0` |
| Brows, boots | `#33464a` |
| Jacket / its shade | `#ded0c0` / `#bcab98` |
| Navy top / belt chain | `#2f5574` / `#8ccbe6` |
| White (collar etc.) | `#ffffff` |
| Heart | `#ff4f8b` |

- The small eye / mouth / cheek pictures are drawn in "role colours":
  for eyes, black = `#221f25`, pale green = `#d2e394`, shine = white;
  for mouths, `#ec955a` is the mouth colour and `#e86a7a` the tongue.
  Transparent parts mean "draw nothing here".
- Colours close to the mode glow (the IDLE purples `#f4e8ff` `#c7a4ff`
  `#9a6bff` `#5b3fd9`, accent `#a77dff`, …) are treated as special colours
  that change with the mode. For normal drawing, stick to the fixed
  palette above.
- Transparent (no alpha / semi-transparent) means "nothing here". Keep the
  area outside the figure transparent.

## Drawing tips

- **One eye is enough.** The other is mirrored automatically (the shine is
  not mirrored — it sits at the upper right of both eyes, as now).
- Lids closing and lashes travelling with the lid are derived from
  `eye_open.png` automatically. You do not need separate blink or sleepy art.
- The wide listening eye is also generated from `eye_open.png` automatically.
- The picture deforms slightly with breathing and leaning. Keep important
  details a little away from the silhouette edge.
- You may redraw the silhouette in `base.png`. Note that the arm/body seam
  handling is based on the current silhouette, so a very different outline
  can make that one seam look slightly off.

## How the auto-build works

Pushing changes under `art/` (etc.) runs GitHub Actions
(`.github/workflows/build.yml`):

1. Convert job: `tools/convert.py` turns the PNGs into a C header
   (`muse_pixel_art.h`).
2. Build job: checks out the fork `nh007462/muse-gadget-sdk` (branch
   `tema-port`, pinned to commit `2cf01d7`) and overlays this repo's
   `firmware/muse_pixel.c` plus the generated header into
   `esp32/components/muse/avatar/`.
3. Builds with ESP-IDF **v6.0.3** (the `espressif/idf:v6.0.3` container),
   the Waveshare S3 1.75C Muse Gadget profile (esp32s3).
4. The `firmware` artifact (`muse-gadget.bin` and its `.sha256`) becomes
   available for download.

To run it manually, use "Build firmware" → Run workflow on the Actions tab.

## Flashing

The artifact `muse-gadget.bin` is an **app-partition-only** image. Settings
and pairing (NVS) are not erased.

```sh
# On a machine with esptool (adjust the port; it is COM4 on the usual PC):
esptool.py --chip esp32s3 -p COM4 -b 460800 write_flash 0x20000 muse-gadget.bin
```

Check the file against its `.sha256` before flashing. If this does not suit
your setup, writing the same `.bin` to the same address (0x20000, app only)
with the usual PC-side flash script gives the same result.

## Local conversion and verification

```sh
pip install pillow
python3 tools/convert.py        # regenerate firmware/muse_pixel_art.h from art/
python3 tools/convert.py --pack chibi   # packs/chibi/ -> muse_pixel_art_chibi.h + aggregator
```

Additional packs (multi-art) live under `packs/<id>/` as a pack.json
(geometry definition) plus part PNGs (see DESIGN.md §8, in Japanese).
The editor is pack-aware too: it reads sizes and anchors from the pack
definition and shows a round-panel guide/preview so clipping is visible
while drawing.

- Conversion is deterministic (same input → same header, byte for byte).
- The `verify/` host harness checks that swapping the art does not break
  the current face. For the shipped templates, all eight states (idle,
  thinking, mid-blink, sleepy shut, two speaking mouths, happy, listening)
  match the current renderer with **zero differing pixels**
  (see `verify/VERIFICATION.md`, in Japanese).

## Known limitations

- **The production device line is separate from CI.** The device runs the
  fork's `spiral-dizzy` branch (fw `1.0.0+ge07c9001`, round 37), where the
  switchable packs (Tema / TemaOnStage1 / Kotone / Saki) and the
  featureless-base pack format are built. The CI pin (`tema-port`
  `2cf01d7`) is deliberately kept for verifying the legacy Tema path
  (pack registry: DESIGN.md §8.8, in Japanese).
- **Art data is not kept in this repository (since 2026-12-12).** The
  actual data under `art/`, `packs/`, and the generated headers lives
  only in local copies; the repository carries code and documentation
  only. The legacy CI build therefore completes only when the art is
  supplied locally.
- **The first CI run may need adjustments.** The workflow follows the SDK's
  own build recipe, but it could not be run end-to-end from the environment
  where this repo was prepared. If it fails, check the log — it is usually
  a path or sdkconfig difference.
- PC-local tweaks that are **not committed** to the fork's branch (build
  optimisations and the like) are not in the CI output. The CI `.bin` is
  "the recorded branch state + this repo's art".
- If the fork is private, CI needs a PAT in the `SDK_REPO_TOKEN` secret,
  passed to the checkout step (see the comment at the top of the workflow).
- While the figure is mid-deformation (breathing / leaning), bitmap
  sampling can differ by about a pixel. At rest it matches the current
  rendering exactly.

## Repository layout

| Path | Contents |
|---|---|
| `art/` | The PNGs to draw (the legacy Tema pack; kept locally only, not in git) |
| `packs/<id>/` | Additional pack art sources (pack.json + part PNGs; local only, same) |
| `editor/` | The pack-aware pixel editor (static web app). Day-to-day editing uses the Space editor (see EDITOR.md, in Japanese); this is the standalone build |
| `tools/convert.py` | PNG → C header converter (`--pack <id>` for pack mode) |
| `tools/palette.py` | Palette definition (for the converter) |
| `tools/template_part.bin` | Part map for seam handling (extracted from the current renderer; local only) |
| `tools/builtin_stamps.py` | Upstream Built-in stamp data used when an optional PNG is absent |
| `tools/extract_templates.py` | Tool that extracted the templates from the current art (maintenance) |
| `firmware/muse_pixel.c` | The patched renderer (overlaid onto the fork) |
| `firmware/muse_pixel_art.h` | Converter output (generated — do not edit by hand; generated locally only) |
| `firmware/muse_pixel_art_<id>.h` / `muse_pixel_artpacks.h` | Pack converter output (same) |
| `.github/workflows/build.yml` | The auto-build |
| `verify/` | Host verification harness and report |
| `DESIGN.md` / `STATUS.md` | Design spec and work log (internal, Japanese) |
