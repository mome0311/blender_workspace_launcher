#!/usr/bin/env bash
# L3: Xvfb 上の Blender でシナリオを実行する。成功時のみ終了コード 0。
# 使い方: tests/gui/run.sh <scenario.py> [引数...]
# WSL_USER_RESOURCES を指定すると同じ設定を使い回す (再起動をまたぐ確認用)。
# 本拡張は bl_ext.user_default.workspace_launcher として配置する。Blender は BLENDER で指定 (既定 5.2)。
# WSL_BLEND を指定すると、その .blend を開いて起動する。
# WSL_ZIP を指定すると、作業中のツリーではなく zip をインストールする。
# WSL_REAL=1 で実物 (fetch_addons.sh の取得物) を bl_ext.user_default.* として配置する。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BLENDER="${BLENDER:-${WSL_TOOLS_DIR:-$ROOT/.tools}/blender/blender}"
SCENARIO="$(realpath "$1")"; shift
if [ -n "${WSL_USER_RESOURCES:-}" ]; then
  RES="$WSL_USER_RESOURCES"
else
  RES="$(mktemp -d)"
  trap 'rm -rf "$RES"' EXIT
fi
mkdir -p "$RES/scripts/addons" "$ROOT/tests/gui/out"
cp -r "$ROOT"/tests/fixtures/addons/. "$RES/scripts/addons/"
mkdir -p "$RES/extensions/user_default"
rm -rf "$RES/extensions/user_default/workspace_launcher"
if [ -n "${WSL_ZIP:-}" ]; then  # 配布する zip を、Blender のインストール機能で入れる
  BLENDER_USER_RESOURCES="$RES" "$BLENDER" --command extension install-file -r user_default "$(realpath "$WSL_ZIP")" >/dev/null
else
  cp -r "$ROOT/workspace_launcher" "$RES/extensions/user_default/"
fi
if [ "${WSL_REAL:-}" = 1 ]; then
  SRC="${WSL_TOOLS_DIR:-$ROOT/.tools}/addons/src"
  EXT="$RES/extensions/user_default"
  mkdir -p "$EXT"
  for dir in "$SRC/maya-workflow-kit/src/allset" "$SRC/nemo-kit/nemo_kit"; do
    [ -d "$dir" ] || { echo "実物がありません: $dir (tools/fetch_addons.sh を実行)" >&2; exit 1; }
    rm -rf "$EXT/${dir##*/}"
    cp -r "$dir" "$EXT/"
  done
fi
RESULT="$(mktemp)"
BLENDER_USER_RESOURCES="$RES" LIBGL_ALWAYS_SOFTWARE=1 WSL_RESULT="$RESULT" \
WSL_OUT="$ROOT/tests/gui/out" PYTHONDONTWRITEBYTECODE=1 \
  timeout "${WSL_TIMEOUT:-300}" xvfb-run -a -s "-screen 0 1600x900x24" \
  "$BLENDER" ${WSL_BLEND:+"$WSL_BLEND"} --gpu-backend opengl --enable-event-simulate --window-geometry 0 0 1600 900 \
  --python-exit-code 1 --python "$SCENARIO" -- "$@" || true
status="$(cat "$RESULT")"; rm -f "$RESULT"
[ "$status" = ok ] || { echo "FAILED: $(basename "$SCENARIO") (${status:-結果なし})" >&2; exit 1; }
echo "OK: $(basename "$SCENARIO") $*"
