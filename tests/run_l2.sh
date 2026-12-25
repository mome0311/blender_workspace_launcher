#!/usr/bin/env bash
# L1 と L2 を bpy 5.2 / 5.3 で実行する。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
for v in 5.2.6 5.3.1; do
  echo "== bpy $v"
  PYTHONDONTWRITEBYTECODE=1 "${WSL_TOOLS_DIR:-$ROOT/.tools}/bpy-$v/bin/python" -m pytest -q -p no:cacheprovider \
    "$ROOT/tests/unit" "$ROOT/tests/headless" "$@"
done
