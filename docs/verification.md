# M0 事前確認の結果

環境: クラウド (Ubuntu 24.04)、Blender 5.2.6 LTS + Xvfb + ソフトウェア描画。5.3 の L3 は未実施。

**今回の確認はすべて模擬アドオン (`tests/fixtures/addons/`) によるものです。** 実物の Maya Workflow Kit / Nemo Kit は、このセッションに取得の許可がなく、使っていません。`tools/fetch_addons.sh` は書いただけで未実行です (URL は GitHub の検索結果で、固定コミットがあるかは未確認)。そのため M0 の完了条件「2 つのスクリプトだけで環境が揃う」は未達です。

## 結果

| # | 結果 | 内容 |
|---|---|---|
| V2 | **NG (模擬)** | 変更したキーは、切り替えで失われる。M1 に退避機能が必要 |
| V3 | 一部 OK (模擬) | Edit Mode 中・再生中の 20 往復は正常。**レイヤーのあるコンポは未実施** |
| V4 | 未実施 | 実物が必要 |
| V5 | OK (模擬) | ステータスバー追記と Ctrl+Alt+Shift+W は、両方の状態で使える。標準キーとの重複なし |
| V6 | 未実施 | 実物が必要 |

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
- `v2_keymap.py` はこの要件を判定するテストで、**現在は失敗します** (M1 で通す対象)。1 回目で失敗するため、再起動後の段階 (引数 2 / 3) は未実行です。

M1 への提案 (未検証): 無効化の**前**に、そのアドオンのキーの変更 (`is_user_modified`) と追加 (`is_user_defined`) をプロファイル側に退避し、有効化の後に適用し直す。

## V3: Edit Mode と再生中

`v3_modes.py`: Edit Mode のまま、また再生中に 20 往復。クラッシュなし、モードと再生状態は維持されました。

- 模擬の常駐モーダルは、無効化すると `modal_operators` から消えました。設計書にある `None` の残留は再現していません。
- 画像: [v3_play.png](verification/v3_play.png)

## V5: メニューとショートカット

`v5_menu.py`。画像: [Maya 役](verification/v5_wl_mock_maya.png)、[Nemo 役](verification/v5_wl_mock_nemo.png)、[トップバー置換時のステータスバー](verification/v5_wl_mock_nemo_bars.png)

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
```

画像の出力先は `tests/gui/out/` (git 管理外) で、レビュー用の画像だけ `docs/verification/` に置いています。
