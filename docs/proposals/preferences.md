# Preferences の作り直し（B に決定）

画像は本物の Blender 5.3.1 に試作の `draw` を描かせたもの（ボタンは動かない）。**ユーザーが B を選んだ。** A は記録として残す。

| | 画像 | 形 |
|---|---|---|
| 今 | `prefs_now.png` | 全プロファイルの設定が開いたまま縦に続く |
| A | `prefs_a.png` | 上に一覧、下に選んだプロファイルの設定。右に追加・削除・並べ替え |
| **B** | `prefs_b.png` | 1 プロファイル 1 行。開いたものだけ設定が出る |

B を勧める理由: 普段は 3 行で済み、切り替えるボタンと設定が混ざらない。A は、選んでいる行と使用中の行を取り違えやすい。

## A、B に共通
- "On Startup" は横並びのボタンをやめ、プルダウンにする（"Ask Every Time" / "Last Used" / 各プロファイル）。プロファイルが増えても崩れない。
- アドオンは内部名（`bl_ext.user_default.allset`）でなく、表示名（"Maya Workflow Kit"）で出す。内部名は説明に入れる。入っていないアドオンは内部名で出す。
- 使用中のものは "In Use"、ほかは "Switch" ボタン。
- 項目名を右寄せ、値を左寄せにそろえる。名前はその場で書き換える（鉛筆ボタンをなくす）。
- たまにしか使わない "Look" と "Startup File Backups" は、閉じた見出しにまとめる。
- "Create Profiles from Known Add-ons" は、まだ入っていない既知のアドオンがあるときだけ出す。
- "Not enabled in Preferences"、"Restart Required"、最後のエラーは、閉じている行にも警告アイコンを出す。

## B の細部
- 開くプロファイルは 1 つだけ。最初は使用中のものを開く。開閉の状態は保存しない。
- 行の右端のメニューに Move Up / Move Down / Remove をまとめる。Blender の行にはメニューを出さない。
- 画像にない M4 の項目: "New: …" の案内は "Profiles" の見出しのすぐ下、"Analyze Add-on…" は "Add Profile…" の右に並べる。
