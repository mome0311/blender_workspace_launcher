# M0 事前確認の結果

環境: クラウド (Ubuntu 24.04)、Blender 5.2.6 LTS + Xvfb + ソフトウェア描画。5.3 の L3 は未実施。

**今回の確認はすべて模擬アドオン (`tests/fixtures/addons/`) によるものです。** 実物の Maya Workflow Kit / Nemo Kit は、このセッションに取得の許可がなく、使っていません。`tools/fetch_addons.sh` は実装側では未実行です。レビュー側では成功しています (M0-r1)。実物は `WSL_REAL=1` で `tests/gui/run.sh` が配置します (仮の拡張で配置と有効化を確認、実物では未確認)。

## 結果

| # | 結果 | 内容 |
|---|---|---|
| V2 | **NG (模擬)** | 変更したキーは、切り替えで失われる。M1 に退避機能が必要 |
| V3 | 一部 OK (模擬) | Edit Mode 中・再生中の 20 往復は正常。**レイヤーのあるコンポは未実施** |
| V4 | 未実施 | 実物が必要 |
| V5 | OK (模擬) | ステータスバー追記と Ctrl+Alt+Shift+W は、両方の状態で使える。標準キーとの重複なし |
| V6 | 未実施 | 実物が必要 |
| V7 | OK (模擬) | 起動直後のタイマーからダイアログを出せる。表示位置の指定が必要 |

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

画像の出力先は `tests/gui/out/` (git 管理外) で、レビュー用の画像だけ `docs/verification/` に置いています。
