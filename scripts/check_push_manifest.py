#!/usr/bin/env python3
"""check_push_manifest.py — FOUNDER OS F10 hardening (gap #1).

Pre-push gate + self-check for the leads.json protection.

Two modes:
  1. Gate mode:  python3 scripts/check_push_manifest.py <manifest-file>
     Reads a push manifest (NUL-delimited paths — the format the
     github push-files flow uses; newline-delimited also accepted).
     Exit 0 when no path resolves to store/leads.json; exit 1 (and
     names the offending path) when any path does. Run this on the
     manifest BEFORE every push; a push must never proceed on a
     refused manifest.
  2. Self-check mode (no argument): runs the F10 checks —
     .gitignore contains store/leads.json; the refuse logic refuses
     a synthetic manifest containing store/leads.json; the accept
     logic accepts one without it; and no manifest in the GitHub
     sync record (when present) contains store/leads.json.
     Prints N/M checks passed, like the other check_*.py scripts.

Stdlib only. Never writes to the repo. Never reads leads.json.
Exit 0 = PASS (gate mode: manifest clean; self-check mode: all pass).
"""

import json
import os
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEADS = "store/leads.json"
SYNC_RECORD = os.path.join(
    os.path.dirname(BASE), "talvenor-master-os.muse-github-snapshot-sync.json")

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def _normalise(path):
    """One canonical form for comparing manifest paths."""
    p = path.strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    while "//" in p:
        p = p.replace("//", "/")
    return p


def resolves_to_leads(path):
    """True when a manifest path is store/leads.json (any spelling)."""
    p = _normalise(path)
    return p == LEADS or p.endswith("/" + LEADS)


def read_manifest(manifest_path):
    """Manifest paths: NUL-delimited (push-flow format) or one per line."""
    with open(manifest_path, "rb") as f:
        raw = f.read().decode("utf-8", errors="ignore")
    sep = "\x00" if "\x00" in raw else "\n"
    return [p for p in (x.strip() for x in raw.split(sep)) if p]


def gate(manifest_path):
    """Gate mode: exit 0 clean, exit 1 refused (names the path)."""
    try:
        paths = read_manifest(manifest_path)
    except OSError as exc:
        print(f"REFUSED: cannot read manifest {manifest_path}: {exc}")
        return 1
    bad = [p for p in paths if resolves_to_leads(p)]
    if bad:
        print("REFUSED: manifest contains store/leads.json — "
              "leads must NEVER be pushed to the public repo.")
        for p in bad:
            print(f"  blocked path: {p}")
        print("Remove it from the manifest and re-run this gate.")
        return 1
    print(f"OK: manifest clean ({len(paths)} paths, "
          f"no store/leads.json).")
    return 0


def _self_check_gate_roundtrip():
    """Refuse + accept logic, exercised through the gate itself."""
    tmp = tempfile.mkdtemp()
    bad_path = os.path.join(tmp, "bad-manifest.txt")
    good_path = os.path.join(tmp, "good-manifest.txt")
    with open(bad_path, "w", encoding="utf-8") as f:
        f.write("dashboards/status.json\x00store/leads.json\x00"
                "scripts/check_gate.py\x00")
    with open(good_path, "w", encoding="utf-8") as f:
        f.write("dashboards/status.json\nscripts/check_gate.py\n")
    bad = subprocess.run([sys.executable,
                          os.path.join(BASE, "scripts",
                                       "check_push_manifest.py"),
                          bad_path], capture_output=True, text=True)
    good = subprocess.run([sys.executable,
                           os.path.join(BASE, "scripts",
                                        "check_push_manifest.py"),
                           good_path], capture_output=True, text=True)
    return bad, good


def main():
    if len(sys.argv) > 1:
        return gate(sys.argv[1])

    # 1. .gitignore contains the leads.json exception.
    try:
        with open(os.path.join(BASE, ".gitignore"),
                  encoding="utf-8") as f:
            ignored = [ln.strip() for ln in f
                       if ln.strip() and not ln.strip().startswith("#")]
    except OSError as exc:
        ignored = []
        check(".gitignore lists store/leads.json", False, str(exc))
    else:
        check(".gitignore lists store/leads.json",
              LEADS in ignored,
              f"entries={len(ignored)}")

    # 2. Gate mode refuses a manifest containing store/leads.json,
    #    and accepts one without it (both spelling variants).
    bad, good = _self_check_gate_roundtrip()
    check("gate refuses a manifest containing store/leads.json",
          bad.returncode == 1 and "store/leads.json" in bad.stdout,
          f"exit={bad.returncode}")
    check("gate accepts a manifest without store/leads.json",
          good.returncode == 0 and "manifest clean" in good.stdout,
          f"exit={good.returncode}")
    check("resolves_to_leads catches spelling variants",
          resolves_to_leads("./store/leads.json")
          and resolves_to_leads("/home/x/talvenor-master-os/store/leads.json")
          and not resolves_to_leads("store/tasks.json")
          and not resolves_to_leads("store/leads.json.bak")
          and not resolves_to_leads("mystore/leads.json"),
          "5/5 variants")

    # 3. No manifest in the GitHub sync record contains leads.json.
    if not os.path.exists(SYNC_RECORD):
        check("no sync-record manifest contains store/leads.json",
              True, "sync record absent — no pushes recorded here")
    else:
        try:
            with open(SYNC_RECORD, encoding="utf-8") as f:
                record = json.load(f)
            entries = record if isinstance(record, list) else []
            bad_entries = [
                e.get("commit_sha", "?")[:12]
                for e in entries
                if any(resolves_to_leads(p)
                       for p in (e.get("paths") or []))]
            check("no sync-record manifest contains store/leads.json",
                  not bad_entries,
                  f"entries={len(entries)}"
                  + (f" blocked={bad_entries}" if bad_entries else ""))
        except (OSError, ValueError) as exc:
            check("no sync-record manifest contains store/leads.json",
                  False, f"cannot read sync record: {exc}")

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed.")
    if failed:
        print("FAILED:", [r[0] for r in failed])
        return 1
    print("check_push_manifest: ALL PASS "
          "(FOUNDER OS F10 — leads.json stays out of the public repo).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
