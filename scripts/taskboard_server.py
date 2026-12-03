#!/usr/bin/env python3
"""Task board server — Talvenor Master OS (Phase 9).

A tiny local web server (stdlib only) that serves the task board page
and a small JSON API. It does NOT run tasks — it only queues them.
The bridge cron (every 10 minutes) picks queued tasks up, does real
work (drafts/results only), and marks them done.

Endpoints (localhost only — the decide endpoint needs the per-run
approval token, never expose publicly):
  GET  /                -> dashboards/taskboard.html
  GET  /taskboard.html  -> the board page
  GET  /api/status      -> dashboards/status.json (fresh read)
  GET  /api/tasks       -> {"records": [...]} from store/tasks.json
  POST /api/tasks       -> validate + append one queued record:
      {"title": "...", "type": "research",
       "business": "agency", "payload": {...}}
      title: non-empty string, max 200 chars (required)
      type: snake_case task type, e.g. research, caption_write (required)
      business: agency | digital-product | content (default: agency)
      payload: object (optional, default {})
      priority: integer, higher drains first (optional, default 0)
      depends_on: list of task ids that must be done first (optional)
      max_retries: integer >= 0 (optional, default 0)
      idempotency_key: string (optional) — a second POST with a key
        that already exists returns 200 + the existing record, and
        queues nothing new
      -> 201 with the created record:
      {"id": "...", "status": "queued", "business": "agency",
       "type": "research", "title": "...", "payload": {...},
       "queued_at": "...", "priority": 0, "depends_on": [],
       "retries": 0, "max_retries": 0, "cancelled": false,
       "idempotency_key": null, "last_error": null}
  DELETE /api/tasks/<id> -> cancel one QUEUED task only (done/failed
      tasks cannot be deleted — history stays); missing id -> 404,
      non-queued -> 409.
  GET  /api/approvals    -> {"pending": [...]} via the REAL approval
      gateway (ApprovalCentre) — enriched records with allowed gate
      words, age and TTL expiry (same as the CLI's list command).
  POST /api/approvals/decide -> {"id": "...", "decision": "approve" |
      "reject", "gate_word": "..."} — approve REQUIRES the exact gate
      word; reject needs none. Both go straight through
      ApprovalCentre.decide -> the gateway (approve/reject). Wrong
      gate word, expired record, already-decided or unknown id ->
      400 with the gateway's own message. -> 200 with the decided
      record + the fresh pending list. FOUNDER OS F10: this endpoint
      also REQUIRES the per-run token (printed to the server console
      at start) as the X-Taskboard-Token header — missing or wrong
      token -> 401, decision NOT applied. The id must be a 12-char
      hex approval id, else 400. CORS is allowed ONLY for the
      Command Center origin (http://localhost:8765); no other origin.

Environment (optional — defaults are the real repo paths, like the
MCP server's TALVENOR_MCP_* vars):
  TALVENOR_TASKBOARD_TASKS  — tasks JSON path
  TALVENOR_TASKBOARD_STATUS — status JSON path (/api/status)
  TALVENOR_TASKBOARD_PAGE   — board HTML path (/)
  TALVENOR_TASKBOARD_APPROVALS — approvals JSON path (/api/approvals)

Environment (optional — defaults are the real repo paths, like the
MCP server's TALVENOR_MCP_* vars):
  TALVENOR_TASKBOARD_TASKS  — tasks JSON path
  TALVENOR_TASKBOARD_STATUS — status JSON path (/api/status)
  TALVENOR_TASKBOARD_PAGE   — board HTML path (/)
Set them to TEMP paths in tests so the real store stays untouched.

Run:  python3 scripts/taskboard_server.py [--port 8766]
Then: http://localhost:8766/

Stdlib only. No send, no publish, no spend, no delete.
"""

import argparse
import base64
import hmac
import io
import json
import os
import re
from urllib.parse import parse_qs, urlsplit
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import wave
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "00-CEO-Core"))

from audit import audit_log  # noqa: E402
from store_io import read_json, write_json_atomic  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASHBOARDS_DIR = os.path.join(BASE, "dashboards")
TASKS_PATH = os.environ.get(
    "TALVENOR_TASKBOARD_TASKS", os.path.join(BASE, "store", "tasks.json"))
STATUS_PATH = os.environ.get(
    "TALVENOR_TASKBOARD_STATUS", os.path.join(DASHBOARDS_DIR, "status.json"))
