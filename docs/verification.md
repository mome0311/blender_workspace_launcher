# M0 事前確認の結果

環境: クラウド (Ubuntu 24.04)、Blender 5.2.6 LTS + Xvfb + ソフトウェア描画。5.3 の L3 は未実施。

V2 / V3 / V5 / V7 は模擬アドオン (`tests/fixtures/addons/`) で確認し、その後に V3 / V4 / V6 / V7 を実物 (Maya Workflow Kit `45ed7f2`、Nemo Kit `e04cbe1`、ユーザーの許可を得て `fetch_addons.sh` で取得) でも確認しました。

## 結果

| # | 結果 | 内容 |
|---|---|---|
| V2 | **NG (模擬)** | 変更したキーは、切り替えで失われる。M1 に退避機能が必要 |
| V3 | OK (実物) | レイヤーのあるコンポ、Edit Mode、再生中の往復でクラッシュなし。内容と状態は維持 |
| V4 | OK (実物、注意点あり) | `load_post` なしで代表キーは単独時と同じ。見た目の混入と Nemo の例外あり |
| V5 | OK (模擬) | ステータスバー追記と Ctrl+Alt+Shift+W は、両方の状態で使える。標準キーとの重複なし |
| V6 | 計測済 (実物) | 起動の追加は約 7 秒、切り替えは 1 秒未満 |
| V7 | OK (実物、条件あり) | 選択画面の表示前に Managed を外す必要がある |

## V2: キー設定の変更

アドオンのキーを「F5 → F7 に変更」「F6 を無効化」「F8 を手動で追加」して確認しました (`v2_probe.py`)。

| 操作 | 結果 |
|---|---|
| 変更して保存 → 再起動 | 残る |
| 無効化 → 画面更新 → 有効化 | **消える** (変更と無効化は初期値に戻り、追加キーは設定値が空になる)。保存の有無は関係ない |
| 無効化と有効化を同じタイマー処理内で実行 | 1 回目は残る。通常の切り替えには使えない |
| 無効化 → **保存せず**再起動 | 残る (ディスク上は無事) |
| 無効化 → Preferences 保存 → 再起動 | **消える** |
| 無効化 → 有効化 → 保存 → 再起動 | **消える** |

- Preferences の Auto-Save は既定で ON のため、実使用では終了時に消失が確定します。
- 設計書 2 章の「起動時はいったん全部有効になり、対象外を外す」も同じ経路です。
- レビュー側の試作 (M0-r1): 退避して適用し直す方式は、模擬と実物の Nemo Kit で 10 往復して変更が保たれました。対策は設計書 7.2 です。
- `v2_keymap.py` はこの要件を判定するテストで、**現在は失敗します** (M1 で通す対象)。1 回目で失敗するため、再起動後の段階 (引数 2 / 3) は未実行です。

## V3: Edit Mode と再生中

`v3_modes.py`: Edit Mode のまま、また再生中に 20 往復。クラッシュなし、モードと再生状態は維持されました。

- 常駐モーダル 3 件を動かしたまま無効化すると、同じ処理内でも 1 秒後でも `None` が 3 件残り、次の入力で消えます (模擬で再現)。
- 再生中はタイマーのイベントで `None` が片付きます。前回再現できなかった原因はこれです。
- 画像: [v3_play.png](verification/v3_play.png)

## V5: メニューとショートカット

`v5_menu.py` (M1 レビュー後に削除。ショートカットは廃止)。画像: [Maya 役](verification/v5_wl_mock_maya.png)、[Nemo 役](verification/v5_wl_mock_nemo.png)、[トップバー置換時のステータスバー](verification/v5_wl_mock_nemo_bars.png)

## V7: 起動時の選択ダイアログ

`v7_dialog.py` と `wl_mock_chooser`。Preferences で有効なアドオンの `register` からタイマーを登録し、`invoke_props_dialog` を呼びました。

| 確認 | Splash 有効 | Splash 無効 |
|---|---|---|
| タイマー 0 秒 / 1 秒で表示される | OK | OK |
| Enter で Start | OK | OK |
| Esc で Cancel | OK (Splash は残り、2 回目の Esc で閉じる) | OK |
| クリックで項目を選んで Start | OK (ダイアログが Splash の上に出る) | OK |

- ダイアログはマウス位置に出ます。位置が画面の隅 (起動直後の 0,0) だと、**Start / Cancel ボタンが見えません** ([画像](verification/v7_dialog_corner.png))。呼び出しの前に `window.cursor_warp()` で中央へ移すと、0.1 秒後の表示でも全体が中央に出ました。
- 両立するため、7.1 の代替案 (`WM_MT_splash` への追記) は不要と考えます。
- Start の後も Splash は開いたままです ([重なった状態の画像](verification/v7_dialog_splash.png))。
- 未確認: 実機 (Windows / macOS) の `cursor_warp`、初回起動の Quick Setup 画面との重なり、Preferences 画面から本拡張を有効にした直後の表示、Splash を開いたままの実物アドオンの切り替え。

## 実物での確認

`WSL_REAL=1` で実行します (`real_addons.py`、`v7_dialog.py`)。

