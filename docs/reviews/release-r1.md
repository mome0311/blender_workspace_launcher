# 自動リリース レビュー 1 回目

- 対象: `a2a8db6..22eb545`（M5 の後の `eeffa89..a2a8db6` も確認）
- 判定: **承認（コード）。** ただし main へ入れるとその場で v0.1.0 が公開される。**ユーザーが公開してよいと言ってから入れる。**

## 公開の前に知っておくこと
- リポジトリは非公開（private）。Release も、アクセス権のある人にしか見えない。広く配るなら、公開設定への変更はユーザーが決める。
- 既定のブランチが設計用の `claude/eloquent-gauss-ho0i8w` になっている。リポジトリを開くと、main でなくこちらが表示される。Settings で main に変えることを勧める。ワークフローは既定のブランチに関係なく動く。
- 本文に「"Open in New Blender" は Windows では未確認」とある。実機で確かめたら、その行を消してから main に入れる。公開した後に `docs/RELEASE_v0.1.0.md` を直しても、Release には反映されない。

## P3（任意）
- 公開が終わる前に main へ続けて push しない。GitHub は、ワークフローのファイルを変えるコミットで、ブランチやタグの先頭でないものからの Release に追加の権限を求める（2023-11-02 の変更）。普通に 1 回 push するだけなら当たらない。失敗したら、main の先頭で動いた回から公開できる。

## 確認したこと
| 実行したもの | 結果 |
|---|---|
| ワークフローの手順を手元で実行（`git` と `gh` は代わりのもの） | タグなし → `gh release create` まで進む。タグあり → 何もしない。タグを調べられない → 失敗で止まる |
| `tools/build_zip.py` の zip | `dist/workspace_launcher-0.1.0.zip` と中身が同じ。`workspace_launcher/` との違いは `LICENSE` だけ。両版の `extension validate` が成功 |
| その zip から入れて `m5_isolated.py Maya`（5.2.6 / 5.3.1） | 成功 |
| `run_l2.sh` | 各 38 passed |
| M5-r1 の P3 3 件（LICENSE、コピー失敗の表示、README） | 直っている |

GitHub Actions の上では動かしていない。zip の sha256 は作った日時で変わるので、`dist/` のものと Release のものは一致しない（中身は同じ）。