BOARDPAGE_PATH = os.environ.get(
    "TALVENOR_TASKBOARD_PAGE", os.path.join(DASHBOARDS_DIR, "taskboard.html"))
APPROVALS_PATH = os.environ.get(
    "TALVENOR_TASKBOARD_APPROVALS",
    os.path.join(BASE, "store", "approvals.json"))
# Dashboard voice hand-off (2026-12-03): one turn runs as a
# SUBPROCESS (scripts/voice_turn.py) so this server stays stdlib-only
# — vosk / sherpa-onnx / piper-tts never load into this process.
VOICE_TURN_SCRIPT = os.path.join(BASE, "scripts", "voice_turn.py")
# One voice turn: brain classify (60s) + answer (120s) + run_office
# (300s) can stack on a cold first load — the browser waits 420s.
VOICE_TURN_TIMEOUT_S = 420
# 30 s of 16 kHz mono 16-bit audio is ~1 MB; 8 MB is a generous cap.
VOICE_MAX_WAV_BYTES = 8 * 1024 * 1024
# F2 batch 1 — the ONLY cross-origin caller allowed: the Command
# Center served by run_local.bat on localhost:8765. Never broaden.
COMMAND_CENTER_ORIGIN = "http://localhost:8765"
# FOUNDER OS F10 (H3b) — per-run approval token. main() generates one
# random token per server start and prints it to the console ONLY;
# it is never written to a file. POST /api/approvals/decide requires
# it as the X-Taskboard-Token header (401 without it). GET endpoints
# stay open (read-only). Fail closed: while this is None (server not
# started via main()), no decide request is accepted. Tests set it
# directly (see tests/test_command_center.py).
TASKBOARD_TOKEN = None
# FOUNDER OS F10 (H3c) — approval ids are uuid.uuid4().hex[:12]
# (12 hex chars, see human_approval_gateway.request).
APPROVAL_ID_RE = re.compile(r"^[0-9a-f]{12}$")

BUSINESSES = ("agency", "digital-product", "content")
TYPE_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
MAX_TITLE_LEN = 200

_store_lock = threading.Lock()


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _read_tasks():
    # Phase 1 (Unified OS): locked read via store_io; a corrupt file
    # reads as empty (same as before — the board never crashes on it).
    try:
        data = read_json(TASKS_PATH,
                         default={"schema": "tasks-v1", "records": []})
    except json.JSONDecodeError:
        return []
    records = data.get("records", []) if isinstance(data, dict) else []
    return list(records) if isinstance(records, list) else []


def _write_tasks(records):
    # Phase 1 (Unified OS): atomic write — the in-process _store_lock
    # stays (same-process threads); store_io adds the cross-process
    # file lock.
    write_json_atomic(TASKS_PATH, {"schema": "tasks-v1", "records": records})


def _approval_centre():
    """The REAL approval centre (F2 batch 1) — imported lazily so a
    broken gateway only fails the approvals endpoints, never the
    task board. All reads/writes go through the gateway; this
    server never touches approvals.json itself."""
    from approval_centre import ApprovalCentre  # noqa: PLC0415
    return ApprovalCentre(approvals_path=APPROVALS_PATH)


def _command_center_dir():
    """command_center/ on sys.path (once) — the chat gateway and
    the event stream live there, not in scripts/."""
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "command_center")
    if path not in sys.path:
        sys.path.insert(0, path)
    return path


def _chat_gateway():
    """The Command Center chat gateway (Phase 6 item 3) — imported
    lazily so a broken gateway only fails /api/chat, never the
    task board. It runs tasks through run_office.py; this server
    never executes a gated action itself."""
    _command_center_dir()
    import chat_gateway  # noqa: PLC0415
    return chat_gateway


def _event_stream():
    """The live event feed (Phase 6 item 3) — pure reads from the
    event-bus log + the store files."""
    _command_center_dir()
    import event_stream  # noqa: PLC0415
    return event_stream


