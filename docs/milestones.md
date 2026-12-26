# 実装の段階

共通ルール
- 1 段階 = 1 つ以上のコミット。終わったら SHA とテスト結果（実行したコマンドと件数、画像の場所）を報告し、レビューの承認後に次へ進む。
- 設計と違う実装が必要になったら、先に理由を報告する。設計書は設計担当が直す。
- 動かしていない確認は「未実施」と書く。テストのスキップで緑にしない。

## M0 検証環境と事前確認
- `tools/setup_blender.sh`（Blender 5.2 LTS 本体と `bpy`、チェックサム確認つき）、`tools/fetch_addons.sh`（コミット固定）
- L3 の土台: Xvfb で起動、キー / タブ操作、画像保存、終了コードで成否を返す
- design.md 11 章の 未確認の V2〜V7 を、拡張なしの小さなスクリプトで確認

完了条件: 新しいコンテナで 2 つのスクリプトだけで環境が揃う。`docs/verification.md` に V2〜V7 の結果と画像がある。**V2〜V4 の結果で M1 の設計を確定するため、必ずここで止めてレビューを受ける。**

## M1 切替エンジン
- `model.py`、`footprint.py`、`engine.py`、`appearance.py`、`keymap_edits.py`、Profile の保存、最小限のメニュー、起動時の整理、無効化時の復帰

完了条件（L2 と L3、どちらも 5.2 と 5.3。5.3 の本体を `setup_blender.sh` に追加する）
- Maya-style と Motion がある状態で往復しても、ワークスペースが増えない
- Maya ⇄ Nemo ⇄ Blender を 10 往復し、残留 0、ハンドラとキーの数が増えない
- 両アドオンの設定とシーンのプロパティが残る
- キー変更（変更 / 無効化 / 追加 / 削除）が、10 往復、無効のままの Preferences 保存、2 回の再起動の後も残る。Maya、Nemo、模擬の 3 つと、標準 operator に付けたキーで確認（L3。`v2_keymap.py` の 1〜3 を通す）
- 模擬アドオン: register の例外で Blender プロファイルへ戻る。片付け漏れを検出する
- Nemo の見た目を適用 → Maya で元のテーマ / フォント / Region Overlap に戻り、Nemo へ戻ると Nemo の見た目になる（L3 で Maya の Tool Box 列が崩れないことも画像で確認）
- Shared のアドオンは一度も無効化されない
- 独自のショートカットがない。Blender / Maya / Nemo のどれからでも、トップバー右側かステータスバーのメニューをクリックして別の Profile へ切り替えられる（L3 実物）
- Maya モードの使用中に初回設定をしても、Maya ⇄ Nemo を切り替えられる（L3 実物、5.2 / 5.3）
- 未割当の Maya-style があるとき、増やさずにそれを割り当てて開く（L3 実物）
- .blend を指定した起動で、ワークスペースの割当に合うプロファイルになる（L3）
- 有効化に失敗しても、Blender プロファイルの見た目の変更が残る（L2）
- `known.py` を空にしても通る

## M2 起動時の選択、ワークスペース連動、UI
- `startup.py`: 選択画面、"On Startup"、初回設定（design.md 7.1）。`known.py` の初期値もここで入れる
- `watch.py`、割当の保存、Preferences 画面（ショートカットは設けない）

完了条件（L3）
- Blender プロファイルで "Maya-style" と "Motion" のタブを押すと切り替わる。保存して開き直しても同じ
- 各プロファイルで代表キー（Maya: W / E / R、Nemo: V / W / F9）が、そのアドオン単独のときと同じ operator を動かす
- 起動 → 選択画面で Maya / Nemo / Blender を選ぶと、それぞれのプロファイルとワークスペースで始まる。Esc では Blender のまま始まる
- "Always Start with This" の後の再起動では画面が出ず、そのプロファイルで始まる。.blend を指定した起動でも画面は出ない
- 2 つのアドオンを入れた新規環境で本拡張を有効にすると、案内に従うだけで Maya / Nemo の Profile ができ、選択画面に進む
- 初回に Maya を選んだ後、Maya の Welcome が出ても操作不能にならない
- Splash を開いたまま実物の Maya / Nemo を選んでも正常に切り替わる。初回の Quick Setup が出る環境と、Preferences から本拡張を有効にした直後でも選択画面を操作できる
- 選択画面の前後で startup.blend のハッシュが変わらない
- Nemo で一度始めた後は、再起動しても Nemo の確認画面が出ず、Nemo のキー設定と見た目が残る（実物、5.2 / 5.3）
- 使用中の Profile を削除すると、Blender の見た目に戻る。選択画面では Blender の Start Workspace も効く
- M1-r1 / M1-r2 の P3 を直す。レンダー中の切替要求は、アドオンを変えずに 5 秒で中止する
- 両プロファイルと Blender の画像を `docs/verification/` に置く

## M3 基準の見た目の UI と起動ファイル
- 最初のコミットで M2-r2 の P3 を直す（本拡張を先に入れ、後からアドオンを有効にしても、次の起動で案内が 1 回出る）
- "Set Current Look as Base"、`startup_file.py`、上書き検知時に選択画面へ "Restore Startup File…" を表示

完了条件: プロファイル別の見た目が再起動後も保たれる。基準を取り直せる。startup.blend の復元が動き、復元前の現物も残る

## M4 新しいアドオンの判定
- `Analyze`、判定、Profile への追加

完了条件: 両アドオンが "Customizes Workspace" と判定される。普通のアドオン（模擬）は判定されない。`known.py` にない模擬アドオンも、案内から Profile に入れて切り替えられる

## M5 分離起動と配布
- `Open in New Blender`: `BLENDER_USER_CONFIG` を Profile 専用フォルダーにし、対象外の Managed を外した設定で別プロセスを起動。元の設定は書き換えない
- 日本語 README、拡張の zip（`blender --command extension build` / `validate`）

完了条件: 分離起動後に元の userpref.blend のハッシュが変わらない。zip を新規環境に入れて M2 の L3 が通る
