# Workspace Launcher 設計書

複数の「ワークスペースを作り替えるアドオン」を 1 つの Blender に共存させるための拡張機能です。
UI ラベルは英語版 Blender の表記に合わせ、ツールチップとドキュメントは日本語とします。

- 拡張 ID: `workspace_launcher` / 表示名: Workspace Launcher / ライセンス: GPL-3.0-or-later
- 対応: Blender 5.2 LTS〜5.3（Nemo Kit は 5.2 以上、Maya Workflow Kit は 5.4 未満のため）。Nemo を使う場合は 5.3 を推奨（M1 の L3 で、5.2.6 の `global_areas` 例外が 5.3.1 では出ないことを確認）。Nemo 0.8.2 は 5.3 で追加された `Window.global_areas` を使うため、5.2 では一部の列幅調整が例外で中断します

## 1. 調査結果

対象は Maya Workflow Kit 0.34.0（`45ed7f2`、モジュール名 `allset`、以下 Maya）と Nemo Kit 0.8.2（`e04cbe1`、`nemo_kit`、以下 Nemo）です。
**[実測]** は `bpy` 5.2.6（GUI なし）、**[GUI 実測]** は Blender 5.2.6 本体 + Xvfb で両方を有効化して確認した結果、**[コード]** はソースを読んだだけの項目です。

| 対象 | Maya | Nemo |
|---|---|---|
| キーマップ（追加分） | 約 3,150 件。Blender 全体に効く **[実測]** | 約 230 件。大半はコンポ内だけで動作し、外では素通し **[実測/コード]** |
| 標準キーマップ | 該当キーマップの標準キーをメモリ上で無効化。1 秒ごとに監視し、同じキーの他アドオンより前へ自分のキーを並べ直す **[コード]** | 変更なし |
| ヘッダー / メニュー | 標準の描画関数だけを差し替え、他アドオンの追記は残す **[コード]** | `TOPBAR_HT_upper_bar`、`DOPESHEET_HT_header`、`VIEW3D_HT_header`、`VIEW3D_HT_tool_header`、`VIEW3D_PT_tools_active` の `draw` を丸ごと置換。コンポ内では他アドオンの追記も消える **[実測]** |
| ツールバー | `tools_from_context` を包む **[コード]** | 同じ関数を包む **[コード]** |
| ワークスペース | "Maya-style" などを追加。離れるときに削除 **[コード]** | "Motion" を追加し先頭へ移動。シーンも切り替える **[コード]** |
| テーマ / Preferences | 書き換えない **[コード]** | テーマ、UI フォント、枠幅、Region Overlap、翻訳、Splash を変更。**無効化しても戻らない [実測]** |
| startup.blend | 書き換えない | 「Always start this way」を選ぶと上書き **[コード]** |
| ハンドラ | 約 300 件 **[実測]** | 約 130 件 **[実測]** |

### 衝突箇所

1. **キー**: 同じキーマップ内で完全に同じキーが 188 組ある **[実測]**。勝つのは後から登録した側だが、Maya が自分のキーを前へ並べ直すため、Nemo を後から有効にしても Maya が勝つ。Nemo のコンポ内で W は Nemo の回転ではなく Maya の移動になり、G（ペン）は動かなかった **[GUI 実測]**。
2. **トップバーとヘッダー**: コンポ内では Nemo の置換が勝ち、Maya のメニューも Maya / Blender 切替も消える。
3. **テーマ / フォント**: Nemo の見た目が Maya のワークスペースにも及び、Nemo を切っても残る。色だけでなく、Region Overlap などの変更で Maya の Tool Box 列が細くなる / 二重に出る。Nemo の見た目を使わない条件では崩れなかった **[GUI 実測]**。
4. **起動ファイル**: Nemo の選択次第で、いつもの起動画面が置き換わる。
5. **ハンドラ**: 両方の更新処理が常時動く。実害は未確認。
6. **常駐モーダル**: Maya は Maya レイアウト中、3 つのモーダル operator を常駐させる。無効化すると `window.modal_operators` に `None` が残り、次の入力イベントまで消えない。その間 Nemo の監視処理が `AttributeError` を出す（Nemo 側で捕捉され、0.5 秒後に再試行される）**[GUI 実測]**。

### 設計の決め手になった実測