### V3 / V4 (`real_addons.py v34`)

- Nemo のコンポ (`Motion` / `Comp 1`、Solid・Text・Rectangle の 3 レイヤー) を表示したまま 10 往復 (停止中 3、再生中 7)。レイヤーは残り、その後の追加もできました。
- Maya の画面の Edit Mode で、停止中と再生中に 5 往復ずつ。モードと再生状態は維持されました。
- 往復後の Nemo の V / W / F9 と Maya の W / E / R は、単独時と同じツールになりました (判定はアクティブツールとモーダル。F9 は結果が変わらないキーのため、弱い確認です)。
- 画像: [往復の前後](verification/real_v34.png)、[Edit Mode](verification/real_maya_edit.png)

見つかった点:

1. **見た目の混入**: 往復後の Maya の画面は、Nemo のテーマが残り Tool Box の表示が変わります (設計書 1 章の衝突 3。M1 の `appearance.py` の対象)。
2. **画面の重複**: `Motion` を表示中に `allset.switch_mode(mode='MAYA')` を呼ぶと `Maya-style.001` が増えました。割当済みの画面がある場合は、`enter_operator` を呼ばずに表示する必要があります (5 章の手順 8 のとおり)。
3. **Nemo の例外**: `'Window' object has no attribute 'global_areas'` (Blender 5.2.6)。Nemo 単独の初回でも出ます (`docking.py`)。無効化→有効化の後は別の経路 (`zones.py` → `largeurs.py`) で毎回出て、列幅の調整が中断されます。画面上の崩れは確認していません (`real_addons.py solo`)。原因は `Window.global_areas` が Blender 5.3 で追加された API で 5.2.6 にないことです (`docking.py:316`、`largeurs.py:82`。レビュー側で確認)。
4. `nemo_kit.start('INVOKE_DEFAULT')` は確認ダイアログを出します。試験では `EXEC_DEFAULT` を使いました。

### V6 (`real_addons.py v6`、各 3 回)

| 項目 | Maya | Nemo |
|---|---|---|
| 単独の初回の有効化 | 3.3〜5.2 秒 | 3.8〜5.3 秒 |
| 往復中の有効化 | 0.20〜0.51 秒 | 0.10〜0.25 秒 |

`v6` の 2 回目は Maya が 0.01〜0.02 秒でしたが、Maya モードに入る前の値なので、往復中の値を使ってください。起動から最初の操作までは、アドオンなし約 0.9 秒、両方有効で 8.1〜8.6 秒でした (各 3 回。計測スクリプトは使い捨てで、リポジトリにはありません)。ソフトウェア描画の値で、実機とは異なります。

### V7 (実物 2 つを有効にして起動)

- そのまま表示すると、**Maya の初回 Welcome ダイアログが上に重なり、入力を奪います** ([画像](verification/real_v7_welcome.png))。
- 表示の直前に Managed を無効化すると (7.1 の手順 1、`WSL_DISABLE_FIRST=1`)、Welcome は出ず、Splash の有効 / 無効の両方でクリック・Enter・Esc が効きました。
- 未確認: Maya を選んで有効化した後に Welcome が出るか (往復の試験では出ていません)。

## 設計に反映してほしい点

- **トップバーの再描画** (5 章の手順 7): `screen.areas` の `tag_redraw` はトップバーに届かず、`draw` が戻っても古い表示が残ります。`redraw_timer` でも変わりませんでした。`preferences.view.ui_scale` の再代入で更新できます (`is_dirty` は元に戻す)。
- L3 は起動直後の Splash がキー入力を受けるため、最初に ESC を送ります。

## 再現手順

```bash
tools/setup_blender.sh
tests/gui/run.sh tests/gui/smoke.py          # OK (キー、タブのクリック、画像保存)
tests/gui/run.sh tests/gui/v3_modes.py       # OK
tests/gui/run.sh tests/gui/v2_keymap.py 1    # FAILED (上記 V2)
tests/gui/run.sh tests/gui/v2_probe.py plain # 記録のみ。再起動をまたぐ条件は WSL_USER_RESOURCES を共有

# V7。prep-on / prep-off で Splash を保存してから、同じ設定で実行する
export WSL_USER_RESOURCES=$(mktemp -d)
tests/gui/run.sh tests/gui/v7_dialog.py prep-on
WSL_CHOOSE_DELAY=1 tests/gui/run.sh tests/gui/v7_dialog.py enter
WSL_CHOOSE_DELAY=1 tests/gui/run.sh tests/gui/v7_dialog.py look    # Esc
WSL_CHOOSE_DELAY=2 tests/gui/run.sh tests/gui/v7_dialog.py center 675,442 755,343
WSL_WARP=1 WSL_CHOOSE_DELAY=0.1 tests/gui/run.sh tests/gui/v7_dialog.py look
# Splash 無効は prep-off にした別の設定フォルダーで、同じ 4 行を実行する
```

実物を使う確認:

```bash
tools/fetch_addons.sh
export WSL_REAL=1
tests/gui/run.sh tests/gui/real_addons.py v34
tests/gui/run.sh tests/gui/real_addons.py solo
tests/gui/run.sh tests/gui/real_addons.py v6 maya   # nemo も同様
export WSL_USER_RESOURCES=$(mktemp -d)
tests/gui/run.sh tests/gui/v7_dialog.py prep-on     # prep-off は別のフォルダーで
WSL_DISABLE_FIRST=1 WSL_WARP=1 WSL_CHOOSE_DELAY=3 tests/gui/run.sh tests/gui/v7_dialog.py center 675,442 755,343
```

画像の出力先は `tests/gui/out/` (git 管理外) で、レビュー用の画像だけ `docs/verification/` に置いています。

---

# M1 の確認結果 (切替エンジン)

| 完了条件 | 結果 |
|---|---|
| Maya-style と Motion がある状態で往復してもワークスペースが増えない | OK (L3 実物、5.2 / 5.3) |
| 10 往復で残留 0、ハンドラとキーの数が増えない | OK (L2 模擬、L3 実物。5.2 / 5.3) |
| 両アドオンの設定とシーンのプロパティが残る | OK (L3 実物) |
| キー変更が 10 往復、無効のままの保存、再起動 2 回の後も残る | OK (L3 模擬・実物、5.2 / 5.3)。Maya は標準 operator に付けたキーがなく、標準キーは Nemo と模擬で確認 |
| register の例外で Blender へ戻る / 片付け漏れを検出 | OK (L2) |
| 見た目が Maya で戻り、Nemo で再び適用される | OK (L2、L3 実物)。[画像](verification/m1_roundtrip.png) |
| Shared は無効化されない / `known.py` が空でも通る | OK (L2) |

```bash
tests/run_l2.sh                                  # L1 + L2 (bpy 5.2.6 / 5.3.1)
export WSL_USER_RESOURCES=$(mktemp -d)           # v2_keymap は同じ設定で 1 → 2 → 3
tests/gui/run.sh tests/gui/v2_keymap.py 1        # WSL_REAL=1 で実物
unset WSL_USER_RESOURCES
WSL_REAL=1 WSL_TIMEOUT=600 tests/gui/run.sh tests/gui/m1_roundtrip.py
tests/gui/run.sh tests/gui/m1_load.py
BLENDER=$PWD/.tools/blender-5.3/blender tests/gui/run.sh ...   # 5.3 本体
```

## 実装中に分かったこと

1. **クラッシュ**: 登録解除済み operator を指すキー項目の `properties` を読むと、Blender 5.2.6 が落ちます。`keymap_edits.spec` は登録されている operator だけ読みます。
2. **起動時の整理**: 全部読み込まれた状態で Maya だけを外すと、実物の Nemo の解除が後で失敗します (`Unable to remove ... AK_T_puppet`、再有効化も失敗)。起動時は読み込みと逆順に全部外してから、対象を入れ直します。両方のプロファイルに入るアドオンを残す場合は、同じ問題が起こる可能性があります (未確認)。
3. **Maya モードのステータスバー**: 本拡張の追記は表示されません。トップバー右側にも置いて補います (独自のショートカットは設けません)。
4. **Blender 5.3.1**: Nemo の `global_areas` 例外は出ません。
5. Maya を外した後に Nemo を入れると、`modal_operators` の `None` により Nemo が `AttributeError: 'NoneType' ... bl_idname` を出します (10 往復で 11 回、設計書 1 章の 6)。

## 設計との違い

- `footprint.py` は Blender プロファイルの基準との比較ではなく、所有者 (`__module__`) で判定し、標準キーの無効化だけ有効化前との差分を見ます。テーマと Preferences は `appearance.py` が扱い、ワークスペース名は採取しません。

## 未確認

- レンダー中の待機と中止。モーダル操作中の中止と "Not enabled in Preferences" はレビュー側で確認済み (M1-r1)。
- `enter_operator` の実行から 60 秒を超えて作られたワークスペースの割当 (M2 の `watch.py`)。

## M1 レビュー 1 回目の修正

| 指摘 | 対応 | 確認 |
|---|---|---|
| P1 Maya モード中の初回設定で Nemo が使えない | 無効化で復活したツールを除去。初回設定も起動時と同じ逆順 | `m1_setup.py` (実物) |
| P2 .blend 指定の起動で割当が無視される | 起動時は表示中の割当を優先 | `m1_blend.py` (模擬) |
| P2 失敗時に Blender の見た目が失われる | 失敗時は必ず基準 + Blender の差分 | `test_engine.py` |
| P2 `Maya-style.001` が増える | `workspace_names` と同名の未割当を使う | `m1_setup.py` (実物) |
| P2 描画ごとに大きな JSON を読む | 描画は小さな `summary` だけを読む | L2 |
| P2 ショートカット廃止、トップバー右側 | 対応 | `m1_setup.py` で 3 状態のメニューをクリック |

`m1_setup.py` のクリック座標 (1600x900) は引数で渡します:
`nemo=1568,12,1531,57 maya=1448,886,1480,862 blender=1564,888,1532,821`

P3 の 3 件は M2 で対応します。

## M2 起動時の選択、ワークスペース連動、UI

Blender 5.2.6 LTS と 5.3.1、実物の Maya / Nemo (固定コミット)、Xvfb 上の L3。L2 は bpy 5.2.6 / 5.3.1 で 16 件が通ります。

