#!/usr/bin/env python3
"""Differential tests: plugcc vs the decompiled PLUGCC.exe built for .NET (the oracle).

  ORACLE="dotnet /path/to/oracle.dll" python3 tests/run_tests.py    # byte-compare both
  python3 tests/run_tests.py                                          # plugcc-only checks

Each case builds a fixture folder, runs both compilers with identical arguments
and requires byte-identical .qplug output.
"""
import base64, os, re, shlex, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGCC = [sys.executable, os.path.join(HERE, "..", "plugcc")]
ORACLE = shlex.split(os.environ["ORACLE"]) if os.environ.get("ORACLE") else None
UCI_SRC = os.environ.get("UCI_SRC", os.path.abspath(os.path.join(HERE, "..", "..")))  # this repo

CASES = {
    "includes": {
        "plugin.lua": b'-- top\r\n--[[ #include "info.lua" ]]\r\nfunction F()\r\n  --[[ #include "nested.lua" ]]\r\nend\r\n'
                      b'\t--[[ #include "tab.lua" ]]\r\n\t\t--[[ #include "info.lua" ]]\r\n'
                      b'--[[#INCLUDE "info.lua"]]\n    --[[ #include "missing.lua" ]]\r\nx=1 --[[ #include "info.lua" ]]\r\n'
                      b'--[[ #include "lf.lua" ]]',
        "info.lua": b'PluginInfo = {\r\n  Name = "T",\r\n}\r\n',
        "nested.lua": b'local a = 1\n  --[[ #include "deep.lua" ]]\nlocal b = 2\n',
        "deep.lua": b'print("deep")\r\n\r\nprint("blank line above")',
        "tab.lua": b'if x then\n\ty()\nend\n',
        "lf.lua": b'line1\nline2\rline3\r\nline4\n\n',
    },
    "recursion": {
        "plugin.lua": b'--[[ #include "a.lua" ]]\r\n',
        "a.lua": b'-- a\r\n--[[ #include "b.lua" ]]\r\n',
        "b.lua": b'-- b\r\n--[[ #include "a.lua" ]]\r\n--[[ #include "plugin.lua" ]]\r\n',
    },
    "dollars": {
        "plugin.lua": b'pre\r\n  --[[ #include "d.lua" ]]\r\npost\r\n',
        "d.lua": b'a $1 b $2 c $3 d $& e $$ f ${1} g ${x} h $10 i $ j $+ k $` l $\' m $_ n $0 o $99 p ${0}x\r\n'
                 b'const s = `${name}`; $("#id"); s.replace(/x/, "$1")\r\n'
                 b'q $01 r ${01} s ${3} t ${1 u ${} v ${ 1} w $00 x ${_} y $123 z $\r\nend $',
    },
    "encodings": {
        "plugin.lua": b'--[[ #include "bom8.lua" ]]\r\n--[[ #include "u16.lua" ]]\r\n--[[ #include "latin1.lua" ]]\r\n'
                      b's = "--[[ #encode "blob.bin" ]]"\r\nm = "--[[ #encode "nope.bin" ]]"\r\n',
        "bom8.lua": b'\xef\xbb\xbfprint("bom \xc3\xa9")\r\n',
        "u16.lua": "\ufeffprint('utf16 \u00e9')\r\n".encode("utf-16-le"),
        "latin1.lua": b'print("caf\xe9")\r\n',
        "blob.bin": bytes(range(256)),
    },
}


def run(cmd, cwd):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"{cmd} failed ({p.returncode}): {p.stderr}{p.stdout}")
    return p.stdout


def build(tool, fixture, args, work):
    # Same absolute path for both tools: verbose output embeds include paths.
    d = os.path.join(os.path.dirname(work), "run", os.path.basename(fixture))
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(fixture, d)
    run(tool + args(d), d)
    out = [f for f in os.listdir(d) if f.endswith(".qplug") and f not in os.listdir(fixture)]
    assert len(out) == 1, out
    with open(os.path.join(d, out[0]), "rb") as f:
        return f.read()


def first_diff(a, b):
    i = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
    return f"len {len(a)} vs {len(b)}, first diff at byte {i}: {a[max(0,i-40):i+40]!r} vs {b[max(0,i-40):i+40]!r}"