`addon_utils.enable / disable(default_set=False)` を交互に 6 往復した結果です。

- 有効化は Maya 約 0.2〜0.3 秒、Nemo 約 0.15 秒、無効化は各 0.03 秒（GUI なし）。
- 無効化後のハンドラ数、キー数、描画の置換数は毎回導入前の値に戻る。空のキーマップの入れ物は残るが、増え続けない。
- アドオンの設定と、シーンに保存したアドオンのプロパティは残る。
- GUI でも 20 往復してクラッシュなし。2 回目以降の Maya → Nemo は約 0.2 秒、初回の有効化は 3.5〜4.5 秒（複数同時実行での値）。往復後の Nemo の W / G は Nemo 単独時と同じ動作 **[GUI 実測]**。
- `sys.modules` を消して読み直す方法は不要（消さなくても正常に戻り、消すと約 0.6 秒に延びる）。

## 2. 方針

**プロファイル単位の排他切替**とします。衝突するアドオンを同時に動かさず、使う組だけを有効にします。

| 案 | 判断 |
|---|---|
| A. プロファイルごとに `register` / `unregister` で切替 | **採用**。全アドオンが守る標準の契約だけに依存するので、未知のアドオンにも効く |
| B. 全部有効のまま、キーや描画を個別に止める | 不採用。Maya のように自分で並べ直すアドオンと競り合い、アドオンの更新で壊れやすい |
| C. Blender を設定フォルダーごと分けて起動 | 補助として採用（M5）。綺麗に外れないアドオンと、2 つ同時に使いたい場合の逃げ道 |

制約: キーマップとヘッダーは Blender 全体で 1 つなので、1 プロセスで有効なプロファイルは常に 1 つです。Maya 側で作業中は Nemo の更新処理も止まります（データは残る）。Nemo のコンポの最終レンダリングは Nemo プロファイルで行います。

## 3. 用語とデータ

- **Profile**: `id`（不変の UUID）、`name`、`addons`（モジュール名の順序付き一覧）、`enter_operator`（任意）、`reenter_operator` と `reenter_prefs`（任意。2 回目からの呼び出しと、その引数に渡すアドオン設定の対応）、`entered`（一度ワークスペースを作ったか）、`workspace_names`（任意。アドオンが作るワークスペース名）、`start_workspace`（任意。始めに開くワークスペース名）、`appearance`（JSON）。
- **Keymap edits**: アドオンのモジュール名ごとのキー変更（JSON）。Profile ではなくアドオン単位で持つ（複数の Profile に入る場合があるため）。
- **Managed**: いずれかの Profile に入っているアドオン。**それ以外（Shared）には一切触れない**。
- **Blender プロファイル**: 固定。Managed を全部切った状態。`start_workspace` と見た目の差分は持つ。削除不可で、失敗時の戻り先。
- **Workspace の割当**: ワークスペースのカスタムプロパティ `workspace_launcher_profile` に Profile の `id` を入れる。.blend に保存される。知らない `id` は未割当として扱い、消さない。
- Profile 一覧と `active_profile` は本拡張の AddonPreferences に保存する。テーマと同じ userpref.blend に入るので食い違わない。

## 4. 構成

```
workspace_launcher/
  blender_manifest.toml   permissions: files のみ（M5 で説明文を更新）
  __init__.py             register / unregister のみ
  model.py                Profile の計算（bpy を import しない）
  engine.py               切替の状態機械。有効化 / 無効化を呼ぶ唯一の場所
  footprint.py            状態の採取と差分
  appearance.py           テーマ / Preferences の退避と適用
  keymap_edits.py         ユーザーのキー変更の退避と適用
  startup_file.py         startup.blend の世代保存（M3）
  watch.py                ワークスペースとアドオン一覧の監視タイマー
  known.py                既知アドオンの初期値（データのみ）
  isolated.py             別プロセス起動（M5）
  startup.py              起動時の動作と初回設定（M2）
  screen.py               選択画面のパネル、強調中の行、片付け（M3.5）
  band.py                 起動時の画面の上の帯（M3.5）
  splash.py               Splash の絵の撮影と保存（M3.5）
  thumbs.py, thumbnails/  スクショの並べ方と、Maya / Nemo / Blender の画像（M3.5）
  ui.py, prefs.py
tests/{unit,headless,gui,fixtures}/   tools/{setup_blender.sh,fetch_addons.sh}
```

