# Building UCI Builder on Linux / macOS

These are Linux and macOS versions of the Windows build tools in this folder. They need only Python 3 and bash, with no Wine, Mono or .NET.

| Windows | Linux / macOS | What it does |
|---|---|---|
| `PLUGCC.exe` | `plugcc` | Expands `--[[ #include "x.lua" ]]` / `--[[ #encode "f" ]]` from `plugin.lua` and writes `<Name>.qplug` |
| `compile_plugin.sh` + `uuidgen.exe` + `unix2dos` | `compile_plugin.sh` | Bumps `BuildVersion` in `info.lua`, fills in `Id = "<guid>"` and converts the file to CRLF |
| `copy_plugin.cmd` | `copy_plugin.sh` | Copies the `.qplug` into Q-SYS Designer's plugin folder |

The Windows files are untouched. `compile_plugin.sh` replaces the original, and still works from Git Bash on Windows, where it finds `uuidgen.exe` next to it as before.

## Build

From the repository root:

```bash
plugincompile/compile_plugin.sh ver_dev        # optional: bump BuildVersion
plugincompile/plugcc UCI-Builder plugin.lua    # -> UCI-Builder.qplug
plugincompile/copy_plugin.sh "$PWD" UCI-Builder
```

**VS Code:** copy `plugincompile/tasks.linux.json` to `.vscode/tasks.json`. Then `Ctrl+Shift+B` bumps the version, compiles and deploys.

## Same output as PLUGCC.exe

`plugcc` was written from a decompile of PLUGCC 1.0.0.0 and produces **byte-identical** output, including PLUGCC's quirks:

- **Where includes are recognised:** only at the start of a line, indented by one tab or by spaces. The indent is added to every included line.
- **Line endings:** included lines are rewritten with CRLF.
- **`$` in included files:** `$1`, `$&`, `$_`, `$$` and so on are substituted the way .NET `Match.Result()` does it. This matters for the JS and HTML in `threejs*.lua` and `html.lua`.
- **Missing or recursive includes** become `ERROR - …` text in the output.
- **File encodings:** BOMs are detected and the output is UTF-8 without a BOM.

**Testing:** `tests/run_tests.py` compares `plugcc` byte for byte against the decompiled C# rebuilt for .NET 8 (`tests/oracle`). It runs 20 cases, including this whole plugin and signed builds, and all 20 match. Building this repo also matches the shipped `UCI-Builder-v0.429.qplug`, apart from the version number and one error line that contains a Windows path.

```bash
python3 plugincompile/tests/run_tests.py                       # plugcc only
dotnet build plugincompile/tests/oracle -c Release -o /tmp/oracle-bin
ORACLE="dotnet /tmp/oracle-bin/oracle.dll" python3 plugincompile/tests/run_tests.py
```

**Extras over PLUGCC:**
- Missing or recursive includes are also printed to stderr as `plugcc: warning: …`, and `--strict` makes them fail the build with exit code 2.
- `\` in include paths is treated as `/`, and include names are matched case-insensitively, as on Windows.
- `copy_plugin.sh` copies atomically (temp file, then rename), so Designer never loads a half-written plugin.

> Running `plugcc --strict` on this repo currently reports `ERROR - NOT FOUND:: embedded.lua`. `runtime.lua` includes `embedded.lua`, but that file isn't in the repository, so `PLUGIN_SRC.embedded` gets the error text instead of code.

## Where `copy_plugin.sh` puts the plugin

- If `$QSYS_PLUGIN_DIR` is set, it uses that.
- Otherwise it looks for a Wine prefix in this order: `$QSYS_WINEPREFIX`, `~/.local/share/qsys-designer/prefix`, `$WINEPREFIX`, then `~/.wine`.
- Inside the prefix it uses `AppData/Local/Temp/Plugins/Plugins` if that exists, which is where Designer 10.x under Wine falls back to. Otherwise it uses `Documents/QSC/Q-Sys Designer/Plugins`.

## License

MIT, like the rest of the QSC plugin toolkit (see `LICENSE(QSC).txt`).
