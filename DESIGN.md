# 設計仕様 — muse-gadget-pixel-avatar

ガジェットのピクセルアバター（てま）の「ベース絵」を、コード内のポリゴン合成から
**自分で描いた PNG** に差し替えられるようにし、PNG を push すると GitHub Actions が
フラッシュ可能なファームウェア `.bin` を自動ビルドするリポジトリ。

- 対象ファームウェア: フォーク `nh007462/muse-gadget-sdk` ブランチ `tema-port`
  コミット `3e2dd9c`（LASHFIX、fw `1.0.0+g3e2dd9c1`）の `muse_pixel.c`（68,312 B）
- レンダラーの内部グリッド: **128×128**（`MUSE_PX_W × MUSE_PX_H`、466×466 画面へ拡大表示）
- 状態駆動の仕組み（瞬き・瞼・まつ毛帯、眠い目/思考時の openness、口形、モード別
  カラースキーム、話者以外の減光）は**一切変更しない**。変えるのは「ベース合成の
  出所」と「目・口・頬スタンプの出所」だけ。

---

## 1. アーキテクチャ

```
art/*.png ──► tools/convert.py ──► firmware/muse_pixel_art.h（生成物）
                                          │
firmware/muse_pixel.c（パッチ済み） ───────┤
                                          ▼
CI: フォークを checkout → avatar/ へ重ねる → ESP-IDF v6.0.3 でビルド → .bin + SHA-256
```

- `firmware/muse_pixel.c` は現行 `muse_pixel.c` の最小パッチ版。
  `__has_include("muse_pixel_art.h")` で生成ヘッダが同梱された時だけ絵柄差し替えが
  有効になり、ヘッダが無ければ従来描画にフォールバックする（元の合成コードは無傷）。
- パッチ箇所はコメントマーカー `PIXEL-ART PATCH` で区切る。

## 2. 絵の入力仕様（art/）

### 2.1 base.png — 必須、1枚

- サイズ: **128×128**（レンダラーのグリッドそのまま）。静止ポーズ
  （中心 x=64、足元 y=112、等倍）で見える姿を描く。
- 色: レンダラーのパレット色（§3）で描く。変換時に最も近いパレット番号へ量子化する。
  固定パレット色で描けば量子化誤差はゼロ。
- 透明（alpha < 128）= 図形なし。目と口の場所は肌色で塗るか透明にしておく
  （目・口・頬・眉は従来通りコード側が状態に応じて描く）。
- 腕は描かない（腕のポーズは状態駆動で、従来通りコード側が描く）。
- ベルト・髪の内側ライン・アウトラインは現行テンプレートでは絵に焼き込まれている。
  自分で描く場合も、輪郭線まで含めて1枚絵として描く。

### 2.2 eye_open.png — 必須、1枚（片目）

- サイズ: **18×15**。左目（画面向かって左）用。右目は既存ロジックが反転して描く
  （ただし光の反射点は反転されず両目とも右上に付く。現行仕様のまま）。
- 色 → スタンプ文字の対応: `#221f25` = `#`（虹彩・まつ毛）、`#d2e394` = `g`（淡緑）、
  `#ffffff` = `o`（反射）、透明 = `.`（描かない）。
- 瞼・まつ毛帯の動き（openness による行スキップ＋帯の移動、LASHFIX 済み）は
  この1枚から既存ロジックが導出する。眠い目・瞬き・思考（0.85）も同じ。
- 広目（EYES_WIDE、聞き取り時）は変換器が自動導出する:
  最初の `g` 行の直前にその上の行を複製し、最初の `g` 行の緑ランを左へ1画素
  拡張した行を後ろに挿す（15行 → 17行。現行アートで原物と一致することを確認済み）。

### 2.3 mouth_*.png — 必須、形ごとに1枚

口形は現行 `draw_mouth()` のスタンプ6種。MOUTH_TALK は開き量から手続き生成
されるため絵は不要（コード側のまま）。

