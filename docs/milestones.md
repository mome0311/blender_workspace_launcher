# 実装の段階

共通ルール
- 1 段階 = 1 つ以上のコミット。終わったら SHA とテスト結果（実行したコマンドと件数、画像の場所）を報告し、レビューの承認後に次へ進む。
- 設計と違う実装が必要になったら、先に理由を報告する。設計書は設計担当が直す。
- 動かしていない確認は「未実施」と書く。テストのスキップで緑にしない。

## M0 検証環境と事前確認
- `tools/setup_blender.sh`（Blender 5.2 LTS 本体と `bpy`、チェックサム確認つき）、`tools/fetch_addons.sh`（コミット固定）
- L3 の土台: Xvfb で起動、キー / タブ操作、画像保存、終了コードで成否を返す
- design.md 11 章の 未確認の V2〜V6 を、拡張なしの小さなスクリプトで確認

完了条件: 新しいコンテナで 2 つのスクリプトだけで環境が揃う。`docs/verification.md` に V2〜V6 の結果と画像がある。**V2〜V4 の結果で M1 の設計を確定するため、必ずここで止めてレビューを受ける。**

## M1 切替エンジン
- `model.py`、`footprint.py`、`engine.py`、`appearance.py`、Profile の保存、最小限のメニュー、起動時の整理、無効化時の復帰

完了条件（L2、5.2 と 5.3）
- Maya ⇄ Nemo ⇄ Blender を 10 往復し、残留 0、ハンドラとキーの数が増えない
- 両アドオンの設定とシーンのプロパティが残る
- 模擬アドオン: register の例外で Blender プロファイルへ戻る。片付け漏れを検出する
- Nemo の見た目を適用 → Maya で元のテーマ / フォント / Region Overlap に戻り、Nemo へ戻ると Nemo の見た目になる（L3 で Maya の Tool Box 列が崩れないことも画像で確認）
- Shared のアドオンは一度も無効化されない
- `known.py` を空にしても通る

## M2 ワークスペース連動と UI
- `watch.py`、割当の保存、ステータスバー / トップバー / ショートカット、Preferences 画面

完了条件（L3）
- "Maya-style" と "Motion" のタブを押すと切り替わる。保存して開き直しても同じ
- 各プロファイルで代表キー（Maya: W / E / R、Nemo: V / W / F9）が、そのアドオン単独のときと同じ operator を動かす
- 両プロファイルと Blender の画像を `docs/verification/` に置く

## M3 基準の見た目の UI と起動ファイル
- "Set Current Look as Base"、`startup_file.py`

完了条件: プロファイル別の見た目が再起動後も保たれる。基準を取り直せる。startup.blend の復元が動き、復元前の現物も残る

## M4 新しいアドオンの判定
- `Analyze`、判定、Profile への追加、`known.py` の初期値

完了条件: 両アドオンが "Customizes Workspace" と判定される。普通のアドオン（模擬）は判定されない。2 つを入れた新規環境から、案内に従うだけで Maya / Nemo の Profile ができる

## M5 分離起動と配布
- `Open in New Blender`: `BLENDER_USER_CONFIG` を Profile 専用フォルダーにし、対象外の Managed を外した設定で別プロセスを起動。元の設定は書き換えない
- 日本語 README、拡張の zip（`blender --command extension build` / `validate`）

完了条件: 分離起動後に元の userpref.blend のハッシュが変わらない。zip を新規環境に入れて M2 の L3 が通る
