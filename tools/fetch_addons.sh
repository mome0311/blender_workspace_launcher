#!/usr/bin/env bash
# 実物のアドオンを固定コミットで .tools/addons/src/ に取得する (リポジトリには含めない)。
# 注意: URL とコミットの組は未検証 (docs/verification.md を参照)。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${WSL_TOOLS_DIR:-$ROOT/.tools}/addons/src"
mkdir -p "$DEST"

fetch() { # 名前 URL コミット
  local dir="$DEST/$1"
  [ -d "$dir/.git" ] || git clone -q --filter=blob:none "$2" "$dir"
  git -C "$dir" checkout -q --detach "$3"
  case "$(git -C "$dir" rev-parse HEAD)" in
    "$3"*) echo "$1 $(git -C "$dir" rev-parse HEAD)" ;;
    *) echo "$1: コミットが一致しません" >&2; exit 1 ;;
  esac
}

fetch maya-workflow-kit https://github.com/5hyuns/maya-workflow-kit-for-blender.git 45ed7f2
fetch nemo-kit https://github.com/mysteropodes/nemo-for-blender.git e04cbe1