def make_key(work):
    """Fresh RSA key as .NET RSAKeyValue XML (via openssl), for signature tests."""
    pem = os.path.join(work, "k.pem")
    subprocess.run(["openssl", "genrsa", "-out", pem, "2048"], check=True, capture_output=True)
    txt = subprocess.run(["openssl", "rsa", "-in", pem, "-noout", "-text"], check=True,
                         capture_output=True, text=True).stdout
    def field(name):
        m = re.search(rf"^{name}:\s*\n((?:\s+[0-9a-f:]+\n)+)", txt, re.M)
        return int(re.sub(r"[\s:]", "", m.group(1)), 16)
    n, d = field("modulus"), field("privateExponent")
    vals = {"Modulus": n, "Exponent": 65537, "P": field("prime1"), "Q": field("prime2"),
            "DP": field("exponent1"), "DQ": field("exponent2"), "InverseQ": field("coefficient"), "D": d}
    k = (n.bit_length() + 7) // 8
    def enc(name, v):
        size = {"Modulus": k, "D": k, "Exponent": 3}.get(name, k // 2)
        return base64.b64encode(v.to_bytes(size, "big")).decode()
    return "<RSAKeyValue>" + "".join(f"<{t}>{enc(t, v)}</{t}>" for t, v in vals.items()) + "</RSAKeyValue>"


def main():
    work = tempfile.mkdtemp(prefix="plugcc-test-")
    fails, ran = 0, 0
    fixtures = []
    for name, files in CASES.items():
        d = os.path.join(work, "fx", name); os.makedirs(d)
        for fn, data in files.items():
            with open(os.path.join(d, fn), "wb") as f: f.write(data)
        fixtures.append(d)
    if UCI_SRC:
        d = os.path.join(work, "fx", "uci-builder")
        shutil.copytree(UCI_SRC, d, ignore=shutil.ignore_patterns(".git", "*.qplug", "plugincompile"))
        fixtures.append(d)

    modes = {
        "plain": lambda d: ["Out", os.path.join(d, "plugin.lua")],
        "legacy-verbose": lambda d: ["Out", os.path.join(d, "plugin.lua"), "nosign", "verbose", "x"],
        "relative": lambda d: ["Out", "plugin.lua"],
    }
    key_xml = None
    if ORACLE and shutil.which("openssl"):
        key_xml = make_key(work)
        oracle_dir = os.path.dirname(ORACLE[-1])
        with open(os.path.join(oracle_dir, "QPLUG_Private_key.xml"), "w") as f: f.write(key_xml)
        keyfile = os.path.join(work, "QPLUG_Private_key.xml")
        with open(keyfile, "w") as f: f.write(key_xml)

    for fx in fixtures:
        for mode, args in modes.items():
            ran += 1
            label = f"{os.path.basename(fx)}/{mode}"
            try:
                mine = build(PLUGCC, fx, args, os.path.join(work, mode))
                if ORACLE:
                    ref = build(ORACLE, fx, args, os.path.join(work, mode + "-ref"))
                    assert mine == ref, first_diff(mine, ref)
                print(f"ok   {label} ({len(mine)} bytes)")
            except Exception as e:
                fails += 1; print(f"FAIL {label}: {e}")
        if key_xml:
            ran += 1
            label = f"{os.path.basename(fx)}/signed"
            try:
                mine = build(PLUGCC + [], fx, lambda d: ["Out", os.path.join(d, "plugin.lua"), "sign", "x", "--key", keyfile], os.path.join(work, "sign"))
                ref = build(ORACLE, fx, lambda d: ["Out", os.path.join(d, "plugin.lua"), "sign", "x"], os.path.join(work, "sign-ref"))
                assert b"BEGIN CERTIFIED SIGNATURE" in ref
                assert mine == ref, first_diff(mine, ref)
                print(f"ok   {label} ({len(mine)} bytes)")
            except Exception as e:
                fails += 1; print(f"FAIL {label}: {e}")

    print(f"\n{ran - fails}/{ran} passed" + ("" if ORACLE else " (no ORACLE: plugcc ran, outputs not compared)"))
    if not fails:
        shutil.rmtree(work)
    else:
        print("work dir kept:", work)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