| 完了条件 | 結果 | シナリオ |
| --- | --- | --- |
| Blender プロファイルで "Maya-style" / "Motion" のタブを押すと切り替わる。保存して開き直しても同じ | OK | `m2_tabs.py launcher` |
| 代表キー (Maya: W/E/R、Nemo: V/W/F9) が単独時と同じ | OK。F9 はレイヤーのキーの補間の変化で比較 | `m2_tabs.py` |
| 起動 → 選択画面で選んだプロファイルで始まる。Esc は Blender のまま | OK | `m2_startup.py first/esc/always` |
| "Always Start with This" の次の起動と、.blend 指定の起動では画面が出ない | OK | `m2_startup.py auto/blend` |
| 案内に従うだけで Maya / Nemo の Profile ができ、選択画面に進む | OK。Preferences を開いて有効にした直後も OK | `m2_startup.py first/prefs` |
| Maya の Welcome が出ても操作不能にならない | OK (Maya を選んだ後に W/E/R が動く) | `m2_startup.py first` |
| Splash を開いたままでも選択できる | OK | `m2_startup.py always` |
| startup.blend のハッシュが変わらない | OK | `m2_startup.py` |
| レンダー中の切替要求は 5 秒で中止し、アドオンを変えない | OK (Cycles のレンダー中) | `m2_ui.py` |
| 割当、Auto Switch の ON/OFF、複製したワークスペースへの割当 | OK | `m2_ui.py` |
| 本拡張を入れ直しても Nemo に Restart Required が付かない | OK | `m2_reinstall.py` |

画像: `docs/verification/m2_*.png` (初回設定、選択画面、Maya、Nemo、メニュー、Preferences)。

M2 でメニューの項目とアイコンが増えたため、`m1_setup.py` の座標は `nemo=1568,12,1415,147 maya=1448,886,1290,862 blender=1564,888,1415,821` になりました。

### M1 の P3

- 切替中の想定外の例外は Blender プロファイルに確定させる (L2)
- Blender プロファイルの行き先は、直前に使った未割当のワークスペース、次に Layout
- 残留の掃除では標準 operator のキーを削除せず、報告だけにする
- 本拡張の無効化で、有効化前のキーの記録を消す (L2、L3)
- 中止した起動時の整理は、次の要求に引き継ぐ (L2)
- 右上と右下のメニューにアイコンを付ける

### 分かったこと

- Maya モードのトップバーにはワークスペースのタブがないため、Maya から他へはメニューで切り替えます。
- Nemo の "Motion" は startup.blend に保存しないので、Nemo で起動するたびに Nemo 自身の確認画面が出ます (Nemo の "Always start this way" を使わない場合)。画面の中央に出るようにしました。
- 選択画面は、ポインタが "Start Workspace" の欄にある状態で Enter を押すと、Start ではなく欄が開きます (Blender の標準の動き)。

### 未実施

- 複数ウィンドウでの監視 (最後に変わったウィンドウに合わせる)
- メニューの "Choose Workspace…" / "Profile for This Workspace" と、F3 検索からのクリック操作 (operator は直接呼んで確認)
- Preferences のボタンのクリック (追加・アドオンの割当・削除は L2 で operator を確認。名前の変更と並べ替えは model の L1 のみ)
- 実機の GPU / 高 DPI での、ダイアログの位置

## M2 レビュー 1 回目の修正

| 指摘 | 対応 | 確認 |
|---|---|---|
| P2 使用中の Profile を削除すると見た目が Blender 側に固定される | `active` を書き換えずに Blender への切替を要求する | L2、`m2_prefs.py` |
| P2 Blender の行の Start Workspace が無視される | `blender_start_workspace` に保存する | L1、L2 |
| P2 Nemo の Create で `after_keys` が戻る | 2 回目からは `EXEC_DEFAULT, look=False, keys=今の値`。`cursor_warp` は確認画面を出すときだけ | `m2_startup.py always/auto` (再起動後に確認画面なし、`after_keys` と見た目が残る、startup.blend 不変) |
| P3 初回設定の画面が起動のたびに出る | 1 回だけ出す | `m2_once.py` (5.2) |
| P3 右の欄に見出しがない | "Profile" / "Start Workspace" を追加 | `m2_choose.png` |
| P3 operator の中で `release` が有効化する | タイマーから実行する | L2 |
| P3 例外の後にメニューと表示が古い | 追記し直しと再描画を呼ぶ | 未確認 (例外の経路自体は L2) |
| P3 中止を引き継いだ切替が "Last Used" に残らない | ユーザーが選んだ切替は記録する | L2 |

追加で見つけて直したもの: "Rename Profile" の画面に内部の Profile ID の欄が出ていました。

Preferences の並べ替え・名前変更・使用中の Profile の削除は、`m2_prefs.py` の画面クリックで確認しました (1600x900。座標は 5.2 が `down=812,166 rename=754,166 remove=841,166 field=693,157 ok=709,126`、5.3 は `field=693,196 ok=708,165` に変わります)。選択画面の座標は 5.2 と 5.3 で異なり、`m2_startup.py` がバージョンで切り替えます。

