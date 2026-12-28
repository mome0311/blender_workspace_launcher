# Workspace Launcher

画面を作り替える Blender アドオンを、プロファイルで切り替えて使う拡張です。選んだプロファイルのアドオンだけを有効にし、画面、キー、見た目を一緒に切り替えます。

- 対応: Blender 5.2 LTS / 5.3 (Linux の仮想画面で確認。Windows / macOS、GPU 描画は未確認の項目があります)
- 想定しているアドオン (同梱していません。先に入れてください)
  - [Maya Workflow Kit](https://github.com/5hyuns/maya-workflow-kit-for-blender)
  - [Nemo Kit](https://github.com/mysteropodes/nemo-for-blender)
- ほかのアドオンもプロファイルに追加できます。どのプロファイルにも入れていないアドオンには触りません。

## インストール

1. Maya Workflow Kit と Nemo Kit をインストールして、有効にします。
2. Edit > Preferences > Get Extensions の右上のメニュー > Install from Disk で、`workspace_launcher-*.zip` を選びます。
3. 出てくるダイアログで "Create" を押すと、Maya と Nemo のプロファイルができます。

## 使い方

- **切り替え**: ステータスバー左端のメニューから、Blender / Maya / Nemo を選びます。Blender は、管理しているアドオンをすべて外した状態です。
- **起動時**: "Choose Workspace" の画面で選びます。Preferences の "On Startup" で、毎回聞く / 前回のもの / 固定のプロファイルを変えられます。
- **ワークスペース**: タブに割り当てたプロファイルへ、自動で切り替わります ("Auto Switch with Workspace")。割当はメニューの "Profile for This Workspace" で変えます。
- **Open in New Blender**: そのプロファイルのアドオンだけを有効にした Blender を、もう 1 つ起動します。元の設定は書き換えません。
- **設定**: Preferences の一覧で、行の矢印を開くと名前、Start Workspace、アドオンを変えられます。
- **新しいアドオン**: "Analyze Add-on…" で、画面やキーを作り替えるかを調べて、プロファイルに追加できます。
- **見た目**: Preferences の "Look" の "Set Current Look as Base" で、今の見た目を基準にできます。
- **起動ファイル**: 世代を保存しています。"Startup File Backups" から戻せます。

本拡張独自のショートカットはありません。F3 の検索で "Choose Workspace" を開けます。

## 注意

- Nemo の確認画面の **"Always start this way" にはチェックを入れないでください**。起動ファイルが書き換わります。起動時のプロファイルは、本拡張の "On Startup" で選べます。
- 本拡張を入れる前に起動ファイルが上書きされていた場合、その前の状態には戻せません。
- 基準の見た目を取り直した後は、Nemo の見た目を Nemo 側の設定で適用し直してください。
- "Restart Required" が付いたアドオンは、外しきれないものが残っています。Blender を再起動するか、"Open in New Blender" を使ってください。
- 調べる前から隠れた動きをするアドオン (ボタンを押して初めて画面を変えるものなど) は、"Analyze Add-on…" では分かりません。手動で追加してください。

## 制限

- 一度も保存していないファイルで Blender に戻ると、Maya のワークスペースのタブが消えることがあります (シーンは残ります)。
- 外れていたアドオンを Analyze すると、そのアドオンが作ったワークスペースが残ることがあります。
- 横幅 1600px、表示倍率 1.0 では、Maya の画面右下の履歴ボタンが隠れます。
- "Open in New Blender" で起動した側の設定の変更 (Preferences、起動ファイル、最近使ったファイル) は、元の Blender には反映されません。起動するたびに、元の設定から作り直します。同じプロファイルを 2 つ開いたときも作り直すため、先に開いた側で保存した設定は消えます。起動の準備に数秒かかります。
- "Open in New Blender" では、まだ一度もワークスペースを作っていないプロファイルは、アドオンの確認画面が出ます。

## 開発

- 試験: `tests/run_l2.sh` (L1 / L2)、`tests/gui/run.sh <シナリオ>` (L3、Xvfb)。結果は `docs/verification.md` にあります。
- zip の作成: `python3 tools/build_zip.py dist`
- リリース: `main` への push で GitHub Actions (`.github/workflows/release.yml`) が動きます。`blender_manifest.toml` の版のタグがまだ無ければ、zip を付けて公開します。版を上げるときは `docs/RELEASE_v<版>.md` も追加してください。
- 設計: `docs/design.md`、`docs/milestones.md`

ライセンス: GPL-3.0-or-later ([LICENSE](LICENSE))
