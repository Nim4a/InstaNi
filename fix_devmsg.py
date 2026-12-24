#!/usr/bin/env python3
"""Neutralise the mod's promo/ad machinery (DevMsg classes + browser openers).

The mod opens ad sites in the browser on launch through independent paths:

  DevMsg classes     fetch a JSON config from the SamMods CDN
                     (instapro.top / instapro.click) and open the ad link.
                     Found in com/sammods4h|sammodsnet|apksam|apksam2|OM7753/task.
  UrlOpenActivity    (<= v15.x) fetches a remote config after a delay and
                     launches the browser with the ad URL.
  OriginalUpdateController (<= v15.x) drives the update banner/popup.
  OM7753/gold/util/qn   (v16.x+) obfuscated replacement for UrlOpenActivity:
                     d() registers lifecycle callbacks, n() starts a thread that
                     fetches the config, w(url) stores it, z(activity) posts a
                     delayed Runnable (qn$y) that calls l(activity) ->
                     startActivity(ACTION_VIEW). All void, all killable.

The dex number that carries the mod classes changes between upstream releases
(classes20/21 in v15.x, classes24 in v16.25), so every smali* directory is
scanned instead of hard-coding one. Directories that actually changed are
written to build/patched_dirs.txt for the CI assemble/build steps.

Edits are body-only / length-preserving, so the dex layout is untouched.
"""
import os
import re
import sys

DEVMSG_FILES = [
    "com/sammods4h/task/DevMsg.smali",
    "com/sammods4h/task/DevMsg$FetchConfigTask.smali",
    "com/apksam/task/DevMsg.smali",
    "com/apksam2/task/DevMsg.smali",
    "com/OM7753/task/DevMsg.smali",
    "com/sammodsnet/task/DevMsg.smali",
]
OPENER_FILES = [
    "com/OM7753/gold/UrlOpenActivity.smali",
    "com/msr/instapro/OriginalUpdateController.smali",
    "com/OM7753/gold/util/qn.smali",
]

KILL_DEVMSG = re.compile(
    r"^(?:showMessage|show|showDialog|showTheDialog|fetchTheData|"
    r"onButton1Click|onButton2Click|onPostExecute|"
    r"lambda\$showDialog\$0|lambda\$showMessage\S*|-\$\$Nest\$smshowDialog)$")
KILL_OPENER = re.compile(r"^(?:scheduleRemoteOpen|openUrl|checkPopup|checkVersion)$")
# v16.x obfuscated URL opener (void-only)
KILL_QN = re.compile(r"^(?:d|n|l|z|w)$")

METHOD = re.compile(r"^\.method[^\n]*\n.*?^\.end method\s*$", re.M | re.S)

# Config hosts -> same-length dead host (keeps the string table intact).
HOSTS = {"instapro.top": "instapro.zzp", "instapro.click": "instapro.zzz"}


def method_name(decl):
    head = decl.split("(", 1)[0]
    parts = head.split()
    return parts[-1] if parts else ""


def returns_void(decl):
    tail = decl.rsplit(")", 1)[-1].strip()
    return tail == "V"


def make_repl(kill):
    def repl(m):
        decl = m.group(0).split("\n", 1)[0]
        if not kill.match(method_name(decl)) or not returns_void(decl):
            return m.group(0)
        # a native (Dex2C) method cannot keep a body: drop the keyword first
        decl = decl.replace(" native ", " ", 1)
        if decl.rstrip().endswith("native"):
            decl = decl.rstrip()[: -len("native")].rstrip()
        return decl + "\n    .locals 0\n\n    return-void\n.end method"
    return repl


def patch_file(p, kill, blank_hosts):
    txt = open(p, encoding="utf-8", errors="ignore").read()
    new, n = METHOD.subn(make_repl(kill), txt)
    hosts = 0
    if blank_hosts:
        for old, dead in HOSTS.items():
            if old in new:
                hosts += new.count(old)
                new = new.replace(old, dead)
    if new != txt:
        open(p, "w", encoding="utf-8", newline="").write(new)
    return n, hosts


def smali_roots(base):
    for name in sorted(os.listdir(base)):
        p = os.path.join(base, name)
        if os.path.isdir(p) and (name == "smali" or name.startswith("smali_classes")):
            yield name, p


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else r"Z:\hermes\instapro\decoded"
    patched = []
    found_devmsg = 0
    for name, root in smali_roots(base):
        changed = False
        for rel in DEVMSG_FILES:
            p = os.path.join(root, rel)
            if os.path.exists(p):
                found_devmsg += 1
                n, h = patch_file(p, KILL_DEVMSG, True)
                print(f"  {name}/{rel}: {n} method(s) killed, {h} config host(s) blanked")
                changed = changed or n > 0 or h > 0
        for rel in OPENER_FILES:
            p = os.path.join(root, rel)
            if os.path.exists(p):
                kill = KILL_QN if rel.endswith("/qn.smali") else KILL_OPENER
                n, h = patch_file(p, kill, False)
                print(f"  {name}/{rel}: {n} method(s) killed")
                changed = changed or n > 0
        if changed:
            patched.append(name)
    if not found_devmsg:
        print("  MISSING no DevMsg classes found in any smali dir")
    if not patched:
        print("  MISSING nothing was patched — mod classes moved again")
    manifest = os.path.join(os.path.dirname(os.path.abspath(base)), "build", "patched_dirs.txt")
    os.makedirs(os.path.dirname(manifest), exist_ok=True)
    with open(manifest, "w", encoding="utf-8") as f:
        for d in patched:
            f.write(d + "\n")
    print("  PATCHED_DIRS " + " ".join(patched))


if __name__ == "__main__":
    main()
