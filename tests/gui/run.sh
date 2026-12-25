#!/usr/bin/env bash
# L3: Xvfb 上の Blender でシナリオを実行する。成功時のみ終了コード 0。
# 使い方: tests/gui/run.sh <scenario.py> [引数...]
# WSL_USER_RESOURCES を指定すると同じ設定を使い回す (再起動をまたぐ確認用)。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BLENDER="${BLENDER:-${WSL_TOOLS_DIR:-$ROOT/.tools}/blender/blender}"
SCENARIO="$(realpath "$1")"; shift
RES="${WSL_USER_RESOURCES:-$(mktemp -d)}"
mkdir -p "$RES/scripts/addons" "$ROOT/tests/gui/out"
cp -r "$ROOT"/tests/fixtures/addons/. "$RES/scripts/addons/"
RESULT="$(mktemp)"
BLENDER_USER_RESOURCES="$RES" LIBGL_ALWAYS_SOFTWARE=1 WSL_RESULT="$RESULT" \
WSL_OUT="$ROOT/tests/gui/out" PYTHONDONTWRITEBYTECODE=1 \
  timeout "${WSL_TIMEOUT:-300}" xvfb-run -a -s "-screen 0 1600x900x24" \
  "$BLENDER" --gpu-backend opengl --enable-event-simulate --window-geometry 0 0 1600 900 \
  --python-exit-code 1 --python "$SCENARIO" -- "$@" || true
status="$(cat "$RESULT")"; rm -f "$RESULT"
[ "$status" = ok ] || { echo "FAILED: $(basename "$SCENARIO") (${status:-結果なし})" >&2; exit 1; }
echo "OK: $(basename "$SCENARIO") $*"
