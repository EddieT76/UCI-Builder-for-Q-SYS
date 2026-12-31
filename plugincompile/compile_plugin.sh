#!/usr/bin/env bash
# compile_plugin.sh - pre-build step from QSC's plugin toolkit, ported to Linux/macOS.
# Run from the plugin folder (the one with info.lua).
#
#   compile_plugin.sh [ver_maj|ver_min|ver_fix|ver_dev|ver_none|CANCEL]
#
# 1. bumps PluginInfo.BuildVersion in info.lua (default: dev number)
# 2. replaces Id = "<guid>" with a fresh GUID
# 3. converts info.lua to CRLF line endings
#
# Differences from the Windows original: runs under real bash (the original's
# #!/bin/sh used bash-only syntax and broke on dash), escapes the version dots in
# sed, only matches the actual BuildVersion/Id lines, and needs no uuidgen.exe or
# unix2dos (falls back to python3/sed). GNU and BSD sed both work.
set -euo pipefail
# Windows/Git Bash: uuidgen.exe lives next to this script (as in the original).
PATH="$PATH:$(cd "$(dirname "$0")" && pwd)"

mode="${1:-ver_dev}"
[ "$mode" = CANCEL ] && exit 1
info="info.lua"
[ -f "$info" ] || { echo "compile_plugin.sh: no $info in $(pwd)" >&2; exit 1; }

sed_i() { if sed --version >/dev/null 2>&1; then sed -i -E "$@"; else sed -i '' -E "$@"; fi; }

if [ "$mode" != ver_none ]; then
  oldnum="$(grep -E '^[[:space:]]*BuildVersion[[:space:]]*=' "$info" | head -1 | cut -d'"' -f2)"
  [ -n "$oldnum" ] || { echo "compile_plugin.sh: BuildVersion not found in $info" >&2; exit 1; }
  IFS=. read -r maj min fix dev <<<"$oldnum"
  maj=${maj:-0} min=${min:-0} fix=${fix:-0} dev=${dev:-0}
  case "$mode" in
    ver_maj) echo "updating buildversion major num"; newnum="$((maj+1)).0.0.0" ;;
    ver_min) echo "updating buildversion minor num"; newnum="$maj.$((min+1)).0.0" ;;
    ver_fix) echo "updating buildversion fix num";   newnum="$maj.$min.$((fix+1)).0" ;;
    *)       echo "updating buildversion dev num";   newnum="$maj.$min.$fix.$((dev+1))" ;;
  esac
  sed_i "/^[[:space:]]*BuildVersion[[:space:]]*=/s/\"${oldnum//./\\.}\"/\"$newnum\"/" "$info"
  echo "BuildVersion $oldnum -> $newnum"
else
  echo "not updating buildversion"
fi

if grep -qE '^[[:space:]]*Id[[:space:]]*=[[:space:]]*"<guid>"' "$info"; then
  echo "generating guid for plugin"
  if command -v uuidgen >/dev/null; then newid="$(uuidgen | tr 'A-Z' 'a-z')"
  else newid="$(python3 -c 'import uuid; print(uuid.uuid4())')"; fi
  sed_i "/^[[:space:]]*Id[[:space:]]*=/s/\"<guid>\"/\"$newid\"/" "$info"
fi

# CRLF line endings (what unix2dos -q did), without doubling existing CRs.
if command -v unix2dos >/dev/null; then unix2dos -q "$info"
else sed_i 's/\r?$/\r/' "$info"; fi