M2 の節の「未実施」のうち、複数ウィンドウ、メニューのクリック、F3 検索はレビュー側が確認しました。今も未実施なのは、Preferences の "Add Profile" / "Add Add-on" のクリック、Nemo の確認画面を取り消した後にもう一度出ること、実機の GPU / 高 DPI での表示です。

## M3 基準の見た目と起動ファイル

Blender 5.2.6 LTS と 5.3.1、実物の Maya / Nemo。L2 は 24 件、`m1_*` / `m2_*` / `v2_keymap` の回帰も両版で通ります (`m3_look.py` 追加後に実行)。

| 完了条件 | 結果 | 確認 |
| --- | --- | --- |
| プロファイル別の見た目が再起動後も保たれる | OK | `m3_look.py prep/check` |
| 基準を取り直せる | OK。Blender と使用中のプロファイルは今の見た目になり、他は変えてある項目だけを保つ | L1、`m3_look.py check` (operator を直接呼んで確認) |
| startup.blend の復元が動き、復元前の現物も残る | OK。選択画面のボタンと確認画面をクリック | L2、`m3_look.py overwrite/restore/after` |
| M2-r2 P3: 後からアドオンを入れると案内が 1 回出る | OK | L1、`m2_once.py` |

`m3_look.py restore` の座標は、5.2 が `button=650,285 ok=586,223`、5.3 が `button=649,486 ok=594,486` です。
上書きは `wm.save_homefile()` で再現しました (Nemo の "Always start this way" と同じ保存)。

画像 (前 → 後): `m2_choose.png` → `m3_choose_changed.png` (上書きを検知した選択画面)、`m2_menu_blender.png` → `m3_menu_setup.png` (Profile がないときのメニュー)、`m3_preferences.png`。

### 設計の解釈 (確認してください)

- 基準の取り直しでは、他のプロファイルの差分をそのまま持ちます。初回の基準が Nemo 色だった場合、差分が空の Nemo は新しい基準の色になります (Nemo 側で見た目を適用し直すと戻ります)。
- 上書きの検知は「前回の起動から内容が変わった」で判断するため、利用者が自分で "Save Startup File" した場合も 1 回出ます。"Start" を押すと次の起動からは出ません。
- 本拡張を入れる前に上書きされていた場合は、控えがないので戻せません。

### 未実施

- "Set Current Look as Base" と Preferences の "Restore Startup File…" のクリック
- 実機の GPU / 高 DPI

## M3 レビュー 1 回目の修正

| 指摘 | 対応 | 確認 |
|---|---|---|
| P1 戻した内容が、次の上書きで控えから消える | `restore()` の最後で控える。同じ内容の控えは、複製せず最新にする | L2 |
| P2 知らせる前に 2 回変わると、戻り先がずれる | `startup_changed` の間は `startup_previous` を保ち、その控えは整理しない。元の内容に戻れば知らせない | L2 |
| P3 Ask 以外だと上書きに気づけない | メニューに "Restore Startup File…" を出す | `m3_look.py menu` |
| P3 Preferences の描画で毎回ファイル全体を読む | 更新日時とサイズが同じなら前の結果を使う | 未計測 |
| P3 確認画面にどの控えかが出ない | 控えの日時と、今のファイルも控えに残ることを表示 | `m3_restore_confirm.png` |

L2 は 26 件、`m3_look.py` (`menu` を追加) は 5.2 と 5.3 で通ります。今回は `m1_*` / `m2_*` の L3 は再実行していません。
`m3_look.py restore` の座標は、5.2 が `button=650,285 ok=585,199`、5.3 が `button=649,486 ok=594,486` です。
画像 (前 → 後): `m3_choose_changed.png` → `m3_menu_restore.png` (メニュー)、`m3_restore_confirm.png` (確認画面)。

## M3.5 選択画面を Splash 風にする

Blender 5.2.6 / 5.3.1、実物のアドオン、Xvfb 1600x900 での結果です。

| 完了条件 | 結果 | 確認方法 |
|---|---|---|
| 中央に出る。倍率 1.0 / 1.25 / 1.5 で左右 1px 以内・上下 5px 以内 | OK。上下は 190/188、140/144、76/75。左右は 1.0 と 1.25 で同じ。1.5 (D3) は `measure.py` が 246/243 と出すが、画素を読むとパネルは左右 245px | `m35_center.py start`、`measure.py` |
| Workspace の各行の中央と右端で始まる | OK | `m35_start.py pick` |
| 強調中の行のスクショだけ明るい (3 つ / 4 つ) | OK。画素で確認 | `check_bright.py` |
| 入口はステータスバー左端の同じ位置に 1 つ。狭ければアイコンだけ、`show_statusbar` を切るとトップバー右側 | OK | `m35_entry.py` |
| 作業中の画面から切り替えられる。使用中の行は閉じるだけ | OK | `m35_work.py` |
| 閉じる / 行を選ぶ / New File / Recent Files / Open… / 無効化の後に帯・タイマー・描画が残らない | OK。無効化は作業中の画面で確認 | `m35_start.py close/show/pick`、`m35_work.py` |
| 起動後に `show_splash` と `is_dirty` が元のまま。Splash を切った設定も変わらない。見た目の差分に `show_splash` が混ざらない | OK | `m35_start.py pick/off` |
| 絵がない / 帯が収まらない / Splash を切っている場面でも選べる | OK (D2 / D3 / 中央の一覧) | `m35_start.py first/off`、`m35_center.py start 1.5` |
| `bpy.data.images` に画像が残らない | OK | `m35_start.py`、`m35_work.py` |
| M1〜M3 の回帰 | OK。L2 は 26 件ずつ | L2、`m1_*`、`m2_*`、`m3_look.py`、`v2_keymap.py` |

