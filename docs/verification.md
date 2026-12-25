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

`v5_menu.py`。画像: [Maya 役](verification/v5_wl_mock_maya.png)、[Nemo 役](verification/v5_wl_mock_nemo.png)、[トップバー置換時のステータスバー](verification/v5_wl_mock_nemo_bars.png)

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
tests/gui/run.sh tests/gui/v5_menu.py        # OK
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