`known.py` 以外に `allset` / `nemo_kit` という名前を書いてはいけません。`known.py` を空にしても切替は動くこと（テストで保証）。

## 5. 切替の手順（engine）

要求は必ずキューに積み、タイマーから実行します。オペレーター、描画、msgbus の中では実行しません。

1. **待機条件**: モーダル操作中（いずれかの `window.modal_operators` が空でない）、`is_job_running('RENDER')`、Bake 中なら 0.2 秒ごとに再試行。5 秒で中止し "Finish the current operation first" と報告。Maya の常駐モーダルは消えないため、Managed のアドオンが所有するモーダルと `None` は待たない（所有者は operator クラスの `__module__` で判定）。
2. 再生中なら停止。
3. 現プロファイルの見た目（8 章）と、外すアドオンのキー変更（7.2）を退避。
4. 外すアドオンを有効化と逆順に `disable(default_set=False)`。起動時と初回設定では Preferences の順に全部読み込まれているので、その逆順に Managed を全部外し、対象だけを入れ直す。
   - **復活したツールの除去**: 1 つ外すたびに、`VIEW3D_PT_tools_active._tools` のモードごとのツール ID を前後で比べ、**外した後に新しく現れた ID** を取り除く（グループの中も見る。一覧は差し替えず中身を書き換える）。Maya は無効化のときに古い一覧を書き戻すため、先に外した Nemo のツールが復活し、次の有効化が失敗する **[GUI 実測]**。逆順に外すだけでは防げない。
5. 見た目を基準へ戻し、外したアドオンが所有するものの残留を調べる（6 章）。`modal_operators` に `None` が残っていれば、消えるまで最大 1 秒待ってから次へ進む（消えなくても続行する）。
6. 入れるアドオンを一覧順に `enable(default_set=False, handle_error=…)`。両方のプロファイルに入るアドオンは触らない。
7. 入れたアドオンのキー変更を適用し直し（7.2）、新しい見た目を適用（8 章）、`active_profile` を更新、再描画。`screen.areas` の `tag_redraw` はトップバーに届かないため、`preferences.view.ui_scale` に同じ値を代入して全体を更新し、`is_dirty` は元の値に戻す **[GUI 実測]**。
   - **戻り先がないとき**: Maya は、起動時や新規シーンでファイルごと Maya 用に入れ替える。Blender プロファイルに割り当てたものも、割当がなくアドオンの印（`known.py` のキー）もないものも、1 つもなければ、手順 4 の前にそのアドオンの戻る操作（`allset.switch_mode(mode='BLENDER')`）を呼び、できたものを `blender` に割り当てる。Blender への切替でそれでもなければ、標準の起動ファイルから Layout を足す **[GUI 実測]**。詳細は `docs/reviews/field-1.md` の F2。
8. 対象ワークスペースを表示。`start_workspace` があればそれ、次に割当済みのもの。割当済みがなければ、`workspace_names` と同名（末尾の `.001` などは無視）で未割当のものを割り当てて表示する。それもないときだけ `enter_operator` を 1 回実行する（既にあるのに呼ぶと `Maya-style.001` のように増える **[GUI 実測]**）。ワークスペースのタブから来た切替では何もしない。
   - `entered` が偽なら `enter_operator` を呼ぶ。アドオン自身の確認画面はマウス位置に出るため、直前に `cursor_warp()` で中央へ移す。ワークスペースができて割り当てたら `entered` を真にする（確認画面を取り消した場合は偽のまま）。
   - `entered` が真で `reenter_operator` があれば、そちらを呼ぶ。`reenter_prefs` は `{引数名: アドオンの Preferences の属性名}` で、今の値を引数に加える。確認画面が出ないので、マウスは動かさない。設定が読めなければ `enter_operator` に戻す。

**失敗時**: 6 で失敗したら、今回入れたものを逆順に外して Blender プロファイルへ戻し（見た目は基準に Blender プロファイルの差分を重ねる）、エラーを `last_error` と UI に出す。例外でタイマーを止めない。
**再入**: 実行中の要求は最後の 1 件だけ残す。

