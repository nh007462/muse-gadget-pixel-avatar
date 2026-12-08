# 検証レポート — ラウンドトリップ画素一致チェック

仕様: DESIGN.md §5。方法: lash-fix のホストハーネス方式（`muse_pixel.c` を直接
include して内部関数を叩き、決定的な静止ポーズフレームを 640×640 RGB で描く）。

## 条件

- ポーズ: 静止（中心 x=64、足元 y=112、等倍 sx=sy=1、lean/bob/hop=0）、視線ゼロ、
  腕は IDLE 静止位置。顔の描画は `muse_pixel_render()` の呼び出し列を複製し、
  アニメーション項（瞬きイージング・呼吸・発話リズム）だけを固定値に置いた。
- ベースライン: 無変更の現行 `muse_pixel.c`（push スナップショット、LASHFIX 状態、
  SHA-256 `7b6a6be1…`、`verify/original/` にバイトコピーを保存）。
- ラウンドトリップ: `art/` のテンプレート PNG（現行アートから抽出）→
  `tools/convert.py` → `firmware/muse_pixel_art.h` → パッチ版 `firmware/muse_pixel.c`。
- ハーネス用グルー: `verify/inc/muse_pixel.h` に `muse_pose_t.singing` を追加
  （PC ビルドツリー側ヘッダには存在するフィールド。push スナップショットの
  ヘッダが古いため。ハーネスは `muse_pixel_render()` を呼ばないので描画には無影響）。

## 結果（2026-12-08）

| 状態 | 差分画素数（640×640） |
|---|---|
| idle_open（目 openness=1.0、口 TINY） | **0** |
| thinking（openness=0.85、口 HMM） | **0** |
| mid_blink（openness=0.5） | **0** |
| sleepy_shut（openness=0.15、SHUT 経路） | **0** |
| speaking_talk（口 TALK、open=0.3） | **0** |
| speaking_o（口 O） | **0** |
| happy（^^目 + 口 GRIN、頬 0.9） | **0** |
| wide_listening（EYES_WIDE ※導出、口 O） | **0** |
| **合計** | **0** |

- 導出 EYEW（eye_open.png からの自動導出）が原物の EYEW と一致することも
  wide_listening の 0 差分で確認できた。
- フォールバック確認: 生成ヘッダ無しでパッチ版をビルドした場合も全状態 0 差分
  （`#else` 側＝従来描画が無傷）。
- 変換器の決定性: 2回実行で生成ヘッダがバイト一致。
- 中間検査: 生成ヘッダの ART_BASE / ART_PART は抽出器のダンプ
  （base_idx.bin / part.bin）とバイト一致。
- パッチの純粋性: `diff` で現行→パッチ版は **削除 0 行 / 追加 200 行**。
  元の行は全て残っており、追加は区切られたパッチブロックと宣言差し替えのみ。

## 証跡画像

- `renders/baseline/<state>.png` — ベースライン
- `renders/roundtrip/<state>.png` — ラウンドトリップ
- `renders/diff/<state>.png` — 左右並置（左=ベースライン、右=ラウンドトリップ）
- `renders/diff/<state>_diff.png` — 差分ヒート（全て真っ黒 = 差分なし）

## 再現手順

```sh
cd verify
mkdir -p build/base build/extract build/rt
cp original/muse_pixel.c build/base/renderer.c
cp original/muse_pixel.c build/extract/renderer.c
gcc -O2 -Wall -I inc -I build/base    -o build/base/states    states.c  -lm
gcc -O2 -Wall -I inc -I build/extract -o build/extract/extract extract.c -lm
./build/base/states build/base_frames
./build/extract/extract build/extract
cd .. && python3 tools/extract_templates.py && python3 tools/convert.py
cd verify
cp ../firmware/muse_pixel.c ../firmware/muse_pixel_art.h build/rt/
mv build/rt/muse_pixel.c build/rt/renderer.c
gcc -O2 -Wall -I inc -I build/rt -o build/rt/states states.c -lm
./build/rt/states build/rt_frames
python3 compare.py build/base_frames build/rt_frames --diffdir renders/diff
```

## 限界（正直な留保）

- 検証はホスト上の静止ポーズ決定的フレームのみ。呼吸・傾き・ボブ等の変形下では
  ビットマップサンプリング（最近傍）とポリゴン再ラスタライズで原理的に
  1画素級の差が出うる（静止ポーズで恒等になることは本チェックで担保）。
  実機での目視確認はフラッシュ判断時に行うこと。
- CI（ESP-IDF ビルド）の完走はこの環境では実行できない。初回実行で調整が
  要る可能性がある（README §既知の制限を参照）。
