#!/usr/bin/env bash
# 実物のアドオンを固定コミットで .tools/addons/src/ に取得する (リポジトリには含めない)。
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

fetch maya-workflow-kit https://github.com/5hyuns/maya-workflow-kit-for-blender.git 45ed7f260d2327faec55447eb295a8920c0aa3fc
fetch nemo-kit https://github.com/mysteropodes/nemo-for-blender.git e04cbe115fc103dadc221e774320101d7a5e68a7