**起動時**: Blender は Preferences にある全アドオンを先に有効化します。本拡張は最初のタイマーで Managed を整理します。**その回の中で外し終えます**（次の回に回すと、Maya の `start_in_maya_layout` が先にファイルを入れ替え、Splash も閉じる **[GUI 実測]**）。.blend を指定した起動では、表示中のワークスペースの割当を前回のプロファイルより優先します。どのプロファイルにするかは 7.1 で決めます。
**ファイルを開いたとき**: `load_post`（persistent）から、表示中のワークスペースの割当に合わせます。
**本拡張を無効化したとき**: Preferences に載っている Managed を有効に戻します。`unregister` 内で直接行わず、本拡張のモジュールに依存しない 1 回限りのタイマーで行います。Blender 終了時に再有効化が走らないためです。
**Preferences との関係**: `default_set=False` なので Add-ons のチェックは入ったままです。ユーザーがチェックを外したアドオンは勝手に有効化せず、"Not enabled in Preferences" と表示します。

## 6. 残留の検査（footprint）

採取対象: アドオンキーマップの項目、標準キーマップの `active`、`bpy.app.handlers`、`_HT_` / `_MT_` / `_PT_` の `draw` と `_draw_funcs`、`tools_from_context`、ワークスペース名、テーマ、Preferences。
所有者は関数や operator クラスの `__module__` で判定します。標準 operator を呼ぶキーは、有効化前後の差分で判定します。基準の状態との比較はしません（Shared のアドオンの変化を残留と誤認しないため）。

- 空のキーマップ、`_draw_funcs` の入れ物だけが残る差は正常とみなす。
- 自動で掃除してよいのは、外したアドオンの所有と確定した**キー項目とハンドラ**、および 5 章の手順 4 の復活したツールだけ。`draw` の残留は書き換えず報告する。
- 残留があるか `disable` が例外を出したアドオンには "Restart Required" を付け、M5 の分離起動を案内する。

## 7. ワークスペース連動（watch）

- 0.25 秒間隔の persistent タイマーで `window.workspace` を見る。msgbus は Ctrl+PageUp などの operator 経由を拾えない可能性があるため使わない。
- 最後にワークスペースが変わった通常ウィンドウの割当に従う。`screen.is_temporary` のウィンドウは無視。
- 未割当のワークスペースでは現プロファイルを維持する。
- 切替後に**新しく増えた**ワークスペースには、その時のプロファイルを自動で割り当てる。`load_post` 直後に見つかったものは増えた扱いにしない。"Maya-style" も "Motion" もこれで追従する。
- "Auto Switch with Workspace"（既定 ON）で止められる。

### 7.1 起動時の選択画面（startup、M2。見た目は M3.5 で置き換え）

Blender の起動時と、本拡張を初めて有効にした直後に、"Choose Workspace" ダイアログで作業を始めるプロファイルを選べるようにします。

**画面**（ユーザー決定、D6。画像は `docs/proposals/start_d6_*.png`、描き方の注意は `docs/proposals/start-menu.md` の D3〜D6）: 標準の Splash と同じ見た目の 1 枚の画面を、ウィンドウの中央に出す。

- 上の帯: 左に Splash の絵、右にワークスペースのスクショ。スクショは全部同じ大きさで、一覧と同じ順。強調中の行だけ明るくする。
- 下のパネル: 左から "New File"、"Recent Files"、"Workspace" の 3 列。区切り線の下に標準の項目と、右の列に "Always Start with This"、"Launcher Preferences…"。
- "Workspace" の行を押すと、そのプロファイルで始める。"Start" ボタンはない。前回使ったものに `(Last Used)` を付け、開いた直後の強調もここに置く。
- 起動ファイルの上書きを検知したときは、右の列の下に "Restore Startup File…" の行を足す。
- `start_workspace` を選ぶ欄は Preferences の Profile 一覧へ移す（画面には置かない）。

**動作の決め方**: Preferences の "On Startup" で選ぶ。

| 値 | 動作 |
|---|---|
| Ask（既定） | 毎回、選択画面を出す |
| Last Used | 前回のプロファイルで始める |
| （プロファイル名） | 常にそのプロファイルで始める。"Always Start with This" はこの値を書き換える |

