# ピクセルアバターエディタ / Pixel Avatar Editor

Muse ガジェットのピクセルアバターのパーツ絵を描くための静的 Web アプリです。
ビルド不要・サーバー不要で、`index.html` をブラウザで開くだけで動きます
（GitHub Pages などの静的ホストでもそのまま動作します。外部通信はしません）。

A static, build-free editor for the Muse gadget pixel avatar parts.
Just open `index.html` in a browser (or serve this folder from any static
host). No server, no network calls.

## パック / Packs

エディタは複数のアートパックに対応します。上部のパック一覧で切り替えます。

- **Tema**（レガシー）: 絵はリポジトリの `art/` に置き、`tools/convert.py`
  が `firmware/muse_pixel_art.h` を生成します。
- **Chibi** と将来のパック: 絵と定義は `packs/<id>/`（pack.json ＋パーツ
  PNG）に置き、`tools/convert.py --pack <id>` が
  `firmware/muse_pixel_art_<id>.h` とアグリゲータを生成します。
- **読み込み**: 「パックを読み込む」で pack.json ＋パーツ PNG 群を選ぶと、
  任意のパック定義をそのまま読み込めます。

パーツの寸法とプレビューのアンカーは、選択中パックの定義（pack.json）から
読みます。コードに寸法を埋め込んでいないので、定義を差し替えれば寸法も
配置も追随します（例: Chibi は目 21×19・全身配置・独自アンカー）。

The editor handles multiple art packs (switch at the top). Part sizes and
preview anchors are read from the active pack's definition (pack.json) —
nothing is hard-coded, so a pack with different stamp sizes or anchors
(e.g. Chibi: 21×19 eyes, full-body placement) just works. "Import pack"
loads any pack.json + part PNGs.

## グリッドとパーツ寸法 / Grid and part sizes

内部グリッドは **128 固定**、ベースは 128×128 です。スタンプ寸法は
パックごとに異なります:

The internal grid is **fixed at 128**; the base is 128×128. Stamp sizes
are per pack:

| パーツ / Part | Tema | Chibi |
|---|---|---|
| eye_open.png | 18×15 | 21×19 |
| mouth_tiny.png | 4×1 | 7×1 |
| mouth_flat.png | 5×1 | 7×1 |
| mouth_smile.png | 5×2 | 7×3 |
| mouth_hmm.png | 5×2 | 7×2 |
| mouth_o.png | 4×4 | 5×4 |
| mouth_grin.png | 7×3 | 9×3 |
| eye_happy.png | 11×3 | 21×6 |
| eye_shut.png | 16×3 | 21×4 |
| eye_x.png | 7×7 | 15×15 |
| cheek.png | 7×4 | 7×4 |

## 丸パネルガイド / Round-panel guide

実機のパネルは **466×466 の円形**です。128 正方形の四隅は表示されず、
背の高い絵は頭頂が円の縁で切れます。エディタでは:

- ベース編集中のキャンバスとプレビューに、**丸ガイド**（紫 = パネルの
  表示限界である内接円、緑 = 安全域の目安リング）を重ねられます
  （「丸ガイド」ボタンで切替）。
- プレビューは **四角 / 丸パネル** を切り替えられます。丸パネル表示は
  466×466 に拡大して円で切り抜いたもので、円外は消灯します。

The real panel is a **466×466 circle**: the corners of the 128 square are
never shown and tall art clips at the top. The editor overlays a panel
guide (purple = inscribed circle, the visible limit; green = safe-area
ring) on the base canvas and preview, and the preview can switch to a
round-panel view (466×466, circularly masked, dark outside).

## 使い方 / How to use

1. パックを選び、上部のパーツ一覧から編集するパーツを選びます（初期状態
   では現在のパックの絵がテンプレートとして読み込まれています）。
2. 色はレンダラーの実効パレット（`tools/palette.py`）が基本です。
   ベースにはカスタム色を追加でき、固定色と合わせて合計 256 色まで
   使えます（書き出し時、`tools/convert.py` が最寄りのレンダラー色へ
   量子化します）。
   スタンプ系パーツは `tools/convert.py` の役割色（目なら `#`=虹彩・`g`=淡緑・
   `o`=反射）のみ使えます。透明は消しゴムか透明スウォッチで置きます。
