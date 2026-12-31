#!/usr/bin/env bash
# copy_plugin.sh - deploy a built .qplug into Q-SYS Designer's plugin folder.
# Linux/macOS port of QSC's copy_plugin.cmd.
#
#   copy_plugin.sh <workspaceFolder> <workspaceFolderBasename>
#     copies <workspaceFolder>/<name>.qplug -> <plugins>/<name>/<name>.qplug
#
# Plugin folder: $QSYS_PLUGIN_DIR if set, otherwise auto-detected inside a Wine
# prefix ($QSYS_WINEPREFIX, the qsys-linux install, $WINEPREFIX, ~/.wine).
# Designer 10.x under Wine often can't resolve Documents and falls back to
# %TEMP%\Plugins\Plugins, so that folder wins when it exists.
#
# The copy is atomic (temp file + rename), which fixes the partial-read problem
# the original's comments describe: Designer's file watcher never sees a
# half-written plugin.
set -euo pipefail

src_dir="${1:?usage: copy_plugin.sh <workspaceFolder> <pluginName>}"
name="${2:-$(basename "$src_dir")}"
src="$src_dir/$name.qplug"
[ -f "$src" ] || { echo "Error: Failed to copy the file."; echo "Source: \"$src\" (not found)"; exit 1; }

find_plugin_dir() {
  [ -n "${QSYS_PLUGIN_DIR:-}" ] && { echo "$QSYS_PLUGIN_DIR"; return; }
  local p u
  for p in "${QSYS_WINEPREFIX:-}" "$HOME/.local/share/qsys-designer/prefix" "${WINEPREFIX:-}" "$HOME/.wine"; do
    [ -n "$p" ] && [ -d "$p/drive_c/users" ] || continue
    for u in "$p/drive_c/users/$USER" "$p"/drive_c/users/*; do
      [ -d "$u/AppData" ] || continue
      if [ -d "$u/AppData/Local/Temp/Plugins/Plugins" ]; then echo "$u/AppData/Local/Temp/Plugins/Plugins"; return; fi
      echo "$u/Documents/QSC/Q-Sys Designer/Plugins"; return
    done
  done
  echo "Error: no Q-SYS Designer Wine prefix found; set QSYS_PLUGIN_DIR" >&2; return 1
}

dest_dir="$(find_plugin_dir)/$name"
dest="$dest_dir/$name.qplug"
mkdir -p "$dest_dir"
tmp="$(mktemp "$dest_dir/.$name.qplug.XXXXXX")"
trap 'rm -f "$tmp"' EXIT
chmod "$(printf '%o' $((0666 & ~0$(umask))))" "$tmp"   # mktemp makes 0600
if cp "$src" "$tmp" && mv -f "$tmp" "$dest"; then
  echo "File copied successfully."
  echo "  -> $dest"
else
  echo "Error: Failed to copy the file."
  echo "Source: \"$src\""
  echo "Destination: \"$dest\""
  exit 1
fi
