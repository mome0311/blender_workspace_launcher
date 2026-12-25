#!/usr/bin/env bash
# Blender 5.2 LTS / 5.3 本体と bpy (5.2 / 5.3) を .tools/ に用意する。取得物は SHA-256 で確認する。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS="${WSL_TOOLS_DIR:-$ROOT/.tools}"
mkdir -p "$TOOLS/dl"

fetch() { # url sha256 出力先
  if ! echo "$2  $3" | sha256sum -c --status 2>/dev/null; then
    curl -fsSL --retry 4 -o "$3" "$1"
    echo "$2  $3" | sha256sum -c --quiet
  fi
}

# Blender 本体 (.tools/blender = 5.2、.tools/blender-5.3 = 5.3)
app() { # series version sha256 展開先
  local name="blender-$2-linux-x64"
  fetch "https://download.blender.org/release/Blender$1/$name.tar.xz" "$3" "$TOOLS/dl/$name.tar.xz"
  if [ ! -x "$TOOLS/$4/blender" ]; then
    rm -rf "${TOOLS:?}/$4" "$TOOLS/$name"
    tar -xf "$TOOLS/dl/$name.tar.xz" -C "$TOOLS"
    mv "$TOOLS/$name" "$TOOLS/$4"
  fi
}
app 5.2 5.2.6 cb46b4a3f2cb033e4a1813d024ca5b184bd8738194e5aca8e6d313cd8a4cde4e blender
app 5.3 5.3.1 32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe blender-5.3

# bpy (L2 用)。Python 3.13 が必要
venv() { # version url sha256
  local whl="$TOOLS/dl/${2##*/}" dir="$TOOLS/bpy-$1"
  fetch "$2" "$3" "$whl"
  [ -x "$dir/bin/python" ] || uv venv -q -p 3.13 "$dir"
  uv pip install -q -p "$dir/bin/python" "$whl" pytest
}
P=https://files.pythonhosted.org/packages
venv 5.2.6 "$P/fa/b8/56a2ec1c27bed448bfb7b4ed12f47b4d0afa52d8e016a0491e48f7d11223/bpy-5.2.6-cp313-cp313-manylinux_2_28_x86_64.whl" \
  8b84fe817b768d90c6065fdb89d6010807e50094b90d6ced3cb863b9567f7cbf
venv 5.3.1 "$P/7a/ab/b8de75a117ccd13cb5affb61276cbd9bb80bc7009bec7d30ea810f2bc34e/bpy-5.3.1-cp313-cp313-manylinux_2_28_x86_64.whl" \
  840909a6f9295f38a9316372300cf2c98aa27831e1a75bf9e94d41c786c01177

command -v xvfb-run >/dev/null || { echo "xvfb-run がありません (apt-get install xvfb)" >&2; exit 1; }
python3 -c 'import PIL' 2>/dev/null || { echo "Pillow がありません (pip install pillow)" >&2; exit 1; }
for d in blender blender-5.3; do "$TOOLS/$d/blender" --version | head -1; done
for v in 5.2.6 5.3.1; do "$TOOLS/bpy-$v/bin/python" -c 'import bpy; print("bpy", bpy.app.version_string)'; done
