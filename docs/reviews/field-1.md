# 実機の不具合 1（v0.1.0-preview = `b16b4d7`、Windows、Blender 5.3.1）

レビュー側で原因を調べ、直し方を使い捨てのスクリプトで試した結果。M4-r1 の修正と一緒に直す。

| 報告 | 原因 | 直し方 |
|---|---|---|
| (a) Maya から Blender に戻すと配置が Maya のまま | 再現した（5.2 / 5.3）。戻る先の Blender のワークスペースがファイルにない | F1、F2 |
| (b) Preferences が見にくい | 全部を同じ調子で縦に並べ、内部名を出している | F4（形はユーザーが選ぶ） |
| (c) 起動時の画面が出ないことがある | **「出ない」は再現できていない。** "On Startup" が Maya などのときと、.blend を開いた起動では、仕様で出ない | F3、実機で確認 |
| (d) スクショのない画面になることがある | 初回は仕様でスクショのない形（D2）。加えて (a) と同じ原因で、絵を撮れず予備の画面が続く（再現した） | F1、F3 |

## 原因の詳細

Maya Workflow Kit の案内で "Make Blender feel like Maya" を押すと、`maya_mode` と `start_in_maya_layout` がオンになる。すると Blender の起動直後（`load_post` の 0.01 秒後）に、キットが**ファイルごと** Maya 用の新規シーンへ入れ替える（`first_start._open_layout` → `read_homefile`）。

- 本拡張は最初のタイマーで外す要求を積むだけで、実際に外すのは次の回になる。最初の回が 0.01 秒以上遅れると、先に入れ替えが走る。試験では案内を通さずに有効にしていたので、出なかった。
- 入れ替わったファイルには General、Rigging など Maya のワークスペースしかない。`_show_workspace` は戻り先が見つからず、何もしない → (a)。
- 入れ替えで標準の Splash も閉じる。`splash.capture` が失敗し、絵が保存されないので、次の起動でも同じことが起きる → (d)。
- 起動時でなくても、Maya で File > New Scene をすると同じ状態になる。

## 直すもの

### F1 起動時は、最初のタイマーの中で外し終える（P1）
- `startup._startup` から始まる最初の切替（`initial=True`）は、次のタイマーを待たず、その場で最初の `yield` まで進める。`register()` の中ではやらない（今までどおり）。
- 本拡張のタイマーは `load_post` より前に登録されるので、同じ回の中でもキットのタイマーより先に動き、解除で取り消せる。
- 試した結果: キットの入れ替えは一度も走らず、Layout のまま始まる。初回に絵を撮れて、2 回目から決めた形（D6）になる（5.2 / 5.3）。

### F2 戻る先がないときは、作ってから戻る（P1）
- `known.py` に、アドオンが作ったワークスペースを見分けるキーと、戻るための操作を足す（`allset`: `allset_template` / `allset_switch_prev` / `allset_user_workspace`、`allset.switch_mode(mode='BLENDER')`）。
- **戻り先** = Blender プロファイルに割り当てたもの、または、割当がなく上のキーも持たないもの。
- 使用中のプロファイルを離れるとき（行き先が Nemo でも）、戻り先が 1 つもなければ、アドオンを外す前に戻る操作を 1 回呼び、戻り先ができるまで最大 2 秒待つ。できた後も 0.5 秒待つ（キットが表示を何度か選び直すため）。このとき増えたワークスペースは、行き先ではなく `blender` に割り当てる。
- Blender プロファイルへの切替で、それでも戻り先がなければ（起動ファイルを Maya の配置で保存した場合や、未知のアドオン）、`workspace.append_activate(idname="Layout", filepath="<startup.blend>")` で標準の Layout を足す。
- 普段の切替（戻り先がある）では、戻る操作を呼ばない。
- 注意: 戻る操作は、**一度も保存していないファイル**では Maya のワークスペースを消す（キット本来の動作。シーンは消えない）。保存済みのファイルでは残る。README に書く。
- 試した結果: Maya の新規シーン → Blender で標準の 11 個のタブに戻る。その後の Maya、Nemo、Blender の往復も成功し、残留なし（5.2 / 5.3）。試作では割り当て済みの Layout を戻り先に数えず `Layout.001` が増えたので、上の「戻り先」の定義を守る。

### F3 初回の画面にもスクショを出す（P2）
- D2（標準の Splash の横）のパネルを、スクショ付きの一覧（作業中の画面と同じパネル）に替える。`SIDE_PANEL` は消してよい。画像: `docs/proposals/start_first_with_pictures.png`。右に入らなければ中央に重ねる（今と同じ）。
- "On Startup" が "Ask" と "Last Used" 以外のとき、Preferences に「起動時の画面は出しません。選び直すには左下のメニューを使います。」と出す。"Last Used" でも画面は出ないので、同じ説明を出してよい。

### F4 Preferences の作り直し（P2、**ユーザーが形を選んでから**）
`docs/proposals/preferences.md`。

## 直した後の確認（実装担当）
- 実物で `maya_mode` と `start_in_maya_layout` をオンにして保存し、起動スクリプトの先頭で 0.1 秒待たせる試験を足す（待たせると必ず再現する）。"On Startup" は Ask と Maya の両方。Ask では初回に絵が保存され、2 回目に帯が出ること
- Maya で新規シーン → Blender → Maya → Nemo → Blender。最後に Layout が 1 つだけで、残留がないこと
- Maya の配置で保存した起動ファイルから始めても、Blender に戻すと Layout が開くこと
- `m2_startup`、`m35_*`、`m3_look`、M1 の切替の回帰

## ユーザーに確認すること
1. 起動時の画面が出なかったとき、Preferences の "On Startup" は "Ask" だったか
2. そのとき、.blend をダブルクリックして開いたか
3. "Ask" なのに出なかった場合は、Window > Toggle System Console に出ている "Workspace Launcher:" で始まる行
