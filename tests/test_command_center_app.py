"""One-click Command Center app — 24 tests (Phase 6 follow-up).

Real code under test (stdlib only, temp stores / slim repo copies
only — never the real store/; no network beyond localhost test
ports, no live LLM calls, no send/publish/spend/delete/deploy, $0):

  * scripts/brain_interpret.py — build_prompt (exact KNOWN_TYPES
    tables, JSON-only) + interpret_reply (pure validation: only a
    JSON object naming a listed business + type is "ok"; anything
    else is "unmapped", never an invented type) + the mock-mode
    short-circuit.
  * command_center/chat_gateway.py — run_chat tries the live brain
    FIRST (brain_interpret.py subprocess), falls back to the
    keyword parser when the brain is mock / unmapped / errors.
  * scripts/app_health.py — exit codes 0/1/2 from real servers.
  * scripts/taskboard_server.py — GET /api/health + the localhost
    host guard.
  * run_command_center.bat — starts Ollama (local brain,
    best-effort) + both servers, 127.0.0.1 only, opens the HUD
    dashboard (index.html at http://localhost:8765/ — localhost,
    not 127.0.0.1: the taskboard's CORS allows exactly that
    origin, 2026-12-02 CORS fix); run_local.bat opens the HUD
    at / too (dashboard-only, no taskboard — content assertions,
    not byte-identity: Boss ordered the bat changed 2026-12-02).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest  # noqa: E402 — for the module-scoped repo_copy fixture

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "command_center"))
# scripts/ goes at the END, not position 0: conftest puts
# 00-CEO-Core first so `import control` resolves to the control
# plane (00-CEO-Core/control.py). Inserting scripts/ at 0 would
# shadow it with scripts/control.py (the CLI wrapper) and break
# tests/test_control.py collection with a circular import.
sys.path.append(str(REPO_ROOT / "scripts"))

import app_health  # noqa: E402
import brain_interpret  # noqa: E402
import chat_gateway  # noqa: E402


def _slim_copy(src, dst):
    """Repo copy without the heavy parts (logs, voice models,
    caches, files >20 MB)."""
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
    shutil.copytree(src, dst, ignore=_ignore)


@pytest.fixture(scope="module")
def repo_copy(tmp_path_factory):
    dst = tmp_path_factory.mktemp("cc-app-copy") / "repo"
    _slim_copy(REPO_ROOT, dst)
    return dst


def _start_dashboard(copy_dir, port):
    return subprocess.Popen(
        [sys.executable, "-m", "http.server", str(port),
         "--bind", "127.0.0.1", "--directory",
         str(Path(copy_dir) / "dashboards")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _start_taskboard(copy_dir, port):
    return subprocess.Popen(
        [sys.executable,
         str(Path(copy_dir) / "scripts" / "taskboard_server.py"),
         "--host", "127.0.0.1", "--port", str(port)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _stop(proc):
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=10)
    except Exception:  # noqa: BLE001
        try:
            proc.kill()
        except Exception:  # noqa: BLE001
            pass


def _get(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _wait_health(dash_port, task_port, wait=15):
    code, _, _, _ = app_health.check_health(
        dashboard_port=dash_port, taskboard_port=task_port, wait=wait)
    return code


# ------------------------------------------------------------------
# brain_interpret — pure validation
# ------------------------------------------------------------------

def test_interpret_reply_valid():
    got = brain_interpret.interpret_reply(
        '{"business": "agency", "task_type": "caption_write"}')
    assert got == {"status": "ok", "business": "agency",
                   "task_type": "caption_write"}


def test_interpret_reply_wrapped_json():
    got = brain_interpret.interpret_reply(
        'Sure! {"business": "content", "task_type": "script_write"}')
    assert got["status"] == "ok"
    assert got["business"] == "content"
    assert got["task_type"] == "script_write"


def test_interpret_reply_bad_type():
    got = brain_interpret.interpret_reply(
        '{"business": "agency", "task_type": "teleport"}')
    assert got["status"] == "unmapped"


def test_interpret_reply_bad_json():
    assert brain_interpret.interpret_reply(
        "no json here at all")["status"] == "unmapped"
    assert brain_interpret.interpret_reply("")["status"] == "unmapped"


def test_interpret_reply_explicit_unmapped():
    got = brain_interpret.interpret_reply('{"status": "unmapped"}')
    assert got["status"] == "unmapped"


def test_interpret_reply_wrong_business():
    got = brain_interpret.interpret_reply(
        '{"business": "products", "task_type": "kit_build"}',
        business="agency")
    assert got["status"] == "unmapped"


def test_build_prompt_lists_tables_and_json_only():
    prompt = brain_interpret.build_prompt(
        "write a caption for the Monday reel")
    assert "caption_write" in prompt
    assert "kit_build" in prompt
    assert "script_write" in prompt
    assert "EXACTLY one JSON object" in prompt
    assert "unmapped" in prompt
    # A pinned business lists only that business's types.
    pinned = brain_interpret.build_prompt("build the kit",
                                          business="products")
    assert "kit_build" in pinned
    assert "caption_write" not in pinned


# ------------------------------------------------------------------
# gateway — brain first, keyword fallback
# ------------------------------------------------------------------

def test_run_chat_mock_brain_keyword_fallback(tmp_path):
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat(
        "write a caption for the Monday reel",
        store_dir=str(store_dir))
    assert out["status"] == "draft-ready"
    assert out["interpretation"] == "keyword"
    assert out["brain_status"] == "mock"


def test_run_chat_stubbed_brain_ok(tmp_path, monkeypatch):
    monkeypatch.setattr(
        chat_gateway, "_run_brain_interpret",
        lambda message, **kw: {"status": "ok", "business": "agency",
                               "task_type": "caption_write"})
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat(
        "write a caption for the Monday reel",
        store_dir=str(store_dir))
    assert out["status"] == "draft-ready"
    assert out["interpretation"] == "brain"
    assert out["brain_status"] == "ok"


def test_run_chat_stubbed_brain_unmapped_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(
        chat_gateway, "_run_brain_interpret",
        lambda message, **kw: {"status": "unmapped",
                               "detail": "stubbed"})
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat(
        "write a caption for the Monday reel",
        store_dir=str(store_dir))
    assert out["status"] == "draft-ready"
    assert out["interpretation"] == "keyword"
    assert out["brain_status"] == "unmapped"


def test_run_chat_stubbed_brain_error_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(chat_gateway, "_run_brain_interpret",
                        lambda message, **kw: None)
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat(
        "write a caption for the Monday reel",
        store_dir=str(store_dir))
    assert out["status"] == "draft-ready"
    assert out["interpretation"] == "keyword"
    assert out["brain_status"] == "error"


def test_run_chat_clarify_skips_brain(tmp_path, monkeypatch):
    def _must_not_run(message, **kw):
        raise AssertionError("brain called for empty input")
    monkeypatch.setattr(chat_gateway, "_run_brain_interpret",
                        _must_not_run)
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat("", store_dir=str(store_dir))
    assert out["status"] == "clarify"
    assert out["brain_status"] == "skipped"
    out = chat_gateway.run_chat("x" * 2001, store_dir=str(store_dir))
    assert out["status"] == "clarify"
    assert out["brain_status"] == "skipped"


def test_run_chat_gated_pending_with_brain(tmp_path, monkeypatch):
    monkeypatch.setattr(
        chat_gateway, "_run_brain_interpret",
        lambda message, **kw: {"status": "ok", "business": "agency",
                               "task_type": "outreach_draft"})
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat(
        "send the day 4 outreach email", store_dir=str(store_dir))
    assert out["status"] == "pending-approval"
    assert out["gated_action"] == "send"
    assert out["interpretation"] == "brain"
    assert "output" not in out["result"]  # worker never ran


# ------------------------------------------------------------------
# app_health — exit codes
# ------------------------------------------------------------------

def test_health_check_codes_fake_probe():
    up = lambda url: True  # noqa: E731
    down = lambda url: False  # noqa: E731
    assert app_health.check_health(
        wait=0, probe=up)[0] == 0
    assert app_health.check_health(
        wait=0, probe=lambda u: "8765" in u)[0] == 1
    assert app_health.check_health(
        wait=0, probe=down)[0] == 2


def test_health_main_both_up(repo_copy):
    dash = _start_dashboard(repo_copy, 18765)
    task = _start_taskboard(repo_copy, 18766)
    try:
        assert _wait_health(18765, 18766, wait=15) == 0
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "app_health.py"),
             "--dashboard-port", "18765", "--taskboard-port", "18766",
             "--wait", "5"],
            capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0
        assert "[ok] dashboard" in proc.stdout
        assert "[ok] taskboard" in proc.stdout
    finally:
        _stop(dash)
        _stop(task)


def test_health_main_taskboard_down(repo_copy):
    dash = _start_dashboard(repo_copy, 18765)
    task = _start_taskboard(repo_copy, 18766)
    try:
        assert _wait_health(18765, 18766, wait=15) == 0
        _stop(task)
        task = None
        time.sleep(1)
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "app_health.py"),
             "--dashboard-port", "18765", "--taskboard-port", "18766",
             "--wait", "3"],
            capture_output=True, text=True, timeout=60)
        assert proc.returncode == 1
        assert "[X] taskboard" in proc.stdout
    finally:
        _stop(dash)
        _stop(task)


def test_health_main_dashboard_down(repo_copy):
    dash = _start_dashboard(repo_copy, 18765)
    task = _start_taskboard(repo_copy, 18766)
    try:
        assert _wait_health(18765, 18766, wait=15) == 0
        _stop(dash)
        dash = None
        time.sleep(1)
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "app_health.py"),
             "--dashboard-port", "18765", "--taskboard-port", "18766",
             "--wait", "3"],
            capture_output=True, text=True, timeout=60)
        assert proc.returncode == 2
        assert "[X] dashboard" in proc.stdout
    finally:
        _stop(dash)
        _stop(task)


def test_api_health_endpoint(repo_copy):
    task = _start_taskboard(repo_copy, 18768)
    try:
        # Dashboard 18767 is down, so the combined code is 2
        # (dashboard down) — but the taskboard itself must answer
        # /api/health.
        assert _wait_health(18767, 18768, wait=15) == 2
        status, body = _get("http://127.0.0.1:18768/api/health")
        assert status == 200
        assert json.loads(body).get("status") == "ok"
        status, _body = _get("http://127.0.0.1:18768/api/nope")
        assert status == 404
    finally:
        _stop(task)


# ------------------------------------------------------------------
# one-click entry + localhost-only
# ------------------------------------------------------------------

def test_bat_starts_both_servers():
    bat = (REPO_ROOT / "run_command_center.bat").read_text(
        encoding="utf-8")
    assert "taskboard_server.py" in bat
    assert "http.server 8765" in bat
    assert "app_health.py" in bat
    # HUD dashboard (2026-12-02): the bat opens the HUD landing
    # page at the root URL; the Command Center's 21 modules live
    # at command-center.html, linked from it. localhost, NOT
    # 127.0.0.1: the taskboard's CORS allows exactly the
    # localhost:8765 origin (2026-12-02 CORS fix, verified in a
    # real browser) — opening 127.0.0.1:8765 would show the
    # dashboard as "Taskboard: not running".
    assert 'start "" "http://localhost:8765/"' in bat
    # One-click also starts Ollama (the local brain) when installed.
    assert "ollama serve" in bat


def test_bat_localhost_only():
    bat = (REPO_ROOT / "run_command_center.bat").read_text(
        encoding="utf-8")
    assert "--bind 127.0.0.1" in bat
    assert "0.0.0.0" not in bat
    assert "127.0.0.1:8765" in bat
    assert "127.0.0.1:8766" in bat


def test_run_local_bat_hud_content():
    # Boss's order 2026-12-02: run_local.bat now opens the HUD at /
    # instead of /command-center.html. The old byte-identical-to-
    # backup guard deliberately broke by that order (renamed from
    # test_run_local_bat_untouched), so this test asserts the
    # intended content instead — mirroring
    # scripts/check_command_center_app.py. It must still FAIL if
    # the bat regresses: wrong URL, taskboard started, or
    # command-center.html no longer mentioned (still reachable).
    text = (REPO_ROOT / "run_local.bat").read_text(encoding="utf-8")
    # Opens the HUD at the root URL (localhost, per the CORS fix).
    assert 'start "" "http://localhost:8765/"' in text
    # Dashboard-only: states it does not run the taskboard.
    assert "Does not run the taskboard" in text
    # Command Center still named as the reachable page.
    assert "command-center.html" in text
    # And the taskboard is really NOT started: no uncommented line
    # may invoke taskboard_server.py (the REM line naming it as the
    # manual alternative is fine).
    live_lines = [ln for ln in text.splitlines()
                  if not ln.strip().upper().startswith("REM")]
    assert not any("taskboard_server.py" in ln for ln in live_lines)


def test_taskboard_host_guard_refuses_other_binds():
    proc = subprocess.run(
        [sys.executable,
         str(REPO_ROOT / "scripts" / "taskboard_server.py"),
         "--host", "0.0.0.0", "--port", "18769"],
        capture_output=True, text=True, timeout=30)
    assert proc.returncode == 2
    assert "Refusing to bind" in proc.stdout


# ------------------------------------------------------------------
# no live paths + HTML honesty
# ------------------------------------------------------------------

def test_no_live_paths_in_new_files():
    banned = ("gmail_send(", "requests.", "http.client", "os.system",
              "eval(", "exec(", "openai", "anthropic", "vapi",
              "twilio", "stripe", "paypal", "instagram")
    for rel in ("scripts/brain_interpret.py",):
        text = (REPO_ROOT / rel).read_text(encoding="utf-8").lower()
        hits = [b for b in banned if b in text]
        assert not hits, f"{rel} contains {hits}"
    health = (REPO_ROOT / "scripts" / "app_health.py").read_text(
        encoding="utf-8")
    assert "https://" not in health
    assert "0.0.0.0" not in health
    for rel in ("scripts/brain_interpret.py",
                "scripts/app_health.py"):
        assert "subprocess." not in (REPO_ROOT / rel).read_text(
            encoding="utf-8")
    gw = (REPO_ROOT / "command_center" / "chat_gateway.py").read_text(
        encoding="utf-8")
    # Exactly TWO subprocess call sites: run_office.py (task
    # runner) and brain_interpret.py (live-brain classification).
    assert re.findall(r"subprocess\.\w+\(", gw) == [
        "subprocess.run(", "subprocess.run("]
    assert "RUN_OFFICE" in gw and "BRAIN_INTERPRET" in gw
    assert "RUN_OFFICE" in gw and "BRAIN_INTERPRET" in gw


def test_html_server_down_note_and_banner():
    html = (REPO_ROOT / "dashboards" / "command-center.html").read_text(
        encoding="utf-8")
    assert "Chat server not running" in html
    assert "disableChat()" in html
    assert "Start it with run_command_center.bat" in html
    assert "Start it with run_local.bat" not in html
