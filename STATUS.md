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

### 2026-12-08 初回 CI 実行 — オーバーレイは修正済み／リンク失敗はフォーク側の未コミット設定が原因

- run `47987585187`:
  - attempt 1: フォークに `tema-port` ブランチが無く checkout で失敗（その後 push 済み）。
  - attempt 2: Overlay ステップで失敗。原因はパスの誤り — レンダラの実在場所は
    `esp32/components/muse/avatar/` ではなく `esp32/avatar/muse_pixel.c` だった。
- 修正（このリポジトリ内、commit `d65b59b`）: オーバーレイ先を `esp32/avatar/` に変更。
  生成ヘッダは `muse_pixel.c` と同じフォルダに置く（引用インクルードで最優先に拾われ、
  SDK 既存の同名だが無関係な `components/muse/muse_pixel_art.h`（ピクセルパック API）と
  衝突しない）。
- run `47989154541`: Convert art / checkout / pin / overlay を通過し、コンパイルも
  全 2369 ステップ完走。しかしリンクで失敗。未定義参照は 5 件:
  `muse_vdec_has` / `muse_vdec_open` / `muse_vdec_decode` / `muse_vdec_close` /
  `muse_avatar_files_mount`（いずれも `muse_extra.c` からの参照）。
  提供側のソースは `CONFIG_MUSE_VIDEO` / `CONFIG_MUSE_AVATAR_ANIMATIONS` が有効な
  時だけコンパイルされるが、フォークのコミット済みデフォルト
  （`sdkconfig.defaults` + `devices/sdkconfig.muse*` の連結）には両方とも無い。
  実機で動いている PC ビルドの sdkconfig には両方 `=y` で入っており、
  **PC ローカル設定がフォークにコミットされていない**のが原因。
- 対応方針: このリポジトリ側では回さない（フォーク側の判断事項）。必要なのは
  フォーク `nh007462/muse-gadget-sdk`（tema-port）側で、実機ビルドの有効設定
  （少なくとも `CONFIG_MUSE_VIDEO=y`、`CONFIG_MUSE_AVATAR_ANIMATIONS=y`、
  `CONFIG_MUSE_AVATAR_ANIMATIONS_PACK=""`）を devices デフォルトへコミットすること。
  -Os 等の PC ローカル最適化設定も未コミットのままなので、それらが揃うまで
  CI 成果物は実機ビルドと一致しない（サイズ・最適化が異なる）点にも注意。
- CI 完走（firmware artifact の生成）は、上記フォーク側コミットの後に再確認する。

### 2026-12-08 ビルド時グリッド切替（DESIGN.md §8）— チェック先行、失敗を記録

プロデューサー指示（グリッド 128/192/233/256 とアート格納先をビルド時に切替）への対応。
実装前に現行状態でチェックし、以下3件の失敗を実測した:

1. `tools/convert.py --grid 233 --art-dir art/233 out.h`:
   現行変換器は `--grid` を出力パスと誤解釈し、ファイル名 `--grid` に
   128 用ヘッダ（78,704 B）を書いて正常終了した。グリッド指定は無視される
   = §8.2 未実装。**失敗**。
2. `art/192/`・`art/233/`・`art/256/` が存在しない（`art/` はフラット配置）。
   = §8.1 未実装。**失敗**。
3. ハーネスは `verify/inc/muse_pixel.h` の `MUSE_PX_W 128` 固定 +
   `states.c` のポーズ定数（中心64・足元112・等倍）固定で、グリッド別
   ビルドの受け皿がない。= §8.4 未実装。**失敗**。

方針は §8 の通り: 128 経路のバイト不変を絶対条件に、配置→変換器→
レンダラーパッチ→ハーネス→CI の順に実装する。CI の build.yml 編集は
CI 修理レーンとの競合回避のため最後に行う。

### 2026-12-08 ビルド時グリッド切替 — 実装完了（push は保留）

上記3件の失敗チェックはすべて解消した:

1. **アート配置（§8.1）**: `art/` をグリッド別に再構成。現行12点を
   `art/128/` へ移動し、`art/192/`・`art/233/`・`art/256/` を
   round-half-up(寸法 × grid/128, 最小1) の規則で最近傍拡大して初期化
   （全グリッドで寸法表と一致を確認）。規則は `tools/grid_layout.py` に
   一元化。`tools/extract_templates.py` は `art/128/` を再生成し、
   他グリッドも同じ規則で作り直すよう更新。
2. **変換器（§8.2）**: `tools/convert.py` に `--grid`（既定128）と
   `--art-dir`（既定 `art/<grid>`）を追加。非128では geometry ブロック
   （`ART_GRID_W/H`、拡縮した配置定数）も出力する。
   - **128 回帰: 出力はコミット済み `firmware/muse_pixel_art.h` と
     バイト同一**（78,704 B、SHA-256 `3911b12a…`）。
   - 233 の決定性（2回実行でバイト同一）、任意スタンプ欠落時の
     フォールバック（フルセットとバイト同一）も確認。
3. **レンダラーパッチ（§8.3）**: `verify/make_patched.py` を拡張し、
   geometry ブロックがある場合のみ配置定数をヘッダ側から取るよう
   切替（原行は全て `#else` に温存、純正の非空行は削除0）。
   拡張後も **128 ラウンドトリップ全8状態 差分0**、ヘッダなし
   フォールバックも差分0。
4. **ホスト検証（§8.4）**: `verify/states.c` をグリッド対応化
   （ポーズ・出力は `MUSE_PX_W` から導出。128 では従来とバイト同一）。
   192/233/256 とも 8状態を描画し、native ダンプで判定:
   人物被覆率 32.6–32.7%（128 は 32.7%）、目・口・頬・happy の口の
   アンカー照合は全グリッド OK。証跡 `verify/renders/grid*/`、
   詳細は `verify/VERIFICATION.md` 付録。
   - 副産物の発見: 純正 `muse_pixel_scale()` はセル index を
     `uint8_t`（最上位ビット=エッジフラグ）に詰めるため、>128 では
     スケール出力がタイリングする。合成（`s_fb`）自体は正しい。
     表示経路の対応は SDK 側の別作業（DESIGN §8.3 に記録）。
5. **CI（§8.5）**: `.github/workflows/build.yml` に workflow_dispatch
   入力（`grid_size` / `art_repo` / `art_ref` / `art_path`）を追加。
   変換ジョブは入力に応じた checkout と `--grid` 変換を行い、
   ビルドジョブは >128 を明示ゲートで理由表示して停止する
   （128 を黙って作らない）。push 時の既定経路（128・このリポジトリ）は
   従来と等価。YAML 構文と解決ステップのシェルロジック（4ケース）を
   ローカルで検証済み。編集は GitHub HEAD `d65b59b`（CI 修理レーンの
   overlay 修正）を取り込んだ最新状態に対して行った。
6. **ドキュメント**: README.md / README.en.md にグリッド別アート配置と
   ビルド時切替を追記（日英同一構成）。

