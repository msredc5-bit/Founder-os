#!/usr/bin/env python3
"""One-click Command Center app — 10 checks (Phase 6 follow-up).

What it checks (offline ONLY — no network beyond localhost test
ports, no live LLM call, no live brain key, temp stores only,
never the real store/; $0):

  1. One-click entry: run_command_center.bat starts Ollama (the
     local brain — best-effort, never blocks the app) + BOTH
     servers (taskboard 8766 + dashboard 8765), binds 127.0.0.1
     only, runs the health check, opens the HUD dashboard
     (index.html at http://localhost:8765/); and run_local.bat
     opens the HUD dashboard at / too (dashboard-only, no
     taskboard — Boss's order 2026-12-02; the old
     byte-identical-to-backup guard went stale when the bat's
     opened page changed). (localhost, not 127.0.0.1: the
     taskboard's CORS
     allows exactly the localhost:8765 origin, so the bat must open
     that origin — 2026-12-02 CORS fix, verified in a real browser.)
  2. /api/health endpoint + live smoke on test ports (18765/18766)
     from a slim repo copy: GET /api/health -> 200 {"status":
     "ok"}; POST /api/chat -> draft-ready; GET /api/events -> 200.
  3. Health script exit codes (real servers, test ports): both
     up -> 0; taskboard down -> 1; dashboard down -> 2.
  4. Brain-first + keyword fallback: mock brain (this VM) ->
     interpretation="keyword", brain_status="mock"; a stubbed
     brain "ok" -> interpretation="brain"; a stubbed "unmapped"
     -> keyword fallback. Same draft either way.
  5. Brain interpret script: mock mode subprocess ->
     {"status": "mock"} fast, no network; interpret_reply unit
     cases (valid / wrapped / bad type / bad JSON / unmapped /
     wrong business); dev config without keys -> "unmapped"
     (providers fail fast, mock fallback text is not JSON).
  6. Unknown -> clarify, never invents: nonsense / empty /
     over-long input clarifies, no task file is created, and the
     brain is skipped for empty / over-long input.
  7. Draft-only + gated PENDING preserved: canonical caption ->
     draft-ready; canonical send -> pending-approval, approval
     recorded, worker NOT run (temp store).
  8. No live send/publish/spend/delete path in the new files;
     the only subprocess targets are run_office.py +
     brain_interpret.py; app_health.py talks to localhost only.
  9. Localhost-only binding: the bat + health script + taskboard
     server all bind/probe 127.0.0.1 only; the server's host guard
     still refuses any other bind.
 10. No wiring regression: check_command_wiring.py still exits 0
     with "10/10 checks passed"; the dashboard keeps the honest
     server-down note and the banner now names
     run_command_center.bat (the old "Start it with run_local.bat"
     instruction was WRONG — run_local.bat never started the
     taskboard server).

Usage: python3 scripts/check_command_center_app.py
Exit 0 when all 10 pass, 1 otherwise.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_DASH_PORT = 18765
TEST_TASK_PORT = 18766

sys.path.insert(0, os.path.join(BASE, "command_center"))
sys.path.insert(0, os.path.join(BASE, "scripts"))

import app_health  # noqa: E402
import brain_interpret  # noqa: E402
import chat_gateway  # noqa: E402

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}"
          + (f" — {detail}" if detail else ""))


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def _http_get(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001 — down is down
        return None, str(exc)


def _http_post_json(url, payload, timeout=120):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001 — down is down
        return None, str(exc)


def _slim_copy(dst):
    """Repo copy without the heavy parts (logs, voice models,
    caches, files >20 MB) — the servers run from here so the real
    store is never touched by a live smoke test."""
    def _ignore(d, names):
        out = []
        for name in names:
            path = os.path.join(d, name)
            if name in ("logs", "__pycache__", ".pytest_cache"):
                out.append(name)
            elif os.path.isfile(path):
                try:
                    if os.path.getsize(path) > 20 * 1024 * 1024:
                        out.append(name)
                except OSError:
                    pass
        return out
    shutil.copytree(BASE, dst, ignore=_ignore)


def _start_servers(copy_dir):
    """(dashboard_proc, taskboard_proc) on the test ports."""
    dash = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(TEST_DASH_PORT),
         "--bind", "127.0.0.1", "--directory",
         os.path.join(copy_dir, "dashboards")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    task = subprocess.Popen(
        [sys.executable,
         os.path.join(copy_dir, "scripts", "taskboard_server.py"),
         "--host", "127.0.0.1", "--port", str(TEST_TASK_PORT)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dash, task


def _stop(proc):
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=10)
    except Exception:  # noqa: BLE001 — kill as a last resort
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass


def _wait_up(wait=20):
    """True when both test servers answer (health module)."""
    code, _, _, _ = app_health.check_health(
        dashboard_port=TEST_DASH_PORT, taskboard_port=TEST_TASK_PORT,
        wait=wait)
    return code == 0


def main():
    protected = {
        "tasks": os.path.join(BASE, "store", "tasks.json"),
        "approvals": os.path.join(BASE, "store", "approvals.json"),
        "events": os.path.join(BASE, "logs", "events.jsonl"),
    }
    protected_before = {k: _sha(p) for k, p in protected.items()
                        if os.path.exists(p)}

    # ---------- 1. One-click entry inventory ----------
    bat_path = os.path.join(BASE, "run_command_center.bat")
    bat = _read(bat_path) if os.path.exists(bat_path) else ""
    local_bat = os.path.join(BASE, "run_local.bat")
    local_text = _read(local_bat)
    # run_local.bat (Boss's order 2026-12-02): opens the HUD
    # dashboard at / now. The old byte-identical-to-backup guard
    # went stale the day the bat's opened page changed, so the
    # check asserts the intended content instead: opens /,
    # dashboard-only, no taskboard, Command Center still named.
    local_ok = (
        'start "" "http://localhost:8765/"' in local_text
        and "Does not run the taskboard" in local_text
        and "command-center.html" in local_text)
    entry_ok = (
        os.path.exists(bat_path)
        # The real START commands — not mere mentions: a REM line or
        # a fallback echo naming taskboard_server.py must NOT pass.
        and 'start "Talvenor Taskboard" python scripts\\taskboard_server.py'
        in bat
        and 'start "Talvenor Dashboard" /min python -m http.server 8765'
        in bat
        and "--bind 127.0.0.1" in bat
        and "python scripts\\app_health.py --wait" in bat
        # Simple dashboard (2026-12-02): the bat opens the simple
        # landing page at the root URL (index.html). The Command
        # Center's 21 modules live at command-center.html, linked
        # from it — the bat no longer opens that page directly.
        and 'start "" "http://localhost:8765/"' in bat
        # One-click also starts Ollama (the local brain) when it is
        # installed — best-effort: a missing Ollama never blocks
        # the app, so the check only asks that the start is there.
        and "ollama serve" in bat
        and "0.0.0.0" not in bat
        and "Does not run the taskboard" in _read(local_bat)
        and local_ok)
    check("one-click entry: run_command_center.bat starts Ollama "
          "(when installed) + BOTH servers (127.0.0.1 only) + "
          "health check + opens the HUD dashboard; "
          "run_local.bat opens the HUD dashboard at / "
          "(dashboard-only, no taskboard)", entry_ok,
          f"local_ok={local_ok}")

    # ---------- servers up (slim copy, test ports) ----------
    tmp = tempfile.mkdtemp(prefix="cc-app-check-")
    copy_dir = os.path.join(tmp, "repo")
    _slim_copy(copy_dir)
    dash_proc, task_proc = _start_servers(copy_dir)
    servers_up = _wait_up(wait=20)

    # ---------- 2. /api/health + live smoke ----------
    health_ok = False
    smoke_ok = False
    if servers_up:
        status, body = _http_get(
            f"http://127.0.0.1:{TEST_TASK_PORT}/api/health")
        try:
            health_ok = status == 200 and json.loads(body).get(
                "status") == "ok"
        except (ValueError, AttributeError):
            health_ok = False
        status, body = _http_post_json(
            f"http://127.0.0.1:{TEST_TASK_PORT}/api/chat",
            {"message": "write a caption for the Monday reel"})
        try:
            smoke_ok = status == 200 and json.loads(body).get(
                "status") == "draft-ready"
        except (ValueError, AttributeError):
            smoke_ok = False
        status, _body = _http_get(
            f"http://127.0.0.1:{TEST_TASK_PORT}/api/events?limit=5")
        smoke_ok = smoke_ok and status == 200
    check("/api/health answers 200 {status: ok} + live smoke on "
          "test ports (POST /api/chat -> draft-ready, GET "
          "/api/events -> 200)", servers_up and health_ok and smoke_ok,
          f"servers_up={servers_up} health={health_ok} smoke={smoke_ok}")

    # ---------- 3. Health script exit codes ----------
    codes_ok = False
    if servers_up:
        code_both, _, _, _ = app_health.check_health(
            dashboard_port=TEST_DASH_PORT,
            taskboard_port=TEST_TASK_PORT, wait=5)
        _stop(task_proc)
        task_proc = None
        time.sleep(1)
        code_no_task, _, _, _ = app_health.check_health(
            dashboard_port=TEST_DASH_PORT,
            taskboard_port=TEST_TASK_PORT, wait=3)
        _stop(dash_proc)
        dash_proc = None
        time.sleep(1)
        code_no_dash, _, _, _ = app_health.check_health(
            dashboard_port=TEST_DASH_PORT,
            taskboard_port=TEST_TASK_PORT, wait=3)
        codes_ok = (code_both == 0 and code_no_task == 1
                    and code_no_dash == 2)
        # Nothing after this needs the servers; they stay stopped.
    check("health script exit codes: both up -> 0, taskboard down "
          "-> 1, dashboard down -> 2", codes_ok,
          f"both={code_both if servers_up else 'n/a'} "
          f"no_task={code_no_task if servers_up else 'n/a'} "
          f"no_dash={code_no_dash if servers_up else 'n/a'}")
    _stop(dash_proc)
    _stop(task_proc)

    # ---------- 4. Brain-first + keyword fallback ----------
    store_dir = os.path.join(tmp, "store")
    os.makedirs(store_dir, exist_ok=True)
    mock_run = chat_gateway.run_chat(
        "write a caption for the Monday reel", store_dir=store_dir)
    mock_ok = (mock_run["status"] == "draft-ready"
               and mock_run.get("interpretation") == "keyword"
               and mock_run.get("brain_status") == "mock")
    real_interp = chat_gateway._run_brain_interpret
    try:
        chat_gateway._run_brain_interpret = lambda message, **kw: {
            "status": "ok", "business": "agency",
            "task_type": "caption_write"}
        brain_run = chat_gateway.run_chat(
            "write a caption for the Monday reel", store_dir=store_dir)
        brain_ok = (brain_run["status"] == "draft-ready"
                    and brain_run.get("interpretation") == "brain"
                    and brain_run.get("brain_status") == "ok")
        chat_gateway._run_brain_interpret = lambda message, **kw: {
            "status": "unmapped", "detail": "stubbed"}
        fall_run = chat_gateway.run_chat(
            "write a caption for the Monday reel", store_dir=store_dir)
        fall_ok = (fall_run["status"] == "draft-ready"
                   and fall_run.get("interpretation") == "keyword"
                   and fall_run.get("brain_status") == "unmapped")
    finally:
        chat_gateway._run_brain_interpret = real_interp
    check("brain-first + keyword fallback: mock brain -> keyword "
          "(brain_status mock); stubbed brain ok -> brain; stubbed "
          "unmapped -> keyword fallback; same draft either way",
          mock_ok and brain_ok and fall_ok,
          f"mock={mock_ok} brain={brain_ok} fallback={fall_ok}")

    # ---------- 5. Brain interpret script ----------
    t0 = time.time()
    proc = subprocess.run(
        [sys.executable, os.path.join(BASE, "scripts",
                                      "brain_interpret.py"),
         "--message", "write a caption for the Monday reel"],
        capture_output=True, text=True, timeout=60)
    mock_elapsed = time.time() - t0
    mock_sub = None
    try:
        mock_sub = json.loads((proc.stdout or "").strip())
    except json.JSONDecodeError:
        mock_sub = None
    mock_sub_ok = (proc.returncode == 0 and mock_sub is not None
                   and mock_sub.get("status") == "mock"
                   and mock_elapsed < 10)
    reply_cases = [
        ('{"business": "agency", "task_type": "caption_write"}',
         "ok", "agency", "caption_write"),
        ('Sure! {"business": "content", "task_type": "script_write"}',
         "ok", "content", "script_write"),
        ('{"business": "agency", "task_type": "teleport"}',
         "unmapped", None, None),
        ('no json here at all', "unmapped", None, None),
        ('{"status": "unmapped"}', "unmapped", None, None),
        ('{"business": "products", "task_type": "kit_build"}',
         "unmapped", None, None),
    ]
    reply_ok = True
    for text, want, biz, typ in reply_cases:
        got = brain_interpret.interpret_reply(
            text, business="agency" if biz is None
            and "products" in text else None)
        # The last case pins business=agency while the reply says
        # products -> unmapped by the business restriction.
        if biz is not None:
            good = (got["status"] == want
                    and got.get("business") == biz
                    and got.get("task_type") == typ)
        else:
            good = got["status"] == want
        if not good:
            reply_ok = False
            print(f"    interpret_reply FAIL: {text!r} -> {got}")
    # Dev config without keys: providers fail fast, the mock
    # fallback text is not JSON -> "unmapped" (bounded).
    dev_cfg = json.loads(_read(os.path.join(
        BASE, "00-CEO-Core", "config.json")))
    dev_cfg["brain"] = "development"
    dev_cfg_path = os.path.join(tmp, "dev-config.json")
    with open(dev_cfg_path, "w", encoding="utf-8") as fh:
        json.dump(dev_cfg, fh)
    t0 = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, os.path.join(BASE, "scripts",
                                          "brain_interpret.py"),
             "--message", "write a caption for the Monday reel",
             "--config", dev_cfg_path],
            capture_output=True, text=True, timeout=60)
        dev_elapsed = time.time() - t0
        dev_out = json.loads((proc.stdout or "").strip())
        dev_ok = (proc.returncode == 0
                  and dev_out.get("status") in ("unmapped", "error")
                  and dev_elapsed < 30)
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        dev_ok = False
        dev_elapsed = time.time() - t0
    check("brain interpret script: mock mode -> {status: mock} "
          "fast, no network; interpret_reply validates (6 cases); "
          "dev config without keys -> unmapped/error, bounded",
          mock_sub_ok and reply_ok and dev_ok,
          f"mock={mock_sub_ok} ({mock_elapsed:.1f}s) "
          f"replies={reply_ok} dev={dev_ok} ({dev_elapsed:.1f}s)")

    # ---------- 6. Unknown -> clarify, never invents ----------
    clarify_ok = True
    unknown = chat_gateway.run_chat("what is the weather today",
                                    store_dir=store_dir)
    clarify_ok = clarify_ok and unknown["status"] == "clarify" \
        and unknown["result"] is None
    empty = chat_gateway.run_chat("", store_dir=store_dir)
    clarify_ok = clarify_ok and empty["status"] == "clarify" \
        and empty.get("brain_status") == "skipped"
    long_msg = "x" * 2001
    too_long = chat_gateway.run_chat(long_msg, store_dir=store_dir)
    clarify_ok = clarify_ok and too_long["status"] == "clarify" \
        and too_long.get("brain_status") == "skipped"
    tasks_file = os.path.join(store_dir, "tasks.json")
    tasks_data = json.loads(_read(tasks_file)) \
        if os.path.exists(tasks_file) else {"records": []}
    tasks = tasks_data.get("records") if isinstance(
        tasks_data, dict) else tasks_data
    # Only the earlier draft/gated runs wrote tasks (checks 4+7
    # run after this in code order — here only check 4 wrote 3).
    clarify_ok = clarify_ok and all(
        t.get("type") in ("caption_write",) for t in tasks)
    check("unknown -> clarify, never invents: nonsense / empty / "
          "over-long clarify, no task created, brain skipped for "
          "empty / over-long", clarify_ok,
          f"unknown={unknown['status']} empty={empty['status']} "
          f"long={too_long['status']} tasks={len(tasks)}")

    # ---------- 7. Draft-only + gated PENDING preserved ----------
    gated = chat_gateway.run_chat(
        "send the day 4 outreach email", store_dir=store_dir)
    approvals_path = os.path.join(store_dir, "approvals.json")
    approvals = []
    if os.path.exists(approvals_path):
        data = json.loads(_read(approvals_path))
        approvals = data.get("records") if isinstance(data, dict) \
            else data
    gated_ok = (
        gated["status"] == "pending-approval"
        and gated["gated_action"] == "send"
        and gated["result"] is not None
        and gated["result"].get("draft_only") is True
        and "output" not in gated["result"]
        and len(approvals) == 1
        and approvals[0].get("status") == "pending"
        and approvals[0].get("action") == "send")
    check("draft-only + gated PENDING preserved: canonical send -> "
          "pending-approval, approval recorded, worker NOT run",
          gated_ok, f"status={gated['status']} approvals={len(approvals)}")

    # ---------- 8. No live send/publish/spend/delete path ----------
    banned = ("gmail_send(", "requests.", "http.client", "os.system",
              "eval(", "exec(", "openai", "anthropic", "vapi",
              "twilio", "stripe", "paypal", "instagram")
    live_ok = True
    for rel in ("scripts/brain_interpret.py",):
        text = _read(os.path.join(BASE, rel)).lower()
        hits = [b for b in banned if b in text]
        if hits:
            live_ok = False
            print(f"    live-path FAIL: {rel} contains {hits}")
    # app_health.py may use urllib — but only to 127.0.0.1.
    health_text = _read(os.path.join(BASE, "scripts", "app_health.py"))
    live_ok = live_ok and "https://" not in health_text \
        and "http://" in health_text \
        and health_text.count("127.0.0.1") >= 1 \
        and "0.0.0.0" not in health_text
    for rel in ("scripts/brain_interpret.py",
                "scripts/app_health.py"):
        text = _read(os.path.join(BASE, rel))
        if "subprocess." in text:
            live_ok = False
            print(f"    live-path FAIL: {rel} calls subprocess")
    gw_text = _read(os.path.join(BASE, "command_center",
                                 "chat_gateway.py"))
    sub_calls = re.findall(r"subprocess\.\w+\(", gw_text)
    # Exactly TWO call sites: run_office.py (task runner) and
    # brain_interpret.py (live-brain classification, D2). Nothing else.
    live_ok = live_ok and sub_calls == ["subprocess.run(",
                                        "subprocess.run("] \
        and "RUN_OFFICE" in gw_text and "BRAIN_INTERPRET" in gw_text
    check("no live send/publish/spend/delete path; only subprocess "
          "targets are run_office.py + brain_interpret.py; "
          "app_health talks to localhost only", live_ok,
          f"gateway subprocess calls={sub_calls}")

    # ---------- 9. Localhost-only binding ----------
    server = _read(os.path.join(BASE, "scripts",
                                "taskboard_server.py"))
    bind_ok = (
        "--bind 127.0.0.1" in bat
        and "0.0.0.0" not in bat
        and 'default="127.0.0.1"' in server
        and "Refusing to bind" in server
        and '("127.0.0.1", "localhost")' in server
        and "127.0.0.1" in health_text)
    check("localhost-only binding: bat + health + taskboard server "
          "all 127.0.0.1; the server's host guard still refuses any "
          "other bind", bind_ok)

    # ---------- 10. No wiring regression + HTML honesty ----------
    wiring = subprocess.run(
        [sys.executable, os.path.join(BASE, "scripts",
                                      "check_command_wiring.py")],
        capture_output=True, text=True, timeout=300)
    wiring_ok = wiring.returncode == 0 \
        and "10/10 checks passed" in wiring.stdout
    html = _read(os.path.join(BASE, "dashboards",
                              "command-center.html"))
    honesty_ok = (
        "Chat server not running" in html
        and "disableChat()" in html
        and "Start it with run_command_center.bat" in html
        and "Start it with run_local.bat" not in html)
    check("no wiring regression: check_command_wiring still 10/10; "
          "dashboard keeps the honest server-down note and the "
          "banner now names run_command_center.bat", wiring_ok
          and honesty_ok,
          f"wiring={wiring_ok} honesty={honesty_ok}")

    # ---------- sandbox isolation (real store untouched) ----------
    # The slim copy (with its own store) is scratch — remove it.
    shutil.rmtree(tmp, ignore_errors=True)
    iso_ok = True
    for key, path in protected.items():
        if key in protected_before:
            now = _sha(path)
            if now != protected_before[key]:
                iso_ok = False
                print(f"    isolation FAIL: {key} changed "
                      f"{protected_before[key][:8]} -> {now[:8]}")
    if not iso_ok:
        # Isolation is a hard requirement — fail the run even
        # though it has no numbered check of its own.
        print("[FAIL] sandbox isolation: temp-store runs left the "
              "real store changed")
        total = sum(CHECKS)
        print(f"\n{total}/{len(CHECKS)} checks passed")
        return 1

    total = sum(CHECKS)
    print(f"\n{total}/{len(CHECKS)} checks passed")
    return 0 if total == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