def validate_task_body(body):
    """POST body -> (record dict, None) or (None, error string)."""
    if not isinstance(body, dict):
        return None, "Body must be a JSON object."
    title = body.get("title")
    if not isinstance(title, str) or not title.strip():
        return None, "Field 'title' is required (non-empty string)."
    if len(title.strip()) > MAX_TITLE_LEN:
        return None, f"Field 'title' is too long (max {MAX_TITLE_LEN} chars)."
    task_type = body.get("type")
    if not isinstance(task_type, str) or not TYPE_RE.match(task_type):
        return None, ("Field 'type' is required (snake_case, e.g. "
                      "'research' or 'caption_write').")
    business = body.get("business", "agency")
    if business not in BUSINESSES:
        return None, ("Field 'business' must be one of: "
                      + ", ".join(BUSINESSES) + ".")
    payload = body.get("payload", {})
    if not isinstance(payload, dict):
        return None, "Field 'payload' must be an object."
    # Phase 1 (Unified OS) tasks-v1 fields.
    priority = body.get("priority", 0)
    if isinstance(priority, bool) or not isinstance(priority, int):
        return None, "Field 'priority' must be an integer."
    depends_on = body.get("depends_on", [])
    if (not isinstance(depends_on, list)
            or any(not isinstance(d, str) for d in depends_on)):
        return None, "Field 'depends_on' must be a list of task ids."
    max_retries = body.get("max_retries", 0)
    if (isinstance(max_retries, bool) or not isinstance(max_retries, int)
            or max_retries < 0):
        return None, "Field 'max_retries' must be an integer >= 0."
    idempotency_key = body.get("idempotency_key")
    if idempotency_key is not None and (
            not isinstance(idempotency_key, str)
            or not idempotency_key.strip()
            or len(idempotency_key) > 128):
        return None, ("Field 'idempotency_key' must be a non-empty "
                      "string (max 128 chars).")
    if body.get("cancelled") not in (None, False):
        return None, "A new task cannot be created cancelled."
    if body.get("retries") not in (None, 0):
        return None, "Field 'retries' starts at 0."
    record = {
        "id": uuid.uuid4().hex[:12],
        "status": "queued",
        "business": business,
        "type": task_type,
        "title": title.strip(),
        "payload": payload,
        "priority": priority,
        "depends_on": depends_on,
        "retries": 0,
        "max_retries": max_retries,
        "cancelled": False,
        "idempotency_key": idempotency_key,
        "last_error": None,
        "queued_at": _now_iso(),
    }
    return record, None


def _cpu_times():
    """(idle, total) CPU ticks, or None. POSIX reads /proc/stat;
    Windows uses ctypes GetSystemTimes (kernel time includes idle
    there, so total = kernel + user). Stdlib only; any failure
    returns None — the caller shows 'unknown', never a guess."""
    try:
        if os.name == "nt":
            import ctypes

            class _Times(ctypes.Structure):
                _fields_ = [("low", ctypes.c_ulong),
                            ("high", ctypes.c_ulong)]

            idle = _Times()
            kernel = _Times()
            user = _Times()
            if not ctypes.windll.kernel32.GetSystemTimes(
                    ctypes.byref(idle), ctypes.byref(kernel),
                    ctypes.byref(user)):
                return None

            def _v(t):
                return (t.high << 32) + t.low
            return _v(idle), _v(kernel) + _v(user)
        with open("/proc/stat", "r", encoding="utf-8") as f:
            parts = f.readline().split()
        if not parts or parts[0] != "cpu":
            return None
        nums = [int(x) for x in parts[1:]]
        idle = nums[3] + (nums[4] if len(nums) > 4 else 0)
        return idle, sum(nums)
    except Exception:
        return None


def _cpu_percent():
    """Real CPU use % over a 0.25 s sample, or None. Two samples are
    needed for a delta, so this blocks the (threaded) handler
    briefly; the dashboard polls it rarely."""
    try:
        first = _cpu_times()
        if first is None:
            return None
        time.sleep(0.25)
        second = _cpu_times()
        if second is None:
            return None
        total = second[1] - first[1]
        if total <= 0:
            return None
        return round(100.0 * (1.0 - (second[0] - first[0]) / total), 1)
    except Exception:
        return None