| ファイル | サイズ | 対応する口形 | 色対応 |
|---|---|---|---|
| mouth_smile.png | 5×2 | MOUTH_SMILE | `#ec955a`=`#` |
| mouth_o.png | 4×4 | MOUTH_O | `#ec955a`=`#`、`#e86a7a`=`o`（舌） |
| mouth_hmm.png | 5×2 | MOUTH_HMM | `#ec955a`=`#` |
| mouth_grin.png | 7×3 | MOUTH_GRIN | `#ec955a`=`#`、`#e86a7a`=`o` |
| mouth_flat.png | 5×1 | MOUTH_FLAT | `#ec955a`=`#` |
| mouth_tiny.png | 4×1 | MOUTH_TINY（通常の口） | `#ec955a`=`#` |

### 2.4 任意スタンプ（無ければ内蔵スタンプにフォールバック）

| ファイル | サイズ | 用途 |
|---|---|---|
| eye_happy.png | 11×3 | ^^ 目（喜び・会話の間） |
| eye_shut.png | 16×3 | 閉じ目（openness < 0.3） |
| eye_x.png | 7×7 | >< 目（エラー・めまい） |
| cheek.png | 7×4 | 頬の赤み（`#f7b4c0`=`#`、下地が肌色の所だけディザで乗る） |

フォールバックは変換器が担う: 任意 PNG が無い場合、変換器が現行の内蔵スタンプを
そのままヘッダに埋める。装飾スタンプ（ハート・ビックリ・Zzz）はコード側のまま。

## 3. パレット（量子化先）

パレット番号は現行 enum の順（C_BG=0 … C_DRESS=31、全32色）。
量子化は「実効パレット」への RGB 最近傍:

- 固定色は `FIXED[]` テーブルの 0xRRGGBB をそのまま使う。
- モード依存色（C_G0〜G3, C_ACC, C_RIM, C_AURA1, C_AURA2, C_SPK）は IDLE スキームと
  背景=黒で `update_palette()` の式を再現して実効色を計算する。これらの番号に
  寄せて描くと、モード切替で色が連動して変わる（従来のスキーム再色付けが効く）。
- 同色タイ（C_SHINE と C_WHITE は共に #ffffff）は大きい番号を優先する。
- 話者以外の減光（`s_pal_dim`）はパレット番号に対する処理なので、番号化された
  ベース絵にも従来通り効く。

パートマップ（ART_PART）は変換器が `tools/template_part.bin`（現行レンダラーから
抽出した 128×128 の部位 ID）から幾何を継承する: テンプレートで図形のある画素は
その部位 ID を引き継ぎ、テンプレート外に新規で描いた画素は「図形（体以外）」、
透明画素は「なし」になる。部位 ID は腕と体の継ぎ目（C_COATD シーム）の判定にだけ
使われる。

## 4. ファームウェア側パッチ仕様

`firmware/muse_pixel.c` の変更は以下のみ。それ以外は現行とバイト単位で同一:

1. 先頭に生成ヘッダの取り込みブロック（`__has_include` + `MUSE_PIXEL_HAVE_ART`）。
2. `draw_avatar_art()` の追加（パッチブロック内）:
   - マスクを ART_PART から、ベース色を ART_BASE から、`avatar_xf` の逆変換
     （閉形式）で変形サンプリングして敷く。
   - 腕は現行と同一の楕円シェーディングで上から描く。
   - アウトライン処理は現行コードと同一のものを、マスク全体に対して再実行する
     （アウトラインはマスクのみで決まるため、抽出時に焼かれた結果と一致する）。
   - `draw_avatar()` 本体は `#ifdef` でこちらへ委譲する分岐だけを足し、
     ヘッダ無しでは元の本体がそのまま動く。
3. スタンプ表の差し替え: `draw_eye()`（EYE / EYEW / SHUT / HAPPY / XS）、
   `draw_blush()`（CHEEK）、`draw_mouth()`（6種）の表参照を、ヘッダ有りの時は
   `ART_*` 表に向ける。行スキップ・まつ毛帯・反転・口形選択などのロジックは無変更。

## 5. 検証仕様（合格条件）

ホストハーネス（lash-fix の `still.c` 方式、`muse_pixel.c` を直接 include して
内部関数を叩く）で、静止ポーズ（中心64・足元112・等倍・腕は IDLE 静止位置）・
視線ゼロの決定的フレームを描き、640×640 RGB 出力を比較する。