**push 保留の理由**: CI 修理レーンが継続中。overlay 修正後の実行
（run 47989154541）も failure で、レーンの完走が未確認のため、
競合回避の取り決めに従い push はしていない。変更一式は
`grid-switching.patch`（HEAD `d65b59b` からのバイナリ込み差分、
editor/ 等の別レーン成果物は除く）として用意した。レーン完了後に
PC チェックアウト（D:\Muse\gadget-pixel-avatar）へ適用して
コミット・push すること。

### 2026-12-08 フォーク側 sdkconfig 同期 — tema-port へ直接コミット（プロデューサー判断）

- フォーク `nh007462/muse-gadget-sdk` の
  `esp32/devices/sdkconfig.muse-waveshare-s3-175c-gadget` に
  `CONFIG_MUSE_VIDEO=y` / `CONFIG_MUSE_AVATAR_ANIMATIONS=y` /
  `CONFIG_MUSE_AVATAR_ANIMATIONS_PACK=""` を追加した（commit `43f3d769`）。
- 置き場所の理由: このファイルは board.sh の s3-gadget 連結と CI の
  SDKCONFIG_DEFAULTS 連結の両方で最後に来るデバイス専用デフォルトで、
  既にこのガジェット向けの CONFIG_MUSE_*（AVATAR_FACE 等）を保持している。
  上流の機能別オーバーレイ（sdkconfig.muse-video /
  sdkconfig.muse-avatar-animations）はどちらの連結にも含まれないため、
  そちらに入れても CI は直らない。
- grid-support にも cherry-pick 済み（`2bd5f863`）。tema-port / grid-support
  とも ls-remote で push を確認。
- このリポジトリの SDK ピンを `43f3d769b0414eb2492db289d8f3d5f054008661`
  に付け替えた。CI の結果は次項。
- CI run `48000361432`（ピン `43f3d769`）: `muse_vdec_*` の未定義参照は解消したが、
  `muse_avatar_files_mount` だけが残って失敗。原因は Kconfig 依存:
  `MUSE_AVATAR_ANIMATIONS` は `MUSE_AVATAR_SYNC` に依存し、SYNC が無いと
  ANIMATIONS=y が黙って落とされ、提供側ソースがコンパイルされない。
  PC 実機ビルドには SYNC=y も入っていた（当初リストの3行だけでは不足）。
- フォークに `CONFIG_MUSE_AVATAR_SYNC=y` を追加コミット
  （tema-port `f95f678e`、grid-support `e266d3ab` に cherry-pick）。
  ピンを `f95f678e…` に付け替えた（本コミット）。CI の結果は次項。
- CI run `48002148284`（ピン `f95f678e`）: **success（5分38秒）**。
  初の end-to-end 緑で、firmware artifact が生成された。リンク失敗は解消。

### 2026-12-08 残りの PC ローカル設定差分も同期（プロデューサー判断: 報告のみ→コミット）

- PC 実機ビルドの実効 sdkconfig（`build-latest`、版数 `1.0.0+g3e2dd9c1` の
  実機ファームそのもの）と、フォークのデフォルト連結から解決した設定を
  全比較した（当初差分 122 シンボル）。出自の確認: PC 側 sdkconfig は
  clockfix 時代のビルドから引き継いだ種ファイルで、build.sh が
  REALTIME_VOICE 等を後から有効化している。
- **同期したもの**（ガジェットデフォルトへ追加、tema-port `d2fbe5f7`、
  grid-support `925b173e` に cherry-pick）:
  `CONFIG_COMPILER_OPTIMIZATION_SIZE=y`（-Os、PERF/LEVEL 系は連動して一致）、
  `CONFIG_MUSE_REALTIME_VOICE=y`（APP_ID/IDLE/MAX/GREETING の子設定も
  解決後に一致）、`CONFIG_MUSE_HATCH_COMPACT_BUFFERS=y`、
  `CONFIG_MUSE_CJK_FONT=y`（NOTO 選択も一致）、`CONFIG_MUSE_DEFAULT_VOLUME=70`。
  同期後の残差分は 107 シンボルで、全て下記の除外ブロック。
- **除外したもの（理由付き）**: PC 側の種が古いために「オフ」になっているが、
  ガジェットプロファイルが意図して有効化しているもの —
  ウォッチドッグ一式（ESP_INT_WDT / ESP_TASK_WDT / 旧称 TASK_WDT・INT_WDT）、
  `CONFIG_MUSE_GADGET_BLE_AUDIO=y` とその子設定一式、
  `CONFIG_MUSE_AVATAR_FACE=y`、`CONFIG_MUSE_BOOTGUARD=y`、
  `CONFIG_MUSE_STACKS_IN_PSRAM=y`、W175 の製品識別
  （HOMEHUB_BLE_PRODUCT_CODE / MODEL_NAME、PC 側は空文字）。
  旧世代の構成ドリフト — LVGL 一式（LV_OS_NONE 対 FREERTOS、malloc/string
  選択、ログ、フォント既定、描画周期等 約40シンボル）と NimBLE 一式
  （MTU 256 対 247、ROLE_CENTRAL 等）。VP8 一式（PC 側オフ、連結側は有効）。
  PC 固有パス・マシン依存の項目は差分自体に無かった。
  これらを PC 値に合わせると、意図されたプロファイルを壊すため除外した。
- ピンを `d2fbe5f7…` に付け替えた（本コミット）。CI の結果は次項。
- CI run `48003593254`（ピン `d2fbe5f7`）: **失敗**。-Os を入れたことで、
  上流の `muse_call_stats.c`（24桁の統計行を意図的に切り詰める snprintf）が
  `-Werror=format-truncation` で落ちた。-O2 では出ない警告で、PC 実機ツリーは
  この組合せで当該ファイルを再コンパイルしたことがなかった。
  対処: フォーク側で当該行の組み立てを strlcat 化した（切り詰め結果は
  バイト同一。snprintf の戻り値チェックだけではこの GCC では消えなかった
  ことをオブジェクトビルドで確認済み）。tema-port `fb601c9b`、
  grid-support `4567c4d2` に cherry-pick。ピンを `fb601c9b…` に付け替えた
  （本コミット）。CI の結果は次項。
- CI run `48005585474`（ピン `fb601c9b`）: **失敗**（app_check_size）。
  コンパイルとリンクは通ったが、bin が `0x421000` で 4MiB の OTA
  パーティションを `0x21000` 超過。原因は、前項で「除外」とした
  連結側プロファイル（BLE オーディオ一式・LVGL 世代・VP8）が
  実機構成より大きく、実機ビルド（3,870,720 B）とは別物だったこと。
  除外判断を改め、残差分も全て実機に合わせる「production parity」
  セクションをガジェットデフォルト末尾に追加した（tema-port `9e50b6c4`、
  grid-support `0b714dc3` に cherry-pick）。
  検証: 連結から解決した設定が PC 実機 sdkconfig と **差分 0 シンボル**
  （一連の同期前は 122）、ローカル全ビルドの bin が実機と同サイズ
  3,870,720 B（0x3B1000、 headroom 323,584 B）。
  前項の「除外したもの」の記述は本項で置き換える（除外として残ったのは
  ゼロ。PC 固有パス・マシン依存項目は差分自体に存在しなかった）。