3. ツール: ペン / 消しゴム（サイズ 1×1–16×16、既定はペン 1・消しゴム 3）/
   塗りつぶし / スポイト、ズーム、グリッド表示
   切替、丸ガイド切替、元に戻す・やり直し、全消し、テンプレートに戻す。
   目（開き）には左右反転表示（ファイルは片目のまま）もあります。
   パックごとに「ビルド枠」（独立した絵のセット）を複数持てます
   （追加・コピー・名前変更・削除）。
4. プレビューは静止ポーズで、選択中パックのアンカー（レンダラーの式で
   算出）に合成した「待機中の顔」の近似です。眉・頬の手続き描画は、
   絵に焼き込んでいるパック（NO_BROWS / NO_BLUSH）では重ねません。
5. 書き出し: パーツごとに PNG、または一括 ZIP 保存できます（下記）。

編集内容はブラウザの localStorage に自動保存されます（端末内のみ、
パック別・枠別）。ベース行の保存形式は Space 版エディタと共通の
拡張コーデック（パレット番号 0–255）です。なお、実運用の編集は
Space 版エディタ（ドット修正（テマ））が正で、こちらは単体で動く版です
（差異の詳細はリポジトリ直下の `EDITOR.md` の 2026-12-11 追補）。

1. Pick a pack, then a part (each pack's current art is preloaded as
   its template).
2. Base colours start from the renderer's effective palette and can be
   extended with custom colours (256 entries in total; export
   quantises them to the nearest renderer colour). Stamp parts use
   only the role colours defined by `tools/convert.py`.
3. Tools: pen / eraser (sizes 1×1–16×16; defaults pen 1, eraser 3) /
   fill / pick, zoom, grid-lines toggle,
   panel-guide toggle, undo/redo, clear, reset-to-template, and a
   flipped view for the open eye. Each pack can hold several local
   build slots (independent art sets: add / duplicate / rename /
   delete).
4. The preview composites the parts at the active pack's anchors
   (renderer formulas, static pose) — an approximation of the idle
   face. Procedural brows/blush are not overlaid for packs that bake
   them into the art (NO_BROWS / NO_BLUSH).
5. Export per-part PNGs or one ZIP (below).

Edits auto-save to the browser's localStorage (on-device only, per pack
and slot). Base rows are stored in the extended codec shared with the
Space editor (palette indices 0–255). Day-to-day editing uses the
Space editor; this is the standalone build (see the 2026-12-11
addendum in the repo-root `EDITOR.md` for the exact differences).

## 格納レイアウト / Storage layout (ZIP)

- Tema: 全パーツ ZIP は `art/` と同じファイル名のフラット構成
  （`art-pngs.zip`）。書き出した PNG を `art/` に置いて push すると、
  GitHub Actions がファームウェアを自動ビルドします。
- その他のパック: ZIP は `pack-<id>.zip` で、中身は `<id>/pack.json` ＋
  `<id>/*.png`（リポジトリの `packs/<id>/` と同じ構成）。
  `tools/convert.py --pack <id>` でパックヘッダを生成できます。
- 単体 PNG のファイル名は格納先のファイル名と同じです。

Tema's all-parts ZIP is flat with the `art/` file names; other packs
export `pack-<id>.zip` containing `<id>/pack.json` + `<id>/*.png`,
mirroring `packs/<id>/` in the repo.

## 検証 / Verification

- Tema: エディタの書き出し（未編集テンプレート）を `tools/convert.py`
  に通すと、コミット済みの `firmware/muse_pixel_art.h` とバイト単位で
  一致します。合成プレビューも改修前エディタと全画素一致です。
- Chibi: エディタの書き出し＋ pack.json を `convert.py --pack chibi`
  に通すと、実機で使われている v2 パックヘッダのデータ（配列・
  スタンプ表・ディスクリプタ）と一致します。丸パネルプレビューの
  キャラ外接矩形は実機レンダー（states2/neutral_round.png）と
  一致することを確認済みです。
- 詳細はリポジトリ直下の `EDITOR.md` を参照してください。

Re-exporting the unmodified Tema templates reproduces the committed
`firmware/muse_pixel_art.h` byte-for-byte, and the Chibi round trip
reproduces the on-device v2 pack header's data exactly. See `EDITOR.md`
in the repo root for the full record.