def _memory_percent():
    """Real memory use %, or None. Windows: GlobalMemoryStatusEx
    (dwMemoryLoad); POSIX: /proc/meminfo MemTotal/MemAvailable."""
    try:
        if os.name == "nt":
            import ctypes

            class _Mem(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong),
                            ("memory_load", ctypes.c_ulong),
                            ("total_phys", ctypes.c_ulonglong),
                            ("avail_phys", ctypes.c_ulonglong),
                            ("total_page", ctypes.c_ulonglong),
                            ("avail_page", ctypes.c_ulonglong),
                            ("total_virtual", ctypes.c_ulonglong),
                            ("avail_virtual", ctypes.c_ulonglong),
                            ("avail_ext", ctypes.c_ulonglong)]

            m = _Mem()
            m.length = ctypes.sizeof(m)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(
                    ctypes.byref(m)):
                return None
            return float(m.memory_load)
        total = avail = None
        with open("/proc/meminfo", "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    total = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail = int(line.split()[1])
                if total is not None and avail is not None:
                    break
        if not total:
            return None
        return round(100.0 * (1.0 - avail / total), 1)
    except Exception:
        return None


def _system_snapshot():
    """Read-only local resource numbers for the dashboard's System
    Monitor. Disk via shutil (always real); CPU/memory via the
    helpers above. Any unmeasurable value stays null."""
    try:
        du = shutil.disk_usage(BASE)
        disk_used = round(100.0 * (1.0 - du.free / du.total), 1) \
            if du.total else None
        disk = {"used_percent": disk_used,
                "free_gb": round(du.free / 1e9, 1),
                "total_gb": round(du.total / 1e9, 1)}
    except Exception:
        disk = {"used_percent": None, "free_gb": None, "total_gb": None}
    return {"cpu_percent": _cpu_percent(),
            "memory_percent": _memory_percent(),
            "disk_used_percent": disk["used_percent"],
            "disk_free_gb": disk["free_gb"],
            "disk_total_gb": disk["total_gb"],
            "platform": sys.platform}


def _voice_status():
    """Dashboard voice hand-off availability — a read-only probe.

    Engines are probed with importlib.find_spec (no import); model
    files are checked through the voice modules' own path helpers
    (the source of truth for where models live). Nothing here imports
    vosk / sherpa-onnx / piper — a missing engine reports False with
    a clear detail, never a crash. "available" means a full turn can
    run in at least one language."""
    import importlib.util

    def _has_spec(name):
        try:
            return importlib.util.find_spec(name) is not None
        except Exception:
            return False

    script_exists = os.path.exists(VOICE_TURN_SCRIPT)
    stt = {"bn": False, "en": False}
    tts = {"bn": False, "en": False}
    problems = []
    if not script_exists:
        problems.append("scripts/voice_turn.py missing")
    try:
        # NOTE: `import voice.listen` binds the `listen` FUNCTION
        # (the package __init__ imports it), not the submodule — so
        # load the submodules via import_module, which returns the
        # real module from sys.modules.
        import importlib
        sys.path.insert(0, os.path.join(BASE, "00-CEO-Core"))
        vlisten = importlib.import_module("voice.listen")
        vspeak = importlib.import_module("voice.speak")
        if _has_spec("vosk"):
            try:
                vlisten._vosk_model_path()
                stt["en"] = True
            except Exception:
                problems.append("Vosk English model missing")
        else:
            problems.append("vosk not installed (pip install vosk)")
        if _has_spec("sherpa_onnx"):
            try:
                vlisten._sherpa_model_files()
                stt["bn"] = True
            except Exception:
                problems.append("sherpa Bengali model incomplete")
        else:
            problems.append("sherpa-onnx not installed "
                            "(pip install sherpa-onnx)")
        if _has_spec("piper"):
            for lang in ("bn", "en"):
                try:
                    vspeak.voice_file(lang)
                    tts[lang] = True
                except Exception:
                    problems.append(f"Piper voice file missing ({lang})")
        else:
            problems.append("piper-tts not installed (pip install piper-tts)")
    except Exception as exc:  # voice modules unreadable — honest unknown
        problems.append(f"voice modules unreadable: {exc}")
    available = script_exists and (
        (stt["bn"] and tts["bn"]) or (stt["en"] and tts["en"]))
    if available:
        langs = "+".join(l for l in ("bn", "en") if stt[l] and tts[l])
        detail = f"ready ({langs})"
    else:
        detail = "; ".join(problems) + " — see 00-CEO-Core/VOICE-SETUP.md"
    return {"available": available,
            "stt": stt, "tts": tts,
            "endpoint": "/api/voice/turn",
            "status_endpoint": "/api/voice/status",
            "turn_based": True,
            "interruptible": False,
            "brain_first": "ollama:qwen2.5-coder:1.5b",
            "detail": detail}


def _parse_voice_turn_stdout(stdout):
    """voice_turn.py prints exactly one JSON line. Take the whole
    stdout first; if other lines crept in, take the last JSON object
    line that carries a status (same pattern as the chat gateway's
    _parse_result_stdout)."""
    text = (stdout or "").strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    for line in reversed(text.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and "status" in parsed:
            return parsed
    return None


class TaskboardHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # keep stdout quiet
        pass

    def _cors_headers(self):
        # F2 batch 1 — Command Center only (localhost:8765). The
        # task board's other endpoints stay same-origin (no CORS).
        # F2 batch 2 — GET /api/tasks also sends these headers so
        # the Command Center's Task Center can live-read the queue.
        self.send_header("Access-Control-Allow-Origin",
                         COMMAND_CENTER_ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers",
                         "Content-Type, X-Taskboard-Token")

    def _send_json(self, status, obj, cors=False):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if cors:
            self._cors_headers()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path, content_type):
        try:
            with open(path, "rb") as f:
                body = f.read()
        except OSError:
            self._send_json(404, {"error": f"File not found: {path}"})
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/taskboard.html"):
            self._send_file(BOARDPAGE_PATH, "text/html; charset=utf-8")
        elif self.path == "/api/status":
            self._send_file(STATUS_PATH, "application/json; charset=utf-8")
        elif self.path == "/api/health":
            # One-click app — startup health probe (app_health.py):
            # the taskboard answers even when nothing else is up.
            self._send_json(200, {"status": "ok",
                                  "service": "taskboard",
                                  "port": self.server.server_address[1]},
                            cors=True)
        elif self.path == "/api/system":
            # HUD System Monitor — read-only local resource numbers
            # (disk / memory / CPU). Same localhost:8765 origin rule
            # as the other CORS endpoints; never broadened.
            self._send_json(200, _system_snapshot(), cors=True)
        elif self.path == "/api/voice/status":
            # Dashboard voice hand-off — read-only availability probe
            # (engines + model files + script). Same localhost:8765
            # origin rule as the other CORS endpoints; never broadened.
            self._send_json(200, _voice_status(), cors=True)
        elif self.path == "/api/tasks":
            # F2 batch 2 — CORS for the Command Center's Task Center
            # (same origin restriction as /api/approvals: localhost:8765
            # only). Read-only list; the page never queues from here.
            with _store_lock:
                records = _read_tasks()
            self._send_json(200, {"records": records}, cors=True)
        elif self.path.split("?", 1)[0] == "/api/events":
            # Phase 6 item 3 — live event feed for the Command
            # Center's module 12: real events from the bus log +
            # task + approval state. Pure reads, no execution.
            try:
                query = parse_qs(urlsplit(self.path).query)
                limit = int((query.get("limit") or ["50"])[0])
                limit = max(1, min(limit, 200))
                event_type = (query.get("type") or [None])[0]
            except (ValueError, TypeError):
                self._send_json(400, {"error": "Bad ?limit= value."},
                                cors=True)
                return
            try:
                data = _event_stream().feed(limit=limit)
                if event_type:
                    data["events"] = [e for e in data["events"]
                                      if e["type"] == event_type]
            except Exception as exc:  # feed error — 500, not a crash
                self._send_json(500, {"error": str(exc)}, cors=True)
                return
            self._send_json(200, data, cors=True)
        elif self.path == "/api/approvals":
            # F2 batch 1 — pending approvals via the REAL gateway.
            try:
                with _store_lock:
                    pending = _approval_centre().list_pending()
            except Exception as exc:  # gateway/file error — 500, not a crash
                self._send_json(500, {"error": str(exc)}, cors=True)
                return
            self._send_json(200, {"pending": pending}, cors=True)
        else:
            self._send_json(404, {"error": f"Unknown path: {self.path}"})

    def do_OPTIONS(self):
        # F2 batch 1 — preflight for the Command Center's JSON POSTs.
        # Phase 6 item 3 — /api/chat is a JSON POST too.
        # Voice hand-off (2026-12-03) — /api/voice/turn is a WAV POST.
        if self.path.startswith(("/api/approvals", "/api/chat",
                                 "/api/voice")):
            self.send_response(204)
            self._cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self._send_json(404, {"error": f"Unknown path: {self.path}"})

    def _read_json_body(self):
        """POST body -> (parsed dict, None) or (None, error string)."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None, "Invalid Content-Length."
        if length <= 0 or length > 65536:
            return None, "Body is empty or too large."
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None, "Body is not valid JSON."
        if not isinstance(body, dict):
            return None, "Body must be a JSON object."
        return body, None

    def _handle_approve_decide(self):
        # F10 (H3b) — per-run token, checked FIRST. The token is
        # printed to the server console at start; Boss types it into
        # the Approval Center. Missing or wrong token -> 401 and the
        # decision is NOT applied. Fail closed: while no token was
        # issued (TASKBOARD_TOKEN is None), nothing is accepted.
        token = self.headers.get("X-Taskboard-Token")
        if TASKBOARD_TOKEN is None or token is None \
                or not hmac.compare_digest(token, TASKBOARD_TOKEN):
            self._send_json(401, {
                "error": "Missing or wrong approval token. Copy the "
                         "token from the taskboard server console into "
                         "the Approval Center and try again."}, cors=True)
            return
        # F2 batch 1 — POST /api/approvals/decide, straight through
        # ApprovalCentre.decide -> the gateway. No new approval path.
        body, error = self._read_json_body()
        if error is not None:
            self._send_json(400, {"error": error}, cors=True)
            return
        approval_id = body.get("id")
        if not isinstance(approval_id, str) or not approval_id.strip():
            self._send_json(400, {"error": "Field 'id' is required."},
                            cors=True)
            return
        # F10 (H3c) — approval ids are 12 hex chars. Anything else
        # cannot be a real id; reject it before it reaches the gateway.
        if not APPROVAL_ID_RE.match(approval_id.strip()):
            self._send_json(400, {
                "error": "Field 'id' must be a 12-character hex "
                         "approval id."}, cors=True)
            return
        decision = body.get("decision")
        if decision not in ("approve", "reject"):
            self._send_json(400, {
                "error": "Field 'decision' must be 'approve' or 'reject'."},
                cors=True)
            return
        gate_word = body.get("gate_word")
        if decision == "approve":
            if not isinstance(gate_word, str) or not gate_word:
                self._send_json(400, {
                    "error": "Field 'gate_word' is required to approve."},
                    cors=True)
                return
        try:
            with _store_lock:
                centre = _approval_centre()
                record = centre.decide(approval_id, decision,
                                       gate_word=gate_word)
                pending = centre.list_pending()
        except ValueError as exc:
            # Gateway's own errors: wrong gate word, expired record,
            # already decided — surfaced unchanged.
            self._send_json(400, {"error": str(exc)}, cors=True)
            return
        except KeyError as exc:
            # Gateway's _find: unknown id is a client error, not a
            # server error.
            self._send_json(400, {"error": str(exc)}, cors=True)
            return
        except Exception as exc:  # gateway/file error — 500, not a crash
            self._send_json(500, {"error": str(exc)}, cors=True)
            return
        audit_log("approval_decided", {
            "approval_id": approval_id, "decision": decision,
            "status": record.get("status"),
        }, audit_path=os.path.join(os.path.dirname(APPROVALS_PATH),
                                   "audit.log"))
        self._send_json(200, {"record": record, "pending": pending},
                        cors=True)

    def _handle_chat(self):
        # Phase 6 item 3 — POST /api/chat: one typed instruction
        # -> chat_gateway.run_chat -> run_office.py (the existing
        # CLI routing). Draft-only until the gate okays; a gated
        # action comes back PENDING and is decided in module 11.
        # NOT token-gated — same as POST /api/tasks (M-19): the
        # chat is a local-only draft path; the token gates only
        # the decide action.
        body, error = self._read_json_body()
        if error is not None:
            self._send_json(400, {"error": error}, cors=True)
            return
        message = body.get("message")
        if not isinstance(message, str) or not message.strip():
            self._send_json(400, {
                "error": "Field 'message' is required (non-empty "
                         "string)."}, cors=True)
            return
        if len(message) > 2000:
            self._send_json(400, {
                "error": "Field 'message' is too long (max 2000 "
                         "characters)."}, cors=True)
            return
        business = body.get("business")
        if business is not None and business not in (
                "agency", "products", "content"):
            self._send_json(400, {
                "error": "Field 'business' must be agency, products "
                         "or content."}, cors=True)
            return
        try:
            result = _chat_gateway().run_chat(
                message, business=business)
        except Exception as exc:  # gateway error — 500, not a crash
            self._send_json(500, {"error": str(exc)}, cors=True)
            return
        self._send_json(200, result, cors=True)

    def _handle_voice_turn(self):
        # Dashboard voice hand-off — POST /api/voice/turn?lang=bn|en.
        # Body: one 16 kHz mono WAV. Runs scripts/voice_turn.py as a
        # SUBPROCESS (this server stays stdlib-only). NOT token-gated
        # (same as /api/chat: a local draft path; the token gates
        # only the decide action). Spoken gate words only write
        # PENDING via the ApprovalGateway, never execute. Turn-based
        # — talking over the reply is not supported.
        query = parse_qs(urlsplit(self.path).query)
        lang = (query.get("lang") or ["bn"])[0].lower()
        if lang not in ("bn", "en"):
            self._send_json(400, {
                "status": "error",
                "detail": "Query ?lang= must be bn or en."}, cors=True)
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._send_json(400, {
                "status": "error",
                "detail": "Invalid Content-Length."}, cors=True)
            return
        if length <= 0 or length > VOICE_MAX_WAV_BYTES:
            self._send_json(400, {
                "status": "error",
                "detail": f"Body is empty or too large (max "
                          f"{VOICE_MAX_WAV_BYTES} bytes)."}, cors=True)
            return
        try:
            raw = self.rfile.read(length)
        except OSError as exc:
            self._send_json(400, {
                "status": "error",
                "detail": f"Could not read the audio body: {exc}"},
                cors=True)
            return
        # Fast fail: the body must be a readable mono 16-bit WAV —
        # anything else is a client error, not a turn.
        try:
            with wave.open(io.BytesIO(raw), "rb") as wav:
                if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
                    raise ValueError(
                        f"WAV must be mono 16-bit PCM "
                        f"(channels={wav.getnchannels()}, "
                        f"sampwidth={wav.getsampwidth()})")
        except Exception as exc:  # noqa: BLE001 — bad audio is a 400
            self._send_json(400, {
                "status": "error",
                "detail": f"Body is not a mono 16-bit WAV: {exc}"},
                cors=True)
            return
        if not os.path.exists(VOICE_TURN_SCRIPT):
            self._send_json(500, {
                "status": "error",
                "detail": "scripts/voice_turn.py is missing."}, cors=True)
            return
        try:
            with tempfile.TemporaryDirectory(prefix="voice-turn-") as tmp:
                wav_in = os.path.join(tmp, "in.wav")
                wav_out = os.path.join(tmp, "reply.wav")
                with open(wav_in, "wb") as f:
                    f.write(raw)
                cmd = [sys.executable, VOICE_TURN_SCRIPT,
                       "--wav-in", wav_in, "--lang", lang,
                       "--wav-out", wav_out,
                       "--approvals-path", APPROVALS_PATH,
                       "--store-dir", os.path.dirname(TASKS_PATH)]
                try:
                    proc = subprocess.run(
                        cmd, capture_output=True, text=True,
                        timeout=VOICE_TURN_TIMEOUT_S)
                except subprocess.TimeoutExpired:
                    self._send_json(504, {
                        "status": "error",
                        "detail": f"Voice turn timed out after "
                                  f"{VOICE_TURN_TIMEOUT_S}s — the brain "
                                  f"may still be loading on first use; "
                                  f"try again."}, cors=True)
                    return
                data = _parse_voice_turn_stdout(proc.stdout)
                if data is None:
                    tail = (proc.stderr or proc.stdout or "")[-500:]
                    self._send_json(500, {
                        "status": "error",
                        "detail": f"voice_turn.py exited "
                                  f"{proc.returncode} without a result: "
                                  f"{tail.strip() or 'no output'}"},
                        cors=True)
                    return
                audio_b64 = None
                if data.get("status") == "ok" and data.get("audio") \
                        and os.path.exists(wav_out):
                    with open(wav_out, "rb") as f:
                        audio_b64 = base64.b64encode(f.read()).decode("ascii")
                data["audio_b64"] = audio_b64
                data["audio_mime"] = "audio/wav" if audio_b64 else None
                # Audit: lengths + gate action only — never the heard
                # text or the reply (Boss's own speech stays local).
                audit_log("voice_turn", {
                    "lang": lang,
                    "heard_chars": len(data.get("heard") or ""),
                    "gated_action": data.get("gated_action"),
                    "status": data.get("status"),
                }, audit_path=os.path.join(
                    os.path.dirname(APPROVALS_PATH), "audit.log"))
                self._send_json(
                    200 if data.get("status") == "ok" else 503,
                    data, cors=True)
        except Exception as exc:  # noqa: BLE001 — server error, not a crash
            self._send_json(500, {
                "status": "error",
                "detail": f"Voice turn failed: {exc}"}, cors=True)

    def do_POST(self):
        if self.path == "/api/approvals/decide":
            self._handle_approve_decide()
            return
        if self.path == "/api/chat":
            self._handle_chat()
            return
        if urlsplit(self.path).path == "/api/voice/turn":
            self._handle_voice_turn()
            return
        if self.path != "/api/tasks":
            self._send_json(404, {"error": f"Unknown path: {self.path}"})
            return
        body, error = self._read_json_body()
        if error is not None:
            self._send_json(400, {"error": error})
            return
        record, error = validate_task_body(body)
        if error is not None:
            self._send_json(400, {"error": error})
            return
        with _store_lock:
            # Re-read first: the bridge may have written meanwhile.
            records = _read_tasks()
            key = record.get("idempotency_key")
            if key:
                existing = next(
                    (r for r in records
                     if r.get("idempotency_key") == key), None)
                if existing is not None:
                    # Same key twice = one execution — queue nothing new.
                    self._send_json(200, existing)
                    return
            records.append(record)
            _write_tasks(records)
        audit_log("task_queued", {
            "task_id": record["id"], "business": record["business"],
            "type": record["type"],
        }, audit_path=os.path.join(os.path.dirname(TASKS_PATH),
                                   "audit.log"))
        self._send_json(201, record)

    def do_DELETE(self):
        # DELETE /api/tasks/<id> — queued-only cancel.
        if not self.path.startswith("/api/tasks/"):
            self._send_json(404, {"error": f"Unknown path: {self.path}"})
            return
        task_id = self.path[len("/api/tasks/"):].strip("/").split("/")[0]
        if not task_id:
            self._send_json(400, {"error": "Task id is required."})
            return
        with _store_lock:
            records = _read_tasks()
            target = next((r for r in records if r.get("id") == task_id),
                          None)
            if target is None:
                self._send_json(404, {"error": f"No task with id {task_id!r}."})
                return
            if target.get("status") != "queued":
                self._send_json(409, {
                    "error": f"Only queued tasks can be cancelled — "
                             f"task {task_id!r} is {target.get('status')!r}."})
                return
            records = [r for r in records if r.get("id") != task_id]
            _write_tasks(records)
        audit_log("task_cancelled", {
            "task_id": task_id, "title": target.get("title"),
        }, audit_path=os.path.join(os.path.dirname(TASKS_PATH),
                                   "audit.log"))
        self._send_json(200, {"cancelled": target})


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Talvenor Master OS task board server (localhost only).")
    parser.add_argument("--host", default="127.0.0.1",
                        help="bind host (default 127.0.0.1; only "
                             "127.0.0.1/localhost are accepted)")
    parser.add_argument("--port", type=int, default=8766,
                        help="bind port (default 8766)")
    args = parser.parse_args(argv)
    # F10 (H3a) — host guard: localhost only. Refuse any other bind
    # host outright; there is no reason for this server to listen on
    # a network interface.
    if args.host not in ("127.0.0.1", "localhost"):
        print(f"[X] Refusing to bind {args.host!r} — the taskboard "
              "serves localhost only (127.0.0.1).")
        return 2
    # F10 (H3b) — per-run approval token. Generated fresh at every
    # server start, printed to the console ONLY, never written to a
    # file. Boss types it into the Approval Center to Allow/Reject.
    global TASKBOARD_TOKEN
    TASKBOARD_TOKEN = secrets.token_urlsafe(32)
    server = ThreadingHTTPServer((args.host, args.port), TaskboardHandler)
    print(f"taskboard running — http://{args.host}:{args.port}/")
    print("Approval token — type this into the Command Center's "
          "Approval Center (it changes every time the server starts):")
    print(f"  {TASKBOARD_TOKEN}")
    # The token must be visible on the console immediately — flush,
    # so it is not stuck in the stdout buffer when output is redirected.
    sys.stdout.flush()
    print("Stop with Ctrl+C. Queued tasks are picked up by the bridge "
          "cron (every 10 min, max 2/run, drafts/results only).")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\ntaskboard stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