- ピンを `9e50b6c4…` に付け替えた（本コミット）。CI の結果は次項。
- CI run `48007632369`（ピン `9e50b6c4`）: **success（5分33秒）**。
  firmware artifact（muse-gadget.bin + sha256）と pixel-art-header artifact
  の生成を確認。これで一連の sdkconfig 同期は完了:
  リンク復旧（VIDEO / AVATAR_ANIMATIONS / AVATAR_SYNC）→ 実機設定の全面同期
  （差分 0 シンボル、bin は実機と同サイズ 3,870,720 B）。
  grid-switching.patch は最終 HEAD に対して再生成する。

- 2026-12-08: SDK pin moved to tema-port `88e3cfb5` (this commit): CONFIG_MUSE_AVATAR_FACE=y enabled on the fork (Hayashi decision 2026-12-08). The face_* ops gate the Watch face / Pixel art settings pages; with the config off, the multi-art picker was unreachable on-device (see gadget-multi-art/ONDEVICE.md). Same commit cherry-picked to grid-support `bfadab5f` and spiral-dizzy `6bd85778`. CI result recorded next.

- 2026-12-08: CI run `48017524294` (pin `d19ac6e`) **success**; artifacts `firmware` and `pixel-art-header` confirmed via the API. The AVATAR_FACE=y pin is green end-to-end.

### 2026-12-08 エディタのパック対応＋丸パネル対応（プロデューサー指示「WEBアプリの方も修正してね」）— チェック先行、失敗を記録

実機側の Chibi パック作業（gadget-chibi-preview、SPEC §6 の描画側拡張）と歩調を
合わせ、エディタにも (1) 丸パネル（466×466 円形）の安全域ガイド＋丸マスク
プレビュー、(2) パック定義データ駆動のジオメトリ（Chibi の 21×19 目・
フルフレーム配置・独自アンカー）、(3) パック名対応（Tema / Chibi / 将来分）を
入れる。仕様は DESIGN.md §8。ジオメトリは pack.json のデータとして持ち、
v3 レーンの配置変更（再フィット等）はデータ更新として流れ込む形にする
（エディタのコードに Chibi の数値を埋め込まない）。

チェック定義（実装前に現行状態で実測し、失敗を確認した）:

- **E1 Tema 回帰**: 改修後エディタの未編集 Tema テンプレート書き出し →
  レガシー convert.py → コミット済み `firmware/muse_pixel_art.h` とバイト一致。
  かつ合成プレビューが改修前エディタと全画素一致。
  - 実測（改修前）: レガシー変換単体はバイト一致（SHA-256 `3911b12a…`、
    78,704 B）= 回帰バーの基準値を確認。エディタ側は現行が基準そのもの。
- **E2 Chibi ラウンドトリップ**: エディタの Chibi 初期データ書き出し＋
  pack.json → `packs/chibi/` に配置 → `convert.py --pack chibi` → 生成
  ヘッダのデータ（BASE/PART 配列・全スタンプ表・ディスクリプタ全フィールド）が
  v2 パックヘッダ（gadget-chibi-preview/art/muse_pixel_art_chibi.h）と一致。
  - 実測（改修前）: **失敗**。`packs/` が存在せず、`convert.py --pack chibi`
    は `--pack` を出力パスと誤解釈してレガシーヘッダをファイル名 `--pack` に
    書いて正常終了した（パックモード未実装）。エディタにも "Chibi" / "pack"
    の文字列自体が無い（grep 0 件）。
- **E3 丸フレーミング**: エディタの Chibi neutral 丸マスクプレビューで、
  キャラシルエットの bbox（466 換算）が states2/neutral_round.png の
  キャラ bbox と各辺 ±6 px 以内で一致。
  - 実測（改修前）: **失敗**。プレビューは正方形のみで丸マスク表示が無い
    （実機で頭頂が切れたのはこの不可視が一因）。
- **E4 データ駆動の確認**: Node ハーネスで、アンカーと目寸法を変えた
  pack 定義をエディタの読み込み経路に与え、パーツキャンバス寸法と
  プレビュー配置がコード変更なしに定義へ追随すること。
  - 実測（改修前）: **失敗**。寸法・アンカーはエディタ内ハードコード
    （PARTS の w0/h0、プレビューの 42/59/47/73/64/77 リテラル）。

- 2026-12-08: パック対応エディタ＋変換器パックモード実装完了。
  **E1–E4 全て合格**（Node + DOM スタブでエディタ自身の JS を実行し、
  Python 側で変換・比較）:
  - E1: Tema 合成プレビューは改修前エディタと全画素一致（差 0 px）；
    テンプレート書き出し → 旧変換のヘッダがコミット済み
    `firmware/muse_pixel_art.h` とバイト一致（78,704 B）。
  - E2: エディタの Chibi テンプレート書き出しは `packs/chibi/` の
    PNG と全画素一致、pack.json は一致；→ `convert.py --pack chibi`
    の生成データ（BASE/PART・全スタンプ表・ディスクリプタ）が実機
    v2 パックヘッダと一致（IDENTICAL）。旧経路はバイト不変
    （SHA-256 `3911b12a…`）。
  - E3: エディタ Chibi 中立プレビューのキャラ外接矩形（466 換算
    (51,7)–(411,459)）が実機レンダー states2/neutral_128.png から
    分類した外接矩形と完全一致（各辺の差 0 px、合格条件 ±6 px）。
  - E4: 目 10×8・別アンカーの合成定義を読み込み経路で登録すると、
    パーツキャンバス寸法（10×8）とプレビューの目配置
    （中心 (44,50)、スタンプ原点 (41,48) に虹彩画素）が定義どおりに
    追随。
  詳細は EDITOR.md 追記（2026-12-08）。

- 2026-12-08: Grid-size expansion (>128) closed out — decision record. On-device PXBENCH baselines (total avg/p95 ms): grid 128: 28.75/46.99, 192: 41.51/43.50, 233: 54.40/56.90, 256: 60.47/65.41. A bounded fill-optimization attempt (PC Claude Code, on the since-deleted branch grid-fill-opt) brought grid 192 to a pooled total avg of 29.54 ms (inside the ≤30.19 ms bar) but its phase p95s (SPEAKING 30.80 / THINKING 28.95 / DIZZY 28.84 ms) all exceeded the grid-128 equivalence bars (28.75 / 27.57 / 27.67 ms), and grid 256 averaged 42.10 ms against the 30.19 ms bar — verdict: INFEASIBLE; production stays at grid 128 (Hayashi decision 2026-12-08). The fill techniques themselves (S1–S5: span walk, hoisted arm tests, face-shade fast path, tightened aura bounds, fill_poly active edge table) are grid-independent and are RETAINED for grid 128 on tema-port `678ec3003ed3eea2281c933718adabc04dfe4c9d` (on-device at grid 128: total 28.75 → 20.83 ms avg, rendered output 0-diff). All >128 machinery was then removed: fork branches grid-support and grid-fill-opt deleted, the grid-switching patch discarded, the editor's grid switcher reverted to 128-only, and the benchmark/optimization work folders deleted (their RESULTS numbers are preserved in this entry).