**手順**
1. 最初のタイマーで Managed を全部外し、Blender プロファイルにする。選ばれる前に余計なアドオンを入れ直さないためです。外さないと Maya の Welcome ダイアログが選択画面に重なり、入力を奪います **[GUI 実測]**。
2. Ask なら選択画面を出し、行を押したら通常の切替（5 章）を要求する。外側のクリックや Esc で閉じたら Blender プロファイルのまま始め、設定は変えない。
3. "On Startup" のプロファイルが見つからない場合は Ask と同じ扱いにする。

**出さない場合**: background 実行、.blend を指定した起動（ワークスペースの割当に従い、未割当なら前回のプロファイル）、分離起動（指定のプロファイル）、File > New や Open（現プロファイルを維持）。メニューの "Choose Workspace…" からはいつでも開けます。

**初回設定**: 本拡張を有効にした直後に 1 回出す。その後は、Profile が 1 つもなく、まだ案内していない既知のアドオンが有効なときだけ、起動時に 1 回出す（案内済みのモジュール名を記録し、起動のたびには出さない）。Profile がない間は、メニューの "Choose Workspace…" の代わりに "Set Up Workspace Launcher…" を出す。Profile が 1 つもなければ、有効なアドオンのうち `known.py` にあるものから Profile の案を示し、確認後に作ってから選択画面へ進む。該当がなければ Preferences への案内だけを出す。

**起動ファイルとの関係**
- 選択画面は `startup.blend` を**書き換えません**。Blender がいつもの起動ファイルを開いた後で切り替えます。
- そのため Nemo の「Always start this way」は不要です。README でも、チェックを入れないよう案内します。
- すでに上書きされている場合は、Maya や Blender を選んでも Nemo のコンポのシーンから始まります。M3 で上書きを検知したら、選択画面に "Restore Startup File…" を出します。

**表示方法（M3.5）**
1. **標準の Splash を止める**: `register()` で、On Startup が Ask、Profile が 1 つ以上、保存済みの絵がある、`userpref.blend` がある、のすべてを満たすときだけ `preferences.view.show_splash` を切る。最初のタイマーの先頭で値と `is_dirty` を戻す **[GUI 実測]**。`show_splash` は見た目の退避対象（8 章）なので、**戻す前に退避や切替を始めない**。もともと切ってある場合は何もしない。
2. **帯を描く**: 絵とスクショを 1 枚の画像にし、エディターの上に `draw_handler_add(..., 'POST_PIXEL')` で描く **[GUI 実測]**。`WINDOW` だけでなく、重なるサイドバーなどの region にも描く。
3. **パネルを出す**: 帯のすぐ下に `wm.call_panel(keep_open=False)` で出す。位置は `cursor_warp()` で決め、開いた後にポインタを前回の行へ動かす。
4. **強調中の行を追う**: 0.05 秒ごとのタイマーでポインタの位置を読み、行が変わったときだけ描き直す。
5. **閉じたら片付ける**: 見張り役の modal オペレーターで閉じたことを知り、描画とタイマーを外す。`TIMER` と `WINDOW_DEACTIVATE`（別のアプリへの切替）では閉じたとみなさない。行を選んだとき、ファイルを読む前、例外、`unregister()` でも必ず外す。

**帯の画像**
- Splash の絵: 標準の Splash が出ているときに `screen.screenshot` で撮り、絵の部分だけを切り出して拡張のユーザーフォルダーに保存する。Blender の版ごとに 1 枚。拡張には同梱しない。スクショの全体はすぐ消す。
- スクショ: Maya / Nemo / Blender は同梱する（空のシーンで撮ったもの）。それ以外の Profile は、名前とアイコンだけの板を同じ大きさで描く。利用者の画面は撮らない（作業中の内容が残るため）。
- 帯の画像は `bpy.data` に残さない（.blend に保存されるのを防ぐ）。

**帯を出せないとき**

| 場面 | 出し方 |
|---|---|
| Splash の絵がまだない（最初の 1 回、Blender の更新後） | 標準の Splash を出し、右隣に下の「作業中の画面」と同じスクショ付きのパネルを並べる。このとき絵を保存する |
| 帯が 1 つのエディターに収まらない | 絵もパネルの中に並べる（D3。2 コマに分かれる） |
| 利用者が Splash を切っている、絵を保存できない、または帯の表示に失敗した（このときは絵を消して次の起動で撮り直す） | 下の「作業中の画面」に "Always Start with This" を足したものを中央に出す |

