"""Checks run on every pull request into `anywhere`, using the same steps the nightly update uses on the live server.

    python pr_checks.py --fork <checkout of this repo> --web <checkout of toontown-anywhere> [--base <git ref to compare the DC files with>]

1. every Python file in otp/, toontown/ and otpy/ compiles (Python 3.9, the version the server runs)
2. the DC files (etc/otp.dc + etc/toon.dc) are read by Panda3D 1.10.16 and their hash is worked out, and compared with the base branch:
   a changed hash is NOT a failure, it is flagged loudly, because it locks out every player until the pack and server are updated together
3. the browser code pack builds (web/make_ot_packs.py, with an empty resources folder, exactly as the nightly job does) and looks sane
   (zip is intact, has etc/otp.dc and ToontownStart.py, no new patch warnings beyond the known ones)

Writes a markdown report to $GITHUB_STEP_SUMMARY (and prints it). Exit code 1 if a check failed.
"""
import argparse
import compileall
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

CODE_DIRS = ["otp", "toontown", "otpy"]
KNOWN_PATCH_WARNINGS = 2           # the two old ToontownStart.py patches that no longer match; a pull request must not add more
DC_PY = r'''
import sys
from panda3d.core import Filename
from panda3d.direct import DCFile
d = DCFile()
for p in sys.argv[1:]:
    assert d.read(Filename(p)), "could not read " + p
print("HASH", d.getHash() & 0xFFFFFFFF)
'''

rows = []          # (check name, "ok" | "FAILED" | "notice", detail)
failed = False


def _esc(text):
    """Escape text for a GitHub workflow command (a newline would end the command)."""
    return text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")


def add(name, status, detail=""):
    global failed
    rows.append((name, status, detail))
    if status == "FAILED":
        failed = True
    print("[%s] %s %s" % (status, name, detail))
    if os.environ.get("GITHUB_ACTIONS"):          # shows on the run page and on the pull request
        level = {"FAILED": "error", "notice": "warning"}.get(status, "notice")
        msg = _esc(name + ": " + detail)
        print("::%s title=%s::%s" % (level, name, msg))


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def check_compile(fork):
    bad = []
    count = 0
    for d in CODE_DIRS:
        for root, dirs, files in os.walk(os.path.join(fork, d)):
            dirs[:] = [x for x in dirs if x != "__pycache__"]
            for f in files:
                if f.endswith(".py"):
                    count += 1
                    p = os.path.join(root, f)
                    r = run([sys.executable, "-c", "import sys; compile(open(sys.argv[1], 'rb').read(), sys.argv[1], 'exec')", p])
                    if r.returncode:
                        bad.append("%s: %s" % (os.path.relpath(p, fork), (r.stderr.strip().splitlines() or ["?"])[-1]))
    if bad:
        add("Python files compile", "FAILED", "%d of %d files do not compile:\n    " % (len(bad), count) + "\n    ".join(bad[:15]))
    else:
        add("Python files compile", "ok", "%d files" % count)