画像 (前 → 後): [M2 の選択画面](verification/m2_choose.png) → [起動時の画面](verification/m35_start.png)。
ほかに [D2](verification/m35_start_d2.png)、[D3](verification/m35_start_d3.png) (赤紫は測定用の代わりの絵)、[作業中の画面](verification/m35_work.png)、[入口のメニュー](verification/m35_entry_menu.png)。

### 実装で分かったことと、設計との違い

- ポップアップは `ui_scale` の再代入では描き直されません (`draw` が呼ばれない)。10 章の「画像を差し替えて再代入」では明るさが切り替わらないため、同じアイコンの画素を書き換えてから再代入しています。
- ポップオーバーはボタンの文字を中央に寄せるので、行は空白で右を埋めた左寄せにしています。標準の Splash の `draw` は、layout を包んで同じ行にしています。
- 最近のファイルは `template_recent_files` ではなく `recent-files.txt` を読みます (5.3 の Project Files も Recent に並びます)。
- "Always Start with This" はプロパティではなく operator です。押すとパネルが閉じるので、帯を残して出し直します。
- 自分で撮れないプロファイルの板は、画面の形のアイコンと名前です。
- 切替前の「操作中」の判定から、本拡張の見張り役 (modal) を除いています。

### 制限と未確認

- 1600px・倍率 1.0 では、Maya の行の Script Editor と履歴が隠れます (10 章の制限。README を作るときに載せます)。
- Xvfb では `screen.screenshot` が真っ黒になるため、Splash の絵の撮影は X 側の画像に差し替えて確認しました。**実機での撮影は未実施**です。
- 実機の GPU と高 DPI は未実施です。
- 帯の絵の部分を押すと、画面が閉じるだけです (Esc と同じ)。
- 矢印キーで行を動かしたときは未実施です。ポインタの位置だけを見る作りなので、明るい画像は変わらない見込みです。
- Maya の Welcome との重なりは、画面を閉じてから切り替えるため起きない作りです。画像での確認はしていません。
- 3D Viewport 以外のエディターに帯が重なる場合は未確認です。

## M3.5 レビュー 1 回目の修正

5.2.6 / 5.3.1、実物のアドオン、Xvfb 1600x900。

| 指摘 | 直し方 | 確認 |
|---|---|---|
| P2-1 サイドバーがスクショを隠す | 同じエディターのすべての region に帯を描く | `m35_start.py prep sidebar=1` → `pick`、`check_bright.py` |
| P2-2 `WINDOW_DEACTIVATE` で絵だけ消える | 閉じたとみなさない | `pick … deactivate=1` |
| P2-3 絵が壊れていると何も出ない | `show_start` の失敗は片付けて絵を消し、中央の一覧にする。`_open` と出し直しも例外で片付ける。絵は一時ファイルから `os.replace` | `break kind=cut/zero` → `broken` → `first`、`fail` |
| P3 後から有効にしたときは撮らない | 起動時は `register()` の後に起動ファイルの `load_post` が来ることで見分ける | `later` |
| P3 最近のファイル | 5 件そろったら調べるのをやめる | 試験はしていない (コードの確認のみ) |
| P3 `m35_start.py prep` | 入る操作ありにした | 上の各段階 |
| P3 "Open…" の行のずれ | 空白を減らしても直らないため、そのまま | 画像で確認 |

画像 (前 → 後): [レビューの画像](reviews/M3.5-r1.png) → [サイドバー](verification/m35r1_sidebar.png)、[切替の後](verification/m35r1_deactivate.png)。

`WINDOW_DEACTIVATE` はイベントの模擬です。実機で別のアプリへ切り替える確認、実機の撮影と GPU は未実施です。

## M4 新しいアドオンの判定

5.2.6 / 5.3.1、実物のアドオン、Xvfb 1600x900。

### 作ったもの

- `analyze.py`: `Analyze` と結果のダイアログ (Add to New Profile / Add to Existing Profile / Keep Shared)。
- 判定は 9 章の 4 条件だけです (`model.judge`、`footprint.chrome/replaced`、`engine._analyze`)。
- 案内は 2 か所です。ステータスバーのメニューの "Analyze New Add-on…" と、Preferences の "New: …" の行。本拡張を入れた時点で有効だったアドオンは "New" にしません。
- "Analyze Add-on…" (Preferences) は、どのアドオンでも手動で調べられます。
- Analyze の後は、有効かどうか、見た目、キー変更を元に戻します。
- P3: `show_start` が失敗した後に Splash の絵を消せなくても、中央の一覧に進みます。