**左と中央の列**: 標準の `WM_MT_splash.draw` と同じ項目を、同じオペレーターで並べる。5.2 と 5.3 で中身が違う（5.3 は Project Files がある）ため、標準の `draw` をそのまま呼び、layout を包んで左寄せの行にする。最近のファイルは `recent-files.txt` から読み、Project Files も "Recent Files" に並べる。
- "Always Start with This" は operator にする。押すとパネルが閉じるので、帯を残したまま出し直す。
- これらを選んだ場合は、プロファイルを切り替えない（Blender プロファイルのまま標準の動作をする）。開いた .blend に割当があれば、いつもの連動（7 章）に従う。
- ほかのアドオンが標準の Splash に足した項目は出ない。

**作業中の画面**（メニューから開く。画像は `docs/proposals/start_work_*.png`）

画面左下のランチャーのメニュー（どのプロファイルでも同じ位置。10 章）の "Choose Workspace…" から開く。Blender の Window メニューと F3 からも開ける。起動時の画面の**右側だけ**を、ウィンドウの中央に出す **[GUI 実測]**。

| 項目 | 起動時 | 作業中 |
|---|---|---|
| Splash の絵、New File、Recent Files、Open… など | 出す | **出さない**（押し間違えて作業中のシーンを閉じないため） |
| ワークスペースのスクショと一覧 | 出す | 出す |
| 印と、最初に強調する行 | `(Last Used)` | 使用中のものに `(Current)` |
| "Always Start with This" | 出す | 出さない（Preferences の "On Startup" で変える） |
| "Restore Startup File…"（上書きの検知時だけ） | 出す | 出す |
| "Launcher Preferences…" | 出す | 出す |
| 使用中の行を押したとき | — | 何もせず閉じる |

- シーンは閉じず、通常の切替（5 章）だけを行う。切替の途中は開けない。
- 絵は `template_icon` でパネルの中に入れる（正方形 1 枚なので切れ目は出ない）。エディターの上に描かないので、Nemo のように画面が細かく分かれていても崩れない。
- 強調中の行が変わったら、同じアイコンの画素を書き換えてから、`ui_scale` を再代入する（`is_dirty` は戻す）。再代入だけではポップアップの `draw` が呼ばれず、アイコンを差し替えても変わらない **[GUI 実測]**。
- メニューのプロファイル名を直接押す切替は、今のまま残す（画面を開かずに切り替えられる）。

**M2 の画面**: 上の画面が動いたら、M2 の `invoke_props_dialog` の選択画面は消す。初回設定のダイアログは残す。

### 7.2 ユーザーのキー変更（keymap_edits、M1）

アドオンを無効化して有効に戻すと、ユーザーが変えたキーは初期値に戻り、追加したキーは引数が空になります。Preferences を保存すると確定して失われます **[GUI 実測]**。そのため本拡張が退避と復元を行います。

**退避**（`disable` の直前、`keyconfigs.update()` の後）
- `keyconfigs.user` のうち `is_user_modified` のキーマップだけを見る。
- 追加: 対象アドオンの operator を呼ぶ `is_user_defined` の項目。
- 変更 / 無効化 / 削除: `keyconfigs.addon` の各項目について `user_km.keymap_items.find_match(addon_km, item)` で対応を取り、内容が違えば変更、対応がなければ削除とする。
- 記録するのはキーマップ名、`space_type`、`region_type`、変更前後の `idname`、`active`、イベント一式、設定済みの引数。並び順の番号は使わない。

**適用**（`enable` の後、`keyconfigs.update()` の後）
- 変更前の内容と一致する項目に適用する。すでに変更後の内容なら何もしない（Maya は独自にキー変更を戻すため）。
- 追加した項目は、引数が空になった残骸を消してから作り直す。
- 一致する項目がなければ（アドオンの更新など）適用せず、記録は残して "Keymap edits not applied" と表示する。

**所有者の判定**: アドオンの operator なら `__module__`。アドオンが標準 operator に付けたキーは、`enable` 前後の差分で得た一覧（6 章）で判定する。

**起動時**: 保存時に有効だったプロファイルは Blender 側の内容が正しいので、整理で外す前に退避し直す。それ以外は保存済みの記録を使い、上書きしない。