def dc_hash(otp_dc, toon_dc):
    r = run([sys.executable, "-c", DC_PY, otp_dc, toon_dc])
    m = re.search(r"HASH (\d+)", r.stdout)
    if not m:
        raise RuntimeError((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "no output")
    return int(m.group(1))


def check_dc(fork, base):
    try:
        mine = dc_hash(os.path.join(fork, "etc", "otp.dc"), os.path.join(fork, "etc", "toon.dc"))
    except Exception as e:
        add("DC files read by Panda3D", "FAILED", str(e))
        return None
    detail = "hash 0x%08x" % mine
    if base:
        tmp = tempfile.mkdtemp()
        try:
            ok = True
            for n in ("otp.dc", "toon.dc"):
                r = run(["git", "show", "%s:etc/%s" % (base, n)], cwd=fork)
                if r.returncode:
                    ok = False
                    break
                open(os.path.join(tmp, n), "w", newline="").write(r.stdout)
            if ok:
                theirs = dc_hash(os.path.join(tmp, "otp.dc"), os.path.join(tmp, "toon.dc"))
                if theirs != mine:
                    add("DC files read by Panda3D", "ok", detail)
                    add("DC hash vs the base branch", "notice",
                        "CHANGED: 0x%08x -> 0x%08x. Every client with the old code pack is locked out (error 125) until the new pack "
                        "is published. The nightly job updates the server first and the pack second, and checks both agree. "
                        "Batch DC changes." % (theirs, mine))
                    return mine
                detail += ", same as the base branch"
        except Exception as e:
            detail += " (could not compare with the base: %s)" % e
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    add("DC files read by Panda3D", "ok", detail)
    return mine


def check_pack(fork, web):
    work = tempfile.mkdtemp()
    stage = os.path.join(work, "stage")
    os.makedirs(stage)
    for p in CODE_DIRS + ["etc"]:
        shutil.copytree(os.path.join(fork, p), os.path.join(stage, p), ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git"))
    for f in ("LICENSE", "LICENSE-AGPL-3.0"):
        if os.path.exists(os.path.join(fork, f)):
            shutil.copy2(os.path.join(fork, f), stage)
    os.makedirs(os.path.join(stage, "resources"))
    build = os.path.join(work, "build")
    shutil.copytree(web, build, ignore=shutil.ignore_patterns(".git", "build", "node_modules"))
    r = run([sys.executable, os.path.join(build, "make_ot_packs.py")], cwd=build, env=dict(os.environ, OT_DIR=stage))
    if r.returncode:
        add("Browser code pack builds", "FAILED", (r.stderr or r.stdout).strip()[-600:])
        return
    warnings = [l.strip() for l in r.stdout.splitlines() if "WARNING" in l]
    pack = os.path.join(build, "build", "site", "_packs", "_code.zip")
    try:
        z = zipfile.ZipFile(pack)
        names = set(z.namelist())
        if z.testzip() is not None:
            raise RuntimeError("the zip is damaged")
        for need in ("_code/etc/otp.dc", "_code/etc/toon.dc", "_code/toontown/toonbase/ToontownStart.py"):
            if need not in names:
                raise RuntimeError("missing from the pack: " + need)
    except Exception as e:
        add("Browser code pack builds", "FAILED", str(e))
        return
    detail = "%d files, %d KB" % (len(names), os.path.getsize(pack) // 1024)
    add("Browser code pack builds", "ok", detail)
    if len(warnings) > KNOWN_PATCH_WARNINGS:
        add("No new pack patch warnings", "FAILED",
            "%d warnings (%d are known). A web patch text no longer matches your change:\n    " % (len(warnings), KNOWN_PATCH_WARNINGS)
            + "\n    ".join(warnings))
    else:
        add("No new pack patch warnings", "ok", "%d (all known)" % len(warnings))
    shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fork", required=True)
    ap.add_argument("--web", required=True)
    ap.add_argument("--base", default="")
    a = ap.parse_args()
    check_compile(a.fork)
    check_dc(a.fork, a.base)
    check_pack(a.fork, a.web)
    icon = {"ok": "pass", "FAILED": "**FAIL**", "notice": "**NOTICE**"}
    out = ["## Pull request checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    for name, status, detail in rows:
        out.append("| %s | %s | %s |" % (name, icon[status], detail.replace("\n", "<br>").replace("|", "/")))
    out.append("")
    out.append("These checks do not start the game server (it needs the game's resource files, which are not in this repository). "
               "The maintainer tries every change on the dev server before it is merged.")
    text = "\n".join(out)
    print("\n" + text)
    sp = os.environ.get("GITHUB_STEP_SUMMARY")
    if sp:
        open(sp, "a", encoding="utf-8").write(text + "\n")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException:
        import traceback
        tb = traceback.format_exc()
        print(tb)
        print("::error title=The checks script crashed::" + _esc(tb)[-1500:])
        sys.exit(1)