### 完了条件

| 条件 | 結果 | 確認 |
|---|---|---|
| 両アドオンが "Customizes Workspace" | **使った後は OK。入れた直後は判定されない** (下記) | `m4_real.py used` / `fresh` |
| 普通のアドオン (模擬) は判定されない | OK | L2 `test_analyze_judges_and_restores` (`wl_mock_plain`) |
| `known.py` にない模擬アドオンを案内から入れて切り替えられる | OK | `m4_guide.py item=106,56 ok=736,292 row=83,126` (5.3 は `ok=745,450`) |
| Analyze の後、有効・見た目・キー数が元のまま | OK | L2、`m4_real.py` |

画像 (前 → 後): [案内が出たメニュー](verification/m4_before_menu.png) → [プロファイルができたメニュー](verification/m4_after_menu.png)。[結果のダイアログ](verification/m4_result.png)。

回帰: L2 は 33 件ずつ通過。M1〜M3 の L3 (`m1_*`、`m2_*`、`v2_keymap.py`) は両版ですべて OK です。M3 と M3.5 の L3 (`m3_look.py`、`m35_*`) は M4 では実行していません。

### 実物の判定の内訳 (設計担当への相談)

| 状態 | Maya Workflow Kit | Nemo Kit |
|---|---|---|
| 入れた直後 (Profile なし) | 理由なし | 理由なし |
| 両方を使った後 | 描画の置換、標準キーの無効化、同じキー 191 組 (5.3 は 194) | 同じキー 191 組 (5.3 は 194) だけ |

- Maya Workflow Kit は、`maya_mode` が既定で OFF です。有効にしただけでは何も変えません。
- Nemo Kit はボタンを押すまでテーマを変えません。同じキーの条件は、相手が Profile に入っていないと成り立ちません。
- 9 章の「判定に漏れても手動で Profile に入れられる」の範囲と考え、条件は足していません。入れた直後も判定させる場合は、「`known.py` にあれば Customizes Workspace」を 9 章に足す案があります。

### 制限と未確認

- Analyze はアドオンを一度外すため、外しきれないアドオンには "Restart Required" が付きます。
- 有効化の後に 1 秒より遅れて行う変更は、判定に入りません。
- "Add to Existing Profile" と "Keep Shared" はダイアログの画面操作では未実施です (L2 で operator を実行)。
- Preferences の "New: …" の行は、画像では確認していません。
- 5.2.6 で `m4_real.py used` を実行すると、Nemo Kit のコードが `Window.global_areas` の `AttributeError` を出します。本拡張なしでも出るかは未確認です。
- 実機の GPU と高 DPI は未実施です。

## M4 レビュー 1 回目の修正

5.2.6 / 5.3.1、実物のアドオン、Xvfb 1600x900。

| 指摘 | 直し方 | 確認 |
|---|---|---|
| P2-1 Nemo の置き換えを見落とす | `draw` そのものが別の関数になったかも見る。`*_PT_tools_active` の `tools_from_context` も比べる | L2 `test_replaced_draw_that_keeps_draw_funcs`、`m4_real.py` |
| P2-2 「同じキー」の数が変わる | 外す直前と、比べる相手が有効なときに数え直して記録に足す | `m4_real.py used` (使用中の Nemo も同じキー 191 / 194 組) |
| P2-3 既知のアドオン | `known.py` にあれば理由に加える。名前の初期値は Maya / Nemo | L2 `test_known_addon_is_reported`、`m4_real.py` |
| P3 | 「調べても分かりません」と "Restart Required" をダイアログに表示 | 画像では未確認 |
| P3 増えたワークスペースが残る | 未対応 (M5 の README に書きます) | |

完了条件: `m4_real.py fresh` / `used` で Maya と Nemo は判定され、Node Wrangler と Rigify は判定されません (両版)。Rigify は Analyze で残留が出ます (レビューの記載と同じ)。

画像 (Nemo を入れた直後、前 → 後): [修正前](verification/m4r1_before.png) → [修正後](verification/m4r1_after.png)。

## 実機の不具合 1 (F1〜F4)

5.2.6 / 5.3.1、実物のアドオン、Xvfb 1600x900。**実機 (Windows) では未確認**です。

| 項目 | 直し方 | 確認 |
|---|---|---|
| F1 起動直後に Maya がファイルを入れ替える | 起動時の切替は、最初のタイマーの中で外し終える (`engine.start_now`) | `field1.py prep` → `boot` (0.1 秒待たせる)。Ask では初回に絵が保存され、2 回目に帯が出る |
| F2 戻る先がない | 外す前に `allset.switch_mode(mode='BLENDER')`。それでもなければ標準の Layout を足す | `field1.py newscene`、`saved` → `restored` |
| F3 初回にスクショがない | 標準の Splash の横にスクショ付きの一覧。Ask 以外では Preferences に説明 | `m35_start.py first` |
| F4 Preferences (ユーザーが B 案を選択) | 1 プロファイル 1 行。開くのは 1 つだけ。並べ替えと削除は行のメニュー。名前はその場で書き換え | `m2_prefs.py menu=841,160 down=739,169 field=496,127 menu2=841,156 remove=729,135` (両版) |