## 8. 見た目と起動ファイル

見た目の退避は画面崩れの防止に必須なので M1、起動ファイルと UI は M3 で実装します。

- 初回有効化時のテーマと UI 設定を基準とし、各プロファイルは基準との差分だけを持つ。
- 毎回退避する対象: テーマ全体と、`view.font_path_ui`、`view.font_path_ui_mono`、`view.border_width`、`view.show_splash`、`view.language`、`view.use_translate_*`、`system.use_region_overlap`。
- それ以外の Preferences はユーザーの共通設定とみなす。例外は `enable` / `disable` の呼び出し前後で変わった値で、アドオンの変更として戻す。
- 初回にすでに Nemo の見た目が適用済みの場合、基準が Nemo 色になる。"Set Current Look as Base" で取り直せるようにする。
- `startup.blend` は初回と更新検知時に拡張のユーザーフォルダーへ複製し、5 世代保存する。"Restore Startup File…" は確認ダイアログを出し、現物も退避してから戻す。戻した内容も新しい控えとして残す。上書きを知らせるまでは、最初の変更前の控えを戻し先とし、整理で消さない（M3-r1）。

## 9. 今後入れるアドオンへの対応（M4）

Preferences のアドオン一覧に新しい項目が現れたら、"Analyze" を案内します。Analyze は対象を一度外して入れ直し、差分を採ります。次のどれかに当てはまれば "Customizes Workspace" と判定します。

- `known.py` にある（入れた直後は何も変えないアドオンも、既知なら案内できる）
- ヘッダー、トップバー、ツールバーの `draw` / `tools_from_context` を置換した。`_draw_funcs` の比較だけでなく、`draw` そのものが別の関数になったかも見る（Nemo は元の一覧を引き継いで差し替える **[GUI 実測]**）。`append` / `prepend` での追加は置換とみなさない
- 標準キーマップの項目を無効化した
- 既存 Profile のアドオンと同じキーが 10 組以上ある（キーは切替の後に増えることがあるので、外す直前にも数える）
- ワークスペースを増やした、またはテーマを変えた

判定は提案までとし、"Add to New Profile" / "Add to Existing Profile" / "Keep Shared" をユーザーが選びます。
Nemo のように有効化だけでは何も変えず、ボタンを押して初めてテーマを変えるものもあるため、判定に漏れても手動で Profile に入れられるようにします。

`known.py` の初期値:

| 末尾の ID | Profile 名 | `enter_operator` | `workspace_names` |
|---|---|---|---|
| `allset` | Maya | `allset.switch_mode(mode='MAYA')` | Maya-style |
| `nemo_kit` | Nemo | `nemo_kit.start('INVOKE_DEFAULT')` | Motion |

`nemo_kit` の `reenter_operator` は `nemo_kit.start('EXEC_DEFAULT', look=False)`、`reenter_prefs` は `{"keys": "after_keys"}`。Motion は `startup.blend` に残さないため、これがないと起動のたびに Nemo の確認画面が出て、Create を押すとキー設定が既定に戻ります **[GUI 実測]**。

## 10. UI

- **本拡張独自のショートカットは設けません**（ユーザーの指示）。
- **入口はステータスバーの左端に 1 つ**（ユーザーの指示: 開く場所をどのワークスペースでも同じにする。画像は `docs/proposals/entry_*.png`）。現プロファイル名のメニューを、Maya / Nemo / Blender のすべてで同じ位置に出す **[GUI 実測]**。M3.5 で変更し、それまでのトップバー右側とステータスバー右側の表示はやめる。
  - `STATUSBAR_HT_header.prepend()` で先頭に足す。Maya 化アドオンは標準の `draw` だけを差し替えて追加分を残し、Nemo はステータスバーに触れない。トップバーは Nemo が全体を置き換えるので使えない。自前の `Header` クラスを足す方法は、表示されなかった。
  - 幅は 5 単位に固定し、名前の長さで位置や大きさが変わらないようにする。
  - ステータスバーの幅が 90 単位（`90 * 20 * ui_scale` px）未満なら、アイコンだけにする。Maya の行の右端にある履歴と Script Editor のボタンを押し出さないため（1920px・倍率 1.25 で両方残る）。1600px・倍率 1.0 では元から Script Editor が切れていて、履歴も隠れる。これは制限として README に書く。
  - `show_statusbar` が切ってある画面では、トップバー右側に出す（`context.region.alignment == 'RIGHT'` のときだけ描く）。Nemo ではここにも出ないので、Preferences から切り替える。