- 2026-12-10: Round 27 — featureless-base migration (device line
  spiral-dizzy). Both production packs (Tema / TemaOnStage1) were
  rebuilt so their bases carry NO brows/eyes/mouth: all facial
  features live in parts (stamps), including new neutral-brow parts
  cut from the old bases. Feature removal sites were inpainted
  (Tema 531 cells / TemaOnStage1 529 cells). Acceptance was
  composite equality with the pre-migration architecture: all
  12 states × both packs composited cell-for-cell identical
  (every diff = 0). Firmware `1.0.0+g6292bac6`; pack hashes after
  migration: Tema `c390f11d`, TemaOnStage1 `90170f61`, Built-in
  `e2f750f7` (unchanged). A full pre-migration backup (both Space
  slots' art + all parts, pre-migration headers, hash ledger) is
  kept with the work records; rollback = the round-26 firmware.
  Architecture: DESIGN.md §8.6–§8.7.

- 2026-12-10: Round 28 — stray-dot cleanup + watch-face removal.
  A black dot below the left eye, traced to the Space's open/wide/
  sparkle left-eye parts (present since the round-12 animation
  set), was cleared in the Space (192 'g'-encoded cells across all
  eye parts × both slots) together with 64 stale context cells;
  the composite diff vs round 27 is exactly those cells. The
  standalone watch face was removed from the settings UI (face
  selection consolidated to the pixel avatar). Firmware
  `1.0.0+ged5c4230` on spiral-dizzy @ `ed5c423` (pushed,
  ls-remote verified). Current registry: Built-in `e2f750f7`
  (upstream stock art, native 64×64) / Tema `e35a1ab5`
  (frame 384 @ y+24) / TemaOnStage1 `70aff3c9` (frame 376 @ y+20).
  Registry limit 15 packs; a current-format pack is ≈134 KB of
  tables; the firmware is ≈4.13 MB on 16 MB flash (DESIGN.md §8.8).

## 13-character programme (summary; full record kept with the work files)

Pixel-art source sets for the 13 non-Temari characters are being
produced in the dot-editor Space (featureless base + eye/brow/mouth
parts per character), for later conversion into gadget packs.

- Method: **generate-first** — a pixel-art-style image is generated
  with balance adjusted from Temari's base art and the reference
  photos, then fixed against that image; separately, parts are
  measured properly (Temari and each character measured in the
  photos, expressed relative to photo-Temari, normalised per photo
  — including by the ball-chain bead diameter as a physical scale —
  and mapped onto pixel-Temari's anchors). Measurements win over
  the generated image on conflict.
- Eye model (final): every eye is exactly **2 colours + the white
  highlight** — one dark colour (pupil + dark iris mass + lashes/
  outline) and ONE flat iris colour in the character's own photo
  colour, with the dark share larger than the colour share. The
  eyeball ellipse (shape AND highlight position) is a single master
  stamp shared by all characters; per-character variation is only
  how much the top of the ellipse is cut off by the upper eyelid
  (her eye openness), plus recolour and a recorded placement
  offset. The coloured iris pattern is likewise one shared stamp
  (Temari's as master), recoloured per character.
- Conformance: builds are checked against TEMARI_ANCHORS (the
  measured geometry of Temari's current pixel art: chin line is
  absolute — 61 face columns, face bbox x35–95 × y38–90, torso
  rows y90–103 with max width 80 at y90, silhouette x15–113 ×
  y1–125), and every character's report must carry a measured
  conformance table; any deviation is a fail until rebuilt and
  re-measured. Proportions are matched first, then each balance is
  compared visually against the character's reference photo, with
  an audit loop (re-measure + re-check) repeated until clean.
- State: phase 1 complete — generate-first builds and audits exist
  for all 13; per the phase-1 reports none is yet a full pass
  (remaining items are eye-geometry deltas against the fixed
  ellipse targets, hair/head deviations, and unverified lash/brow
  items). Phase 2 (the revision chain: normalisation → eye-model
  clauses → anchor conformance, plus faithful rebuilds where a
  build diverged from its generated base) is pending. No character
  art files are kept in this repository; the programme is recorded
  here as documentation only.

- 2026-12-11: Repository sync (docs + standalone editor).
  - DESIGN.md: top matter and §6 now state the two lines plainly —
    CI/legacy target = SDK fork `tema-port` pinned at `2cf01d7`;
    production device line = `spiral-dizzy` @ `ed5c423`
    (fw `1.0.0+ged5c4230`, round 28). New §8.6 (featureless-base
    architecture), §8.7 (descriptor + framing: pointer-only
    descriptor, frame_px/frame_y, hair mask, NVS `px_art`), §8.8
    (round-28 pack registry). §9 (pack hash) unchanged.
  - SDK pin decision: **(b) leave the pin, document the
    divergence.** The CI pin stays on `tema-port` `2cf01d7` (the
    committed build.yml already pinned it; only a stale local
    working copy said otherwise and was repaired to match). The
    pin verifies the legacy Tema path; production packs are built
    on spiral-dizzy. Re-pinning CI to the production line was not
    done because CI green after such a change could not be
    verified from this environment; DESIGN.md §6 records that a
    re-pin requires that re-verification first.
  - README.md / README.en.md: pin reference updated
    (`3e2dd9c` → `2cf01d7`), production-line divergence noted,
    editor row now distinguishes the standalone editor from the
    production Space editor.
  - Editor (Part B): ported from the production Space editor —
    the extended row codec for base rows (templates migrated,
    decode-verified cell-identical; legacy localStorage saves
    still load), pen/eraser sizes 1–16 with footprint preview,
    per-pack custom colours (256-entry palette total), and local
    per-pack build slots (add/duplicate/rename/delete, stored in
    localStorage). Documented-only differences (no fake parity):
    no server autosave (localStorage instead), slots are local
    rather than server-shared, and stamp parts keep their
    role-character encoding by design. Verification: codec unit
    tests (spec examples, full 0–255 round-trip, invalid forms
    rejected), template equivalence for both packs, Tema base
    cross-checked against `art/base.png` via tools/palette.py
    (0 mismatches), and a headless page run (init, pack/slot
    switching, custom-colour paint + extended serialisation,
    legacy save load, 5×5 brush = exactly 25 cells, save/reload).
    Details: EDITOR.md addendum (2026-12-11).
  - Grid decision cross-reference: production stays at grid 128
    only — see the 2026-12-08 closeout entry above (not
    re-recorded here).

- 2026-12-12: Rounds 29–37 (production line) + repository scrub.
  - Round 29–31: Kotone pack added (hash lineage `f413a0d0` →
    `816ddd0c` → `a30ca875`); the Built-in pack was removed from the
    registry (round 30) and the app slots expanded to 6 MB each
    (15-pack design limit); listening-pose hands moved below the ears
    for all packs (round 31). fw `1.0.0+ge530a706`.
  - Round 32–33: `artpack.stage_switch` added (the device itself plays
    callout caption → pack switch → greeting caption); caption-hold
    fix so stages hold their full length mid-turn.
  - Round 34: Saki pack added (`84b3f950`). fw `1.0.0+g57473d5d`.
  - Round 35: Kotone + Saki rebuilt from the latest art
    (Kotone `fd578434` / Saki `2458f643`). fw `1.0.0+ge22420c1`.
  - Round 36: Kotone brow hair-mask bake-in — the firmware clips only
    the raised brows on-device, so all brow tables are now pre-clipped
    with the pack's own hair mask at generation time; Saki rebuilt on
    a corrected base. Kotone `f21b4bc3` / Saki `780a1aca`.
    fw `1.0.0+ga0e143c3`.
  - Round 37: per-pack sleep window — Saki sleeps 20:00–04:00, every
    other pack keeps the default 23:00–06:00; the mechanism (IDLE
    only, wakes while talking, renderer-side easing) is unchanged.
    fw `1.0.0+ge07c9001`, `spiral-dizzy` @ `e07c900`.
  - DESIGN.md §8.8 registry and the §6 / top-matter production-line
    references updated to round 37. CI pin unchanged (`tema-port`
    `2cf01d7`).
  - **Repository scrub (Hayashi's decision, 2026-12-12): character
    art packs are not published — code and documentation only.** All
    pack art was removed from this repository's entire git history:
    `art/`, `packs/`, `verify/renders/`, the generated firmware pack
    headers (`muse_pixel_art.h`, `muse_pixel_art_chibi.h`,
    `muse_pixel_artpacks.h`), `tools/template_part.bin`, and the
    editor's embedded initial art (the editor now starts from blank
    templates; palette and stamp geometry stay). The SDK fork's
    branches were scrubbed in the same pass — pack tables replaced
    by same-symbol stubs, `tema_avatar.webp` removed — and the
    scrubbed `spiral-dizzy` carries the round-37 code state. Pack
    data exists only locally (this machine's working files and the
    PC build clones). Guards against re-adding: the paths are in
    `.gitignore`, and SDK pushes go through the dedicated scrub
    clone, never from the full-fidelity build clone (mechanism
    recorded in the gadget work records, chara13 STATUS.md
    REPO-SYNC entry).

- 2026-12-13: Rounds 38–39 (production line).
  - Round 38: 10 packs rebuilt from the latest editor state + the
    clean 128×128 bases (the 4 existing packs plus Mao, China,
    Liliya, Rinami, Seika, Hiro); brow stamps became 13 rows, and
    the brow colour resolution rule was pinned down (a cell value
    indexes the part's dedicated palette first, then the slot's
    added palette — matching the editor). Build only, not flashed.
    fw `1.0.0+g3ebddcd4`, `spiral-dizzy` @ `3ebddcd`.
  - Round 39: all 15 packs rebuilt (5 more characters added: Ume,
    Sena, Misuzu, Kanae, Tsubame) from fresh editor pulls + the
    bases, and flashed to the device. The size gate passed inside
    the 6 MB app slot (5,509,120 B = 0x541000, 12% free), so the
    OTA dual-slot layout is unchanged. On-device verification: full
    pack-select cycle ×2, `artpack.stage_switch` ×3, all hashes
    match the build, final active pack Tema. fw `1.0.0+g9e29a81e`,
    `spiral-dizzy` @ `9e29a81` (local commit; the full-fidelity
    line is never pushed — publication goes through the scrub
    clone). Pack registry + hashes: DESIGN.md §8.8. Pack art data
    remains local-only, as decided 2026-12-12.
  - Round 40: all 15 packs rebuilt from Hayashi's refreshed
    Downloads/gadget bases (small per-character edits; Kotone and
    Saki bases unchanged, their hashes identical to round 39) +
    the latest Space state — a fresh get_parts pull per slot
    showed every slot's parts updatedAt identical to round 39,
    so the round-39 verified pulls stand as the parts input.
    Data-only rebuild: no firmware feature, sleep-window or
    hand-placement changes. Flashed; on-device verification:
    artpack.list hashes all match the build, full select cycle
    OK, artpack.stage_switch OK. fw `1.0.0+gcc3e9e78`,
    `spiral-dizzy` @ `cc3e9e7` (local commit, never pushed).
    Pack registry + hashes: DESIGN.md §8.8.
  - Round 41: Kanae-only rebuild from Hayashi's replaced
    Downloads/gadget slot-13 base (4 cells differ from round 40,
    all in the top hair row; Space slot-13 parts unchanged —
    fresh get_parts updatedAt identical to round 40). The first
    attempt was stopped before building because the file at the
    path was still byte-identical to round 40; after Hayashi
    replaced it, the round ran. Kanae pack `6979ec1a` ->
    `ffba5836`; the other 14 packs are byte-identical to
    round 40 (only the Kanae header changed in the SDK tree).
    Flashed; on-device verification: artpack.list shows the new
    Kanae hash and round-40 hashes for all others, select Kanae
    OK, artpack.stage_switch OK. fw `1.0.0+g2932fde4`,
    `spiral-dizzy` @ `2932fde` (local commit, never pushed).
    Pack registry + hashes: DESIGN.md §8.8.
  - Round 42: code-only caption-flicker fix; pack data and all
    15 hashes are identical to round 41. Root cause: during a
    stage_switch hold, the voice/reply loop's per-iteration
    caption write and the stage task's 50 ms re-assert
    alternately overwrote the single stored caption, and the UI
    redrew the label on every flip — the message blinked while a
    reply played over a character switch. Fix: caption
    ownership moved into muse_state as a self-expiring claim
    (600 ms TTL refreshed by owner writes); the stage task
    writes via muse_state_set_caption_owned(), rival writes
    during a claim are dropped and counted, and the claim is
    released on every exit path. A diagnostic commit with
    overwrite/timing counters was flashed and baselined first.
    Stage timings measured on device: callout 2502–2503 ms,
    pack-switch gap 3–38 ms, greeting 2501–2503 ms against the
    2500 ms design values (unchanged). Flashed; on-device
    verification: artpack.list hashes all match round 41, full
    select cycle OK, stage_switch holds clean (overwrites 0).
    fw `1.0.0+ga2c7734a`, `spiral-dizzy` @ `a2c7734` (local
    commit, never pushed). Pack registry + hashes: DESIGN.md
    §8.8.
  - Round 43: code-only wake-reconnect fix; pack data and all
    15 hashes are identical to round 42. After ~10 h of
    screen-off, Wi-Fi and the control session returned but the
    voice (hatch) session never reconnected — voice notes failed
    and "Can't reach Muse" stayed until a power cycle. Root
    cause in muse_chat_session: the 10-minute idle close (the
    battery-saving teardown, kept unchanged) leaves
    s_auto_next_us at INT64_MAX; a task parked in rest never
    observes the Wi-Fi drop that would clear it, and CMD_WAKE
    only ended the wait without re-arming the auto-reconnect.
    A failed turn-initiated connect likewise never armed the
    background retry, so a transient failure at wake latched.
    Fix: CMD_WAKE re-arms the auto-reconnect (existing 5 s ->
    x2 -> 120 s backoff), and a failed ensure_connected (when
    not resting) arms the same retry. Idle close, resting park
    and Wi-Fi nap are untouched. Note: the tunnel netif counters
    in device.health do not measure the voice path (notes
    arrived post-reboot with counters at 0); the tunnel already
    has its own keepalive/reopen and was alive in the incident.
    Which connect step failed in the incident is undetermined
    (that boot's log is gone). Flashed; on-device verification:
    artpack.list hashes all match round 42, full select cycle
    OK, stage_switch OK, device.health ok. A true battery
    rest->wake cycle cannot be driven while USB-tethered, so
    the wake path's final confirmation is Hayashi's natural
    use, as in round 42. fw `1.0.0+g07edde39`, `spiral-dizzy`
    @ `07edde3` (local commit, never pushed). Pack registry +
    hashes: DESIGN.md §8.8.
  - Round 44: Tsubame-only pack rebuild from Hayashi's updated
    slot-14 base (36 cells differ vs the round-40 base, hair/face
    region); the descriptor is identical to round 40 in every
    field except the hash: Tsubame `2efb488e` -> `453e532f`. The
    other 14 packs are unchanged. Flashed; on-device
    verification: artpack.list shows the new Tsubame hash with
    all other hashes at the round-43 state, stage_switch
    Tema->Tsubame->Tema staged ok, device.health ok. fw
    `1.0.0+g31a024bd`, `spiral-dizzy` @ `31a024b` (local
    commit, never pushed). Pack registry + hashes: DESIGN.md
    §8.8.
  - Round 45: code-only connect-timeout surfacing; pack data
    and all 15 hashes are identical to round 44. A user-initiated
    voice connection that has not gone live within 10 s now
    leaves via the established go_idle("CAN'T REACH MUSE")
    error display instead of spinning silently. The deadline
    lives in run_call's own loop (independent of the hatch task,
    which can be blocked inside a long connect attempt) and
    fires only while the call has never been live and the user
    has not hung up. Round 43's background retry loop is
    untouched. The timeout path has no safe on-device forced
    failure, so it stands as verified by code inspection
    against the spec — not a live forced-failure verification.
    Flashed; device.health ok, all hashes at the round-44
    baseline, stage_switch ok. fw `1.0.0+g279bdab5`,
    `spiral-dizzy` @ `279bdab` (local commit, never pushed).
    Pack registry + hashes: DESIGN.md §8.8.
  - Round 46: pack identifier rename `Liliya` -> `Lilja`
    (name string only; art data and the hash `d2259e99` are
    unchanged; internal C symbols untouched). As predicted, the
    NVS-stored active name "Liliya" matched no pack after the
    flash and the device booted on the default Tema; selecting
    "Lilja" once restored it (readback active=Lilja /
    d2259e99). Flashed; device.health ok, all other 14 hashes
    at the round-45 baseline, stage_switch with the new name
    ok in both directions. fw `1.0.0+g32f4d8f0`,
    `spiral-dizzy` @ `32f4d8f` (local commit, never pushed).
    Pack registry + hashes: DESIGN.md §8.8.
  - Round 47: code-only fix for the deterministic call-start
    failure `muse_call: no memory for call buffers`; pack data
    and all 15 hashes are identical to round 46. Diagnosis
    (boot-time heap traces): the call buffer set (~771 KB) is
    allocated lazily at press time by the local redesign
    (per-call allocation routed through the locally invented
    500,000 B bigpool arena, heap as fallback) and fit neither
    the arena remainder nor the steady-state heap (~114 KB
    free, largest 65,536). The buffer sizes themselves are
    upstream's; upstream allocates the whole set once at init
    from the heap, so the failure mode is local. Fix: rings
    shrunk (IN 6 s -> 4 s, OUT 4 s -> 3 s, DEFER 5 s -> 2.5 s;
    set ~515 KB), allocation order largest-first so the arena
    serves everything except s_pcm (16,388 B to the heap), and
    fail-fast — an allocation failure exits at once via the
    round-45 CAN'T REACH MUSE route (the 10 s timeout stays
    for genuine no-response). Trade-off: while a call is live
    the arena is nearly full, so a mid-call display.draw_file
    image can fail its arena borrow and log, as it could
    pre-fix. Flashed; boot capture clean (arena ready
    500,000), all hashes at baseline, stage_switch ok both
    ways. A physical button-press call cannot be driven
    remotely; the press-time allocation model is verified to
    the byte against the old failure, and the live call itself
    is Hayashi's natural-use confirmation. fw
    `1.0.0+g731cdd80`, `spiral-dizzy` @ `731cdd8` (local
    commit, never pushed). Pack registry + hashes: DESIGN.md
    §8.8.
  - Round 48: barge-in for voice calls; code/config only,
    pack data and all 15 hashes are identical to round 47. The
    full-duplex path already existed in source (upstream
    esp-sr AEC design) but `CONFIG_MUSE_VOICE_SOFTWARE_AEC`
    was off, forcing a half-duplex gate that discards the mic
    during playback. Enabled it (esp-sr 2.5.2; AEC allocations
    PSRAM-only; the round-47 arena budget untouched). If an AEC
    start ever lands in a transient memory dip it fails safe
    to half-duplex with a warning, never a broken call. Also
    diagnosed the in-call LISTENING/SPEAKING flap (fixed in
    round 49): the view reads the instantaneous gate, whose
    ~440 ms audible cover extends only on chunks with peak
    >= 256, so TTS pauses/underruns drop the display to
    LISTENING mid-reply. Flashed; device.health ok, hashes at
    baseline, stage_switch ok. The live barge-in test (talk
    over a reply; watch for echo self-triggering, which would
    indict the unmeasured 40 ms reference-delay calibration
    for this board) cannot be driven remotely and stands as
    Hayashi's natural-use confirmation. fw `1.0.0+g91a93596`,
    `spiral-dizzy` @ `91a9359` (local commit, never pushed).
    Pack registry + hashes: DESIGN.md §8.8.
  - Round 49: code-only in-call view hysteresis (display
    layer only, no new allocations); pack data and all 15
    hashes are identical to round 48. The SPEAKING display is
    now held while reply audio is audible plus ~1.2 s past the
    last audible playback (~1.6 s total with the gate cover),
    and is released instantly on EV_HEARD / EV_HOLD / the
    server interrupt flush, so barge-in responsiveness is not
    dulled; the raw `speaking` gate value itself is untouched.
    Flashed; boot capture clean, PSRAM steady at the round-48
    state, all hashes at baseline, stage_switch ok both ways.
    The visual verdict on a live call (pauses no longer flap;
    the view settles after a reply truly ends) is Hayashi's,
    as the flap cannot be driven or judged remotely. fw
    `1.0.0+gf2360d87`, `spiral-dizzy` @ `f2360d8` (local
    commit, never pushed). Pack registry + hashes: DESIGN.md
    §8.8.
  - Round 50: code-only memory re-budget (two commits,
    567314d + c1005bf); pack data and all 15 hashes are
    identical to round 49. (1) The connect set (393,731 B) is
    reserved once at boot and retained across disconnects —
    reconnects allocate zero large blocks, removing the
    session wedge in which every retry failed "Out of memory"
    for 10 minutes once the heap fragmented (largest block
    decayed below ~64 KB). (2) DEFER 2.5 s -> 2.0 s: the
    whole call set incl. s_pcm (483,082 B) now fits the
    500,000 B arena (16,704 B spare), so call buffers no
    longer depend on the heap. (3) MAX_MSGS 8 -> 4 halves the
    kept-replies ring (131,072 -> 65,536 B resident).
    Steady-state PSRAM free is now ~176-178 KB (was ~42-110 KB
    depending on the moment); the AEC take (145,884 B) starts
    with ~32 KB to spare. The round's self-test build also
    captured the panic site behind the earlier call-start
    crashes: StoreProhibited in esp-sr's esp_aec3_dlfft_init,
    writing through an allocation that failed under memory
    pressure before the wrapper's own NULL checks run (the
    2026-12-13 21:45 panic is consistent with the same site —
    likely, not certain). Two first-iteration changes were
    measured and reverted: an IN/OUT shrink that edited the
    dead non-compact branch, and coredump-to-UART (~69.5 KB
    resident). Verification (real device, all pass): fresh
    boot connects in 1,410 ms with no OOM; self-test AEC start
    + 9/9 arena allocations, repeated identically after 4
    stage_switch cycles; device.health ok; all hashes at
    baseline; device left on Tema. fw `1.0.0+gc1005bf7`,
    `spiral-dizzy` @ `c1005bf` (local commits, never pushed).
    Pack registry + hashes: DESIGN.md §8.8.
  - Round 51: code-only fix for the press-during-playback
    panic (calldiag3 event F); pack data and all 15 hashes are
    identical to round 50. Reproduction condition: any
    audio-path start (call tap or note long-press) while a
    voice-note reply is playing. Captured live with backtrace:
    playback still held ~36.6 KB of PSRAM, the AEC allocation
    set came up short (take 130,532 B vs ~145,890; 8,492 B
    free after) yet reported ready, and the first process run
    wrote through a NULL buffer — StoreProhibited in
    esp_aec3_dlfft_process <- muse_vstream_pop <-
    muse_aec_start <- run_call. Upstream verdict: muse_aec.c
    and muse_vstream.c are byte-identical to upstream and the
    unchecked partial failure exists in upstream source too,
    but upstream ships software AEC default-off, so the path
    is dormant there; round 48 enabled it and supplied the
    trigger. Fix: (1) an audio-start gate serialises the audio
    path — a start requested during playback waits (poll
    10 ms, up to 2,000 ms) for the cancelled reply's teardown
    to settle AND PSRAM free >= 160,000 B before run_call /
    record proceeds, at both entry points; (2) an AEC
    pre-flight refuses starts under 160,000 B free; (3) take
    verification — a take under 140,000 B destroys the set and
    fails the start (never "ready" on a partial set), plus
    handle/buffer guards as defence in depth. Round-47/50
    budgets untouched. Flashed; boot capture clean (connect
    set reserved, session in 1,512 ms, no OOM). On-device
    verification: both reproduction presses during playback
    passed (Hayashi's hands-on — the gate held, the call went
    live), device.health ok, all 15 hashes at baseline,
    active Tema. Open item: one mid-call fall occurred on
    this firmware (~03:05 JST) with NO usable record — the
    serial monitor had died silently — so its site and
    mechanism are undetermined (the event-F mechanism and a
    different site are both unproven); it did not reproduce
    in a later ~2-minute call under a verified-live capture.
    fw `1.0.0+gbe39eb1b`, `spiral-dizzy` @ `be39eb1` (local
    commit, never pushed). Pack registry + hashes: DESIGN.md
    §8.8.
  - Round 52: Lilja-only pack rebuild from Hayashi's updated
    base; pack data of the other 14 packs unchanged. The base
    differs from round 40 in exactly 4 cells, all at the hair
    top — (51,1), (52,1), (83,3), (85,4) turned transparent
    (stray pixels he removed); the descriptor is identical to
    round 40 in every field except pack_hash. **Lilja:
    d2259e99 -> 151098ed.** Incident: the builder still emits
    `.name = "Liliya"`, silently reverting round 46's rename
    in the regenerated header (artpack.select {name:"Lilja"}
    returned "unknown art pack"); the header was re-set to
    "Lilja" and reflashed — the hash does not cover `.name`,
    so 151098ed stood. Flashed (full four-image set; the
    device carried upstream bootloader/partitions from the
    paused measurement); on-device verification: Lilja =
    151098ed, other 14 exactly the round-51 baseline,
    select Lilja -> Tema readback OK, device.health ok,
    final active Tema. fw `1.0.0+gc55e65eb`, `spiral-dizzy`
    @ `c55e65e` (local commit, never pushed). Pack registry
    + hashes: DESIGN.md §8.8.
  - Round 53: barge-in restoration, part 1 (code only; pack
    data and all 15 hashes identical to round 52). Diagnosis
    (bargein-diag, source + live measurement): in the settled
    state the device idles at 144,300 B PSRAM free — below
    round 51's 160,000 B AEC pre-flight — so muse_aec_start
    refused, run_call proceeded half-duplex by design, and
    the mic gate stayed shut during playback: no-press
    barge-in was impossible, with nothing shown to the user.
    The holders: two lazy, never-freed 32,768 B reply
    buffers (the muse_review store and the muse_latest_reply
    display buffer; the session working set of ~39.7 KB
    swings on top and is not releasable). Fix: a new
    muse_review_release() reclaims the review store at call
    start (32,768 B; the store re-allocates on the next
    reply), the pre-flight is recalibrated to 152,000 B,
    the take floor is set to 144,500 B, and falling back to
    half-duplex now logs a distinct ERROR. (An arena shrink
    was dropped — the reclaim leaves ~25 KB of margin.)
    Flashed (app image only); boot capture clean, session
    up; artpack.list all 15 at the round-52 baseline,
    device.health ok. Hands-on call checks were still
    pending at the flash; they landed in the round-55
    verification below. fw `1.0.0+gfbe9a3db`, `spiral-dizzy`
    @ `fbe9a3d` (local commit, never pushed). Pack registry
    + hashes: DESIGN.md §8.8.
  - Round 54: barge-in fixes, part 2 (code only; pack data
    and all 15 hashes identical to round 53). Driven by
    Hayashi's test calls on round 53 (r59 capture): call 1's
    AEC take was 144,352 B — round 53's new 144,500 B floor
    refused it by 148 B and the call again ran half-duplex;
    call 2 had AEC ready and the server cancelled on his
    speech, yet the ~3 s queued playback was not flushed.
    Fixes: AEC_MIN_TAKE 144,500 -> 140,000 (back to the
    round-51 verified floor, still ~9.5 KB above the known
    partial take of 130,532 B), and SPEECH_STARTED in the
    reply gate now also raises FLUSH_PLAYING. Note: the
    flush edit sits in the PTT reply gate and was kept in
    place, but the hands-free immediate cut was completed
    by round 55's mic-gate change, not by this edit.
    Flashed (app image only, twice — the second build only
    refreshed the version stamp); boot capture clean;
    artpack.list all 15 at baseline, device.health ok.
    fw `1.0.0+g4ab52b6d`, `spiral-dizzy` @ `4ab52b6` (local
    commit, never pushed). Pack registry + hashes:
    DESIGN.md §8.8.
  - Round 55: barge-in fix, part 3 — the completing change
    (code only; pack data and all 15 hashes identical to
    round 54). Even with AEC ready, the mic gate was
    initialised half-duplex (gate_init(false) in run_call),
    so during playout the -55 dBFS zeroing stayed active
    and talked-over speech never reached the server VAD —
    speech_started could not fire. Fix: a gate setter +
    playout_active helper in the voice-call core; run_call
    switches the gate to full-duplex when AEC is ready and
    logs "barge-in ON"; the speaking proxy now reads
    playout_active (equivalent under half-duplex). Diff:
    3 files, +28/-1; the static check failed on the pre-fix
    tree (4 assertions) and passes 8/8 after. Flashed (app
    image only); artpack.list all 15 at baseline,
    device.health ok, PSRAM free 177,004. On-device
    verification (Hayashi's hands, r61 capture): AEC ready
    with the full-duplex gate in both test calls, THREE
    mid-call response cancellations in call B (barge-in
    works), press-during-playback tests clean — the
    round-51 regression holds. Residuals, recorded and the
    matter closed by Hayashi: the FIRST response of each
    call resists interruption (cause unverified), and the
    local playback-stop latency after a cancellation is
    not measurable on this build (neither speech_started
    nor the flush is logged). Also recorded this round:
    the capture-launch lesson — captures started with
    Start-Process from an SSH session die with that
    session; the WMI detached-launcher pattern is the
    standing route. fw `1.0.0+g4c76f426`, `spiral-dizzy`
    @ `4c76f42` (local commit, never pushed). Pack
    registry + hashes: DESIGN.md §8.8.
  - Merge-fix line: upstream muse-gadget-sdk main `6a1630e`
    (2026-12-12) merged into the local line, and all 17
    findings of the same-day whole-tree audit fixed.
    Backups first (both verified before any merge contact):
    tree tag `pre-merge-fix-20261214` at 4c76f42 plus a
    full-history bundle on the PC, and the round-55 flash
    set staged with a recovery script. The audit (Claude
    Code, opus-5-5 / medium, report-only) found Critical 0
    / High 4 / Medium 6 / Low 7 — M-01 the call set's arena
    budget unprotected with AEC taken before the call
    buffers, M-02 the AEC take check racing other tasks
    (the round-51 defect class), M-03 the shipped build
    missing the `-gadget` overlay (stacks-in-PSRAM,
    bootguard, task WDT), O-01 5.4 MB of the 8 MB PSRAM
    being code+rodata (packs 1.6 MB + CJK font 1.23 MB);
    the rounds 47-55 fixes were all confirmed in place.
    Merge: commit `84b1b173` on a scratch branch, 9
    conflicts, local behaviour winning in the call / AEC /
    pack areas; LVGL 9.5 -> 9.6 config carried via the
    tracked overlay. Fixes committed as `2b7ac14f` (+ host
    follow-up `1aefc9de`), each finding verified against
    the diff; conservative calls recorded (O-02 idle poll
    20 -> 200 ms done, socket-wake restructure deferred in
    a code comment; O-05 flash size stays 32 MB on the
    evidence; O-07's MP3 self-test gated behind a new
    Kconfig). Font subset `c2d5b4f1`: glyphs 33,024 ->
    7,112 (Hangul dropped; JIS X 0208 L1+L2 kept), font
    rodata 1,232,761 -> 287,201 B, coverage test 0 misses.
    Pack restructure `d12bb890`: bbox parts + shared base
    + deltas, RLE-compressed into a dedicated `packs`
    flash partition (packs.bin 177,547 B); only the
    active pack is decoded into PSRAM at switch (~27 ms);
    pixel identity verified (15 packs x all states,
    22,500 frames identical) and all 15 hashes unchanged.
    App image 5,640,192 -> 3,084,288 B; steady PSRAM free
    ~150 KB -> ~2.0 MB. A host-suite catch before flashing:
    an owner change would have erased the new packs
    partition — `packs` was added to MUSE_KEEP_PARTITIONS.
    Complete set flashed (5/5 digests), 240 s boot capture
    clean, session up in 6.1 s; `spiral-dizzy` moved to
    d12bb890 only after the verified flash. fw
    `1.0.0+gd12bb890` (local commits, never pushed).
  - Face-takeover regression (found on the merged build's
    first boot): upstream PR #665's face_look fetch stored
    the account-avatar picture, and the pre-existing
    first-picture rule flipped the UNSET face pick to
    AVATAR — the picture face took the display over the
    pixel pack. Not NVS loss (the pick had simply been
    UNSET all along, harmless while no picture was ever
    stored). Hayashi re-selected the pixel face manually
    (pick=PIXEL persisted in NVS); a controlled reboot
    verified the picture no longer retakes the display.
    The build-time default itself is fixed in the next
    entry. Related measurement, paused by Hayashi the
    same day: pristine upstream 6a1630e on this board has
    NO realtime call feature (MUSE_REALTIME_VOICE is
    experimental and default-off upstream; tap-to-call is
    this line's own delta), idles at ~3,282 KB PSRAM free
    vs the local line's ~176 KB at the time, and presses
    during reply playback only interrupt (no panic — the
    round-51 AEC defect is dormant upstream, AEC being
    default-off there). The deciding third arm (upstream
    + REALTIME_VOICE + SOFTWARE_AEC) was not run.
  - Pixel-default fix (commit `b90fdbe9`): in this line an
    UNSET face pick now resolves to PIXEL in
    face_pick_after_store() — upstream's avatar fetch and
    store behaviour is untouched, it just can no longer
    take the display. The host check was updated first and
    recorded failing on the pre-change build (exactly the
    UNSET case). Verified on device from a true fresh
    state (the mg_face NVS keys erased in a read-back
    image, hash-verified on write-back): the avatar was
    fetched and stored as upstream intends, the log read
    "the first picture picked the pixel face", no
    takeover, and the next boot read "face pixel
    (picked)".
  - Speech-end freeze fix (commit `2501b0be`): after a
    reply finished speaking, the green ring stayed at the
    brink and the motion did not switch for seconds.
    Cause: turn completion (EV_DONE) waits for 3 s of
    event quiet, and the turn branch refreshed that clock
    on EVERY agent.status event with no chat
    discrimination, while upstream #661's presence feature
    relays other chats' status events onto this
    connection — so the wait stayed open whenever the
    agent was active elsewhere (confirmed behaviourally
    under capture: content complete, no "turn done" for
    the remaining ~294 s while the agent worked on; the
    end-path code itself is byte-identical to round 55).
    Fix: in on_event's P_WAIT_REPLY status branch, only
    the turn's OWN chat status events (is_thread matching
    the turn's side_used) may refresh the settle clock /
    agent_busy; foreign status events are ignored by the
    turn (the presence handler above still consumes them
    for the face). An on-device DIAG build proved the
    classification matches the real event shapes. Typed
    turns still end via the designed 300 s text busy-hold
    (the side chat's run sends no closing busy=0 on this
    channel — pre-existing, identical on round 55, left
    alone). Complete set reflashed (5/5 digests);
    device.health ok, PSRAM free 2,472 KB, packs.bin at
    baseline. `spiral-dizzy` moved to 2501b0be — the
    current shipped line. fw `1.0.0+g2501b0be` (local
    commits, never pushed). Still owed by Hayashi's
    hands: the voice-note ring/motion release timing on
    this build, a live barge-in check on the merged call
    path, and the subset-font no-tofu check. Pack
    registry + hashes: DESIGN.md §8.8.