F2 の実装で、設計に書かれていない処理を 2 つ足しています。

- 戻る操作の前に、読み込まれているほかのアドオンを先に外します。読み込まれたままだと、Nemo の解除が失敗します (`Unable to remove ... AK_T_puppet`、`restored` で再現)。
- 戻る操作で増えたワークスペースを `blender` に割り当てるため、割当済みの中では直前に使っていたもの、Layout の順で開きます (名前順の先頭が開くのを避ける)。

F4 の補足:

- "New: …" の行は "Profiles" の見出しのすぐ下、"Analyze Add-on…" は "Add Profile…" の右です。"New: …" の行は画像では確認していません。
- アドオンの行は表示名です。押すとそのアドオンを Preferences で開き、説明に内部名が出ます。
- Look と Startup File Backups の中身、On Startup のプルダウンを開いた状態、警告アイコンは画像で確認していません。

画像 (前 → 後): [今の画面](proposals/prefs_now.png) → [新しい画面](verification/f4_prefs.png)。

## 再レビュー前の全回帰 (M4-r1 と F1〜F4)

5.2.6 / 5.3.1、Xvfb 1600x900。**実機 (Windows) では未確認**です。

| 対象のツリー | 通した試験 | 結果 |
|---|---|---|
| `af836cd` (F4 の前) | L2、`m35_*` (`m35_start` / `m35_work` / `m35_entry` / `m35_center`)、`m3_look.py`、M1・M2 の画面操作、`m4_guide` / `m4_real`、`field1.py` | 両版の `m2_prefs.py` の並べ替えだけ失敗。ほかは成功。失敗の原因は調べていません (この画面は F4 で作り直し、試験も書き直しました) |
| `4e690a6` (F4 の後) | L2 (35 passed)、M1・M2 の画面操作 (新しい `m2_prefs.py` を含む)、`m4_guide` / `m4_real`、`field1.py` | 両版で成功 |

`m35_*` と `m3_look.py` は F4 の後には通し直していません。`af836cd` から `4e690a6` までの変更は Preferences の画面が中心です。

## M5 分離起動と配布

5.2.6 / 5.3.1、実物のアドオン、Xvfb 1600x900。**実機 (Windows) では未確認**です。

| 項目 | 内容 | 確認 |
|---|---|---|
| Open in New Blender | 設定フォルダーを拡張の `isolated/<id>/` に写し、background の Blender で対象外の Managed を外して保存してから起動する (`isolated.py`, `isolated_prepare.py`)。保存していない本拡張のデータも渡す | `m5_isolated.py Maya / Nemo / blender`: 元の `userpref.blend` のハッシュが変わらない、対象の Managed だけを読み込む、選択画面を出さない |
| README | 日本語。milestones の項目と、M4 レビュー 2 回目の制限 3 点 | — |
| zip | `blender --command extension build` / `validate` | `WSL_ZIP` で zip をインストールして M1・M2 の画面操作が通る |
| P3-1 | 前になかったヘッダーは作り替えに数えない | L2 `test_new_header_is_not_a_replacement` |
| P3-2 | 戻る操作の前に、そのアドオンのキー変更も記録し、後で空に書き換えない | 専用の試験はなし。`field1.py` は成功 |
| P3-3 | Splash を撮れなくても一覧は右に出す | `m2_startup.py`、`m3_look.py restore` (この環境では撮影が黒になり、この分岐を通る) |

画像: [メニュー](verification/m5_menu.png)、[分離起動した Maya](verification/m5_child_maya.png)。

### 全回帰

`7ef1df3` で L2 (37 passed)、M1〜M4 の画面操作、`field1.py`、`m5_isolated.py` を実行しました。最初の実行では、固定のクリック座標を使う試験が両版で失敗しました。メニューが 1 行増えたことと、P3-3 で一覧が Splash の右に出るようになったことが原因です。試験の座標を直して通し直し、すべて成功しました。

- メニューの項目の座標は 21px 上にずれます (`m35_entry.py blender=60,190 maya=60,169 nemo=60,148`、`m1_setup.py ... 169 / 190 / 148`、`m4_guide.py row=83,147`)。
- `m3_look.py restore` の座標は、一覧が中央にあるときの値を渡します (5.2 は `button=700,194 ok=636,108`、5.3 は `button=700,194 ok=644,194`)。右に出たときのずれは試験側で足します。

## 0.1.0 の配布物

- ユーザーの指示で、Windows の "Open in New Blender" の確認を待たずに `main` へ反映しました。この機能は実機で**未確認**です。
- `LICENSE` の追加、M5 レビューの P3-2・P3-3 の後、L2 (38 passed)、`m5_isolated.py`、`m1_roundtrip.py`、`m2_startup.py` (prep / first / esc / always / auto) を、`dist/workspace_launcher-0.1.0.zip` をインストールして 5.2.6 / 5.3.1 で実行し、成功しました。`MESA_SHADER_CACHE_DISABLE=true` を付けています。
- sha256: `248c238105282688d2d33583ee8943afb87a858ae290add72cb33a42320a9265`