- タブからの切替は Blender プロファイルから移るときの手段で、Maya ⇄ Nemo はメニューで切り替える。
- ステータスバーを隠すアドオンに備え、Preferences の Profile 一覧からも切り替えられるようにし、"Choose Workspace…" は F3 の検索でも開けるようにする。
- メニュー: Profile 一覧、"Choose Workspace…"、"Profile for This Workspace"、"Auto Switch with Workspace"、"Open in New Blender"（M5）、"Preferences…"。
- Preferences: **1 プロファイル 1 行で、開いた 1 つだけ設定を出す**（ユーザー決定、B 案。画像は `docs/proposals/prefs_b.png`、細部は `docs/proposals/preferences.md`）。上から "On Startup"（プルダウン）、新しいアドオンの案内（あるときだけ）、Profile の一覧、"Add Profile…" と "Analyze Add-on…"、閉じた見出しの "Look" と "Startup File Backups"、最後のエラー。
- 他アドオンの `draw` を包んで自分を表示させることはしません。包むと Nemo の復元処理が働かなくなるためです。

## 11. 動作確認

| 層 | 環境 | 内容 |
|---|---|---|
| L1 unit | pytest のみ | `model.py` |
| L2 headless | PyPI の `bpy` 5.2.6 / 5.3.1 | 切替、失敗時の戻り、残留、設定の維持。模擬アドオン（正常 / draw 置換 / テーマ変更 / 片付け漏れ / register で例外）と実物 2 つ |
| L3 GUI | Blender 本体 5.2 LTS / 5.3 + Xvfb + ソフトウェア描画 | `--enable-event-simulate` で実際のキーとタブを操作し、画像を保存 |

- `bpy` では標準キーマップが読み込まれない（12 件のみ **[実測]**）ため、**キーの確認は L3 が必須**です。
- 実物のアドオンは `fetch_addons.sh` で上記コミットに固定して取得し、リポジトリには入れません。`BLENDER_USER_RESOURCES` は毎回空の一時フォルダーにします。
- L3 には `download.blender.org` への接続許可が必要です。環境 `blender_workspace_launcher` で許可済みです。
- 起動は `xvfb-run -s "-screen 0 1600x900x24" blender --gpu-backend opengl --enable-event-simulate`（`LIBGL_ALWAYS_SOFTWARE=1`）。この構成で動作を確認済みです。
- 画像は X 側から撮ります（Pillow の `ImageGrab`）。`bpy.ops.screen.screenshot` は真っ黒になります。
- Nemo のアイコンは遅れて読み込まれるので、撮影前に 15 秒待ちます。
- Nemo のソースには JavaScript エンジンの wheel が入っておらず、式の機能は使えません。式の確認が必要ならリリース版の zip を使います。
- Windows / macOS、GPU 描画、実際のペンやマウスの感触はクラウドでは確認できません。

### M0 で確認した事項（詳細は `docs/verification.md`）

| # | 確認すること | 違った場合 |
|---|---|---|
| V1 | **済**: Maya のキーが勝つ（1 章） | — |
| V2 | **済**: 消える。退避と復元で保てることを Nemo で確認（7.2） | — |
| V3 | **済（実物）**: レイヤーのあるコンポ、Edit Mode、再生中の往復で異常なし | — |
| V4 | **済（実物）**: 代表キーとレイヤーの追加は正常。テーマの混入は M1 で対処 | — |
| V5 | **済（模擬）**: 両方の状態でステータスバーのメニューが使える。実物では Maya モードで出ないため、トップバー右側と併用する（10 章）。ショートカットは廃止 | — |
| V6 | **済（実物）**: 往復中の有効化は 0.1〜0.5 秒。両方有効での起動はアドオンなしより約 7 秒長い（ソフトウェア描画）。起動時に全アドオンが読み込まれるのは Blender の仕様で、短縮は M5 の分離起動のみ | — |
| V7 | **済**: Managed を外してから出せば、実物でも使える（7.1） | — |

## 12. 段階

詳細と完了条件は [milestones.md](milestones.md) を参照してください。