| # | 状態 | 条件 |
|---|---|---|
| V1 | idle_open | IDLE、目 openness=1.0、口 TINY |
| V2 | thinking | THINKING、openness=0.85、口 HMM、眉は思考配置 |
| V3 | mid_blink | IDLE、openness=0.5 |
| V4 | sleepy_shut | IDLE、openness=0.15（SHUT 経路） |
| V5 | speaking_talk | SPEAKING、口 TALK（open=0.3） |
| V6 | speaking_o | SPEAKING、口 O |
| V7 | happy | IDLE、EYES_HAPPY + 口 GRIN、頬 0.9 |
| V8 | wide_listening | LISTENING、EYES_WIDE、口 O（導出 EYEW の検証を兼ねる） |

- ベースライン: 無変更の現行 `muse_pixel.c`。
- ラウンドトリップ: テンプレート PNG（現行アートから抽出）→ 変換器 → 生成ヘッダ →
  パッチ版 `muse_pixel.c`。
- **合格 = 全状態で差分画素数 0**。差分が出た場合は状態ごとに画素数を正直に記録し、
  場所を特定して報告する（目標は 0、未達を隠さない）。
- 変換器の決定性: 同じ入力からは同じヘッダが出る（バイト一致）。

## 6. CI 仕様

`.github/workflows/build.yml`:

1. このリポジトリと、フォーク `nh007462/muse-gadget-sdk`（ブランチ `tema-port`、
   コミット `3e2dd9c` に固定）を checkout。
2. Python + Pillow で変換器を実行し、生成ヘッダと `firmware/muse_pixel.c` を
   フォークの `esp32/components/muse/avatar/` へ重ねる。
3. `espressif/idf:v6.0.3` コンテナで、ボード `s3-gadget` 相当の overlays
   （`sdkconfig.defaults;devices/sdkconfig.muse;devices/sdkconfig.muse-waveshare-s3-175c;devices/sdkconfig.muse-waveshare-s3-175c-gadget`、
   target esp32s3）で `idf.py build`。
4. `muse-gadget.bin` と SHA-256 を workflow artifact としてアップロード。

注記: CI ビルドの完走はこの作業環境からは実行できない。初回実行で調整が要る
可能性は README と本書に明記する。フォークのブランチにコミットされていない
PC ローカルな sdkconfig 調整（-Os 化など）は CI には乗らない。

## 7. スターターテンプレート

`art/` の初期内容は現行アートの抽出物（そのまま push すれば現行の顔が再現される）。
抽出はホスト抽出器（現行 `muse_pixel.c` を include し、腕を画面外に置いて
`draw_avatar()` を静止ポーズで実行、フレームバッファとマスクをダンプ）で行い、
スタンプ表は C ソースの文字列表をパースして PNG 化する。

## 8. パック形式（multi-art）とエディタのパック対応

実機側は multi-art 系統（フォークの spiral-dizzy / multi-art ブランチ）で
パック切替が入った（パック = `muse_pixel_artpack_t` ディスクリプタ＋
base/part ビットマップ＋スタンプ表、詳細は gadget-chibi-preview/SPEC §1/§6）。
このリポジトリはパックの**アート源**を担う。レガシー経路（`art/` →
`firmware/muse_pixel_art.h`、§2–§5）は Tema パックの正典として不変。

### 8.1 パック源の配置

```
packs/<id>/
  pack.json   パック定義（下記）
  base.png    128×128（透明 = 背景なし。量子化は pack.json の除外集合に従う）
  eye_open.png / eye_happy.png / eye_shut.png / eye_x.png / cheek.png
  mouth_smile.png / mouth_o.png / mouth_hmm.png / mouth_grin.png /
  mouth_flat.png / mouth_tiny.png    （寸法はパックごとに自由）
```

### 8.2 pack.json（パック定義 = ジオメトリの唯一の出所）

- `id` / `name` / `prefix`（ヘッダ内の識別子接頭辞、大文字）。
- `descriptor`: `muse_pixel_artpack_t` の全フィールド（cheek_w、各
  dx/dy、flags の名前リスト、GEO 時の fig_h/foot/fig_a・eye_dx/dy・
  mouth_dx/dy・brow_dy・blush_dx/dy・eye_iris_l/r）。変換器はこれを
  そのままディスクリプタへ転写する。
