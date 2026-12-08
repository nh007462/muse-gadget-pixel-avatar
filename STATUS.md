# 作業記録 — muse-gadget-pixel-avatar

方針: 仕様（DESIGN.md）を先に書き、検証チェックを先に作って失敗を記録してから実装する。
完了条件は「動く」ではなく「仕様由来チェックが緑＋証跡」。

## チェック定義（DESIGN.md §5）

- `verify/` のホストハーネスで8状態（idle_open / thinking / mid_blink / sleepy_shut /
  speaking_talk / speaking_o / happy / wide_listening）を描く。
- ベースライン = 無変更の現行 `muse_pixel.c`（push スナップショット、LASHFIX 状態）。
- ラウンドトリップ = テンプレート PNG → 変換器 → 生成ヘッダ → パッチ版で同条件描画。
- 合格: 全状態で差分画素数 0（640×640 RGB 出力比較）。

## 記録

### 2026-12-08 チェック先行（実装前）— 失敗を確認

- ベースライン側ハーネスは構築済み（後述）。
- ラウンドトリップ側は、変換器・生成ヘッダ・パッチ版 `muse_pixel.c` がまだ存在しないため
  **ビルド不可 = チェック失敗**。これが実装前の正しい状態。

### 2026-12-08 ハーネス構築と失敗の実測

- `verify/states.c`（8状態の決定的フレーム描画）+ `verify/extract.c`（テンプレート抽出）を構築。
- ハーネス用ヘッダのグルー: push スナップショットの `muse_pixel.h` には歌唱機能パッケージが
  読む `muse_pose_t.singing` が無い（PC ビルドツリー側のヘッダにはある）。`verify/inc/` の
  コピーに同フィールドを足してコンパイルを通した（ハーネスは `muse_pixel_render()` を
  呼ばないためコンパイル専用のグルー。ファイル内に明記）。
- ベースライン: 8状態すべての PPM 描画に成功（`verify/build/base_frames/`）。
- 抽出: `base_idx.bin` / `part.bin`（各 16,384 B）のダンプに成功。
- ラウンドトリップ側: `firmware/muse_pixel.c` が存在せず `cp` 失敗 → ハーネスビルド不可。
  **チェック失敗を実測として記録**。次はテンプレート抽出 → 変換器 → パッチ版の順に実装する。

### 2026-12-08 実装と検証結果 — チェック緑

- テンプレート抽出（`tools/extract_templates.py` + `verify/extract.c`）:
  現行アートから base（図形 5,352 画素、使用色は固定色14種のみ）・目・口・頬の
  PNG を `art/` に生成。パレット照合（palette.py ↔ C ソースの FIXED）は一致。
- 変換器（`tools/convert.py`）: 生成ヘッダの ART_BASE / ART_PART が抽出ダンプと
  バイト一致。2回実行でバイト一致（決定性OK）。
- パッチ版（`firmware/muse_pixel.c`、`verify/make_patched.py` で生成）:
  現行との diff は **削除0行 / 追加200行**（純粋追加。区切りマーカー付き）。
- **ラウンドトリップ検証: 8状態すべて差分 0 画素**（idle_open / thinking /
  mid_blink / sleepy_shut / speaking_talk / speaking_o / happy / wide_listening）。
  導出 EYEW の一致も wide_listening で確認。証跡は `verify/VERIFICATION.md` と
  `verify/renders/`。
- フォールバック検証: 生成ヘッダ無しのビルドでも全状態 0 差分（従来描画が無傷）。
- CI（`.github/workflows/build.yml`）: YAML 構文検証済み（python yaml parse）。
  ESP-IDF v6.0.3 / s3-gadget プロファイル / フォーク `3e2dd9c` 固定。
  **CI の完走自体はこの環境では実行不可**（初回実行で調整の可能性あり。README に明記）。
- README は日本語（`README.md`）と英語（`README.en.md`）の同一構成・相互リンクで作成。
- 残作業（このリポジトリ外）: GitHub リモート作成と push、初回 CI の確認。
  リモート作成は本作業の範囲外（指示により未実施）。