- `stamps`: パーツ id ごとの寸法（w/h）。キャンバス寸法はここから決まる。
- `base`: `quantize_exclude`（量子化から外すパレット番号。Chibi は
  モード依存色と C_BG を除外 = 実機側 make_header2.py と同一集合）、
  `socket_clean.boxes`（目・口の footprint＋1px。量子化後に髪系色が
  残っていたら C_SKIN へ寄せる、v1 の眼窩バグ再発防止）、
  `part_mode: "geo"`（パートマップ規則: 髪系→M_HAIR、肌系→頭部
  M_FACE/以下 M_BODY、輪郭系→隣接多数決、その他→M_BODY、透明→M_NONE）。

エディタ・変換器とも、寸法とアンカーを pack.json から読む。数値を
コードへ埋め込むことはしない（v3 の再フィット等の配置変更は
pack.json と PNG の差し替えだけで流れ込む）。

### 8.3 変換器のパックモード

`tools/convert.py --pack <id>`:

- `packs/<id>/` を読み、`firmware/muse_pixel_art_<id>.h`（接頭辞付き
  テーブル＋ディスクリプタ）を生成する。生成規則は実機側
  make_header2.py と同一（除外量子化→ソケット掃除→パートマップ→
  EYEW 導出→スタンプ役割色変換）。
- あわせて `firmware/muse_pixel_artpacks.h`（アグリゲータ）を再生成
  する: レガシーヘッダを MUSE_ART_LEGACY として取り込み、`packs/`
  の全パックを pack.json の並び順で MUSE_ARTPACKS[] に並べる。
  SDK 側の検証専用テストパックは製品アートではないため含めない。
- 引数なしの従来モードは出力バイト不変（回帰バー）。

### 8.4 エディタのパック対応

- パック選択（Tema = レガシー定義を内蔵データとして持つ擬似パック /
  `packs/` のパック）。パックごとに状態・履歴・localStorage を分離。
- パーツキャンバス寸法は選択中パックの定義から生成する。プレビュー
  アンカーはレンダラーの式で定義から導出する（静止ポーズ）:
  - 図形オフセット `off = foot − fig_h`、目中心 `(64 ∓ eye_dx, eye_dy + off)`
    （iround）、目スタンプ原点 = 中心 − (eye_x0_l / eye_x0_r, eye_top_n)、
    反転時の反射は `(len − 1 − eye_iris_r) + (c − eye_iris_l)` 列へ再配置
    （iris が 0 のパックは共有定数 5 / 15）。
  - 口中心 `(64 + mouth_dx, mouth_dy + off)`、スタンプ原点 = 中心 − (dx, dy)。
  - 頬中心 `(64 ∓ blush_dx, blush_dy + off − 2)`、原点 x = 中心 −
    (cheek_w − 1) / 2。眉は `(64 ∓ (eye_dx + 1), brow_dy + off)` を中心に
    従来の折れ線。flags の NO_BROWS / NO_BLUSH のパックでは
    手続き眉・頬パスを描かない。
- **丸パネル対応**: 実機パネルは 466×466 の円形で、128 正方形の四隅は
  表示されない。エディタは (a) ベース編集キャンバスと正方形プレビューに
  内接円（中心 (64,64)、半径 64 セル）と安全リング（半径 58 セル）の
  ガイド重ね表示、(b) 466×466 丸マスクプレビュー（円外は消灯）を備え、
  クリッピングを描画中に可視化する。
- 読み込み: pack.json ＋ パーツ PNG 群（ファイル複数選択）で任意の
  パック定義を読み込める。書き出し: パーツ PNG（従来どおり）、
  パック ZIP（`<id>/pack.json` ＋ `<id>/*.png`。Tema は従来の
  フラットな art/ 形式 ZIP を維持）。

### 8.5 検証（合格条件は STATUS.md の E1–E4）

- E1: Tema 経路のバイト不変（ヘッダ＋プレビュー）。
- E2: Chibi ラウンドトリップで v2 パックヘッダのデータと一致。
- E3: 丸マスクプレビューのキャラ bbox が実機レンダー
  （states2/neutral_round.png）と一致（フレーミング）。
- E4: 定義を差し替えると寸法・アンカーが追随（データ駆動の実証）。

## 9. パック識別ハッシュ（pack hash）

表示中のパックを Muse 側から一意に判別するための仕組み。
パック名は人間可読なラベルにすぎず、同名でも中身（絵）が
版によって違うことがあるため、内容ハッシュを併用する。

### 9.1 ハッシュ入力（canonical data）

ハッシュはパックの「正規データ」の連結に対して計算する。
対象は生成ヘッダが保持する全テーブルとフレーミングで、順序は
固定（生成器 `gen_r24_headers.py` が正）:

1. base グリッド（RGB565、16384 セル、u16 リトルエンディアン）
2. part マップ（16384 セル、u8）
3. 目テーブル（shut_l, shut_r, happy_l, happy_r, wide_l, wide_r,
   spiral_0_l, spiral_0_r, …, spiral_3_l, spiral_3_r。
   各 34×29、u16 LE）
4. 口テーブル（smile, grin, o, hmm, flat。各 17×12、u16 LE）
5. 手スタンプ（12×11、u16 LE）、マイクスタンプ（24×24、u16 LE）
6. 眉テーブル（happy_l, happy_r, surprised_l, surprised_r,
   thinking_l, thinking_r。左 25×10 / 右 23×10、u16 LE）
7. hair_mask（16384 セル、u8）
8. フレーミング（frame_px, frame_y。各 i16 LE）

Built-in パックは手続き描画で base グリッドを持たないため、
その正規データは内蔵フェイスの文字列テーブル群（BI_EYE,
BI_EYEW, BI_SHUT, BI_HAPPY, BI_XS, BI_CHEEK, BI_M_SMILE,
BI_M_O, BI_M_HMM, BI_M_GRIN, BI_M_FLAT, BI_M_TINY を
ディスクリプタ記載順に、各文字列を NUL 終端で連結したもの）
とする。

### 9.2 アルゴリズム

FNV-1a 32-bit（offset basis 2166136261、prime 16777619）。
絵が 1 セルでも変わればハッシュが変わること、変わらなければ
不変であることを、生成時に検証する（感度チェック）。
表示形式は 8 桁の小文字 hex（例: `0bebc412`）。

### 9.3 埋め込み

生成時に計算し、生成ヘッダのディスクリプタに定数として
焼き込む（`muse_pixel_artpack_t.pack_hash`、uint32）。
Built-in は内蔵ディスクリプタに同じく定数を持つ。
実行時に再計算はしない（定数がそのビルドの登録値）。

### 9.4 ファームウェアからの報告

- `artpack.list` の応答 payload: `packs`（`{name, hash}` の
  配列、並びは Built-in → 登録順）と `active` / `active_hash`。
- `artpack.select` の成功応答 payload: `active` と `hash`
  （切替後の有効パックのもの）。

ホスト到達チャネルについて: デバイスの WS 応答エンベロープ
（`link.result`）は、ハンドラの返却オブジェクトから `ok` /
`payload` / `error`（メッセージのみ）だけを転送し、それ以外の
トップレベルキーは破棄される。したがってコマンド応答の
データは必ず `payload` オブジェクトに入れて返す
（`device.discover` / `device.guide` と同じ経路）。
トップレベルに置いたデータはホストに届かない。

### 9.5 照合（デバイス対レジストリ）

1. `artpack.list` でデバイスの `{name, hash}` 一覧と
   `active_hash` を取得する。
2. ビルドレジストリ（生成ヘッダの `.pack_hash` 定数、または
   ホスト側ハーネスの hash チェッカーがヘッダテーブルから
   再計算した値）と突き合わせる。再計算は 9.1 の正規データに
   対して同じ手順で行い、定数と一致することをビルド時に
   検証済みである。
3. 名前とハッシュの両方が一致したパックが、そのデバイスが
   表示しているパックである。

### 9.6 用途（配布時の判別）

同じファームウェア系統でも、焼き込まれたパックの版は
デバイスごとに違いうる。利用者が別の衣装（パック）を
指定したとき、切替前に現在のパックを名前＋ハッシュで
特定し、切替後に `active_hash` が目的のパックの登録値と
一致することを確認することで、切替の成否を推測でなく
登録値との照合で保証する。パックを差し替えた新しい
ビルドでは、ハッシュが変わること自体が版の違いを示す。
