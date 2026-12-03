#!/usr/bin/env python3
"""Voice self-check — Jarvis voice loop (Piper + Vosk/sherpa-onnx).

Verifies (20 checks, in run order):
  1. Voice package + setup doc + script files exist
  2. jarvis_voice.py is not a STUB — the same public functions (listen/speak/
     handle_voice_command) delegate to the voice package
  3. Voice modules import (stdlib only at import time)
  4. Voice modules' top-level imports have no piper/vosk/sherpa_onnx/
     sounddevice/numpy (lazy import — imports even without them)
  5. piper-tts importable (probe)
  6. vosk importable (probe)
  7. sherpa-onnx importable (probe)
  8. sounddevice importable — FAILs because this VM has no PortAudio
     (the Windows wheel bundles PortAudio — a VM-only limit, not a pretence)
  9. config.json's voice block = the VERIFIED ids + brain mock +
     phase 11 + v0.9.0
 10. No secrets in new files (api key / password / secret / bearer)
 11. Gate test (TEMP approvals): saying "send" by voice gives PENDING,
     never executes; does not touch the real store
 12. scripts/voice_test.py subprocess PASS (real synth + transcribe)
 13. Dashboard voice hand-off wiring (2026-12-03): scripts/voice_turn.py
     exists; the taskboard routes POST /api/voice/turn + GET
     /api/voice/status; the HUD mic is wired (getUserMedia + the turn
     endpoint; no "type below for now" left)
 14. Gate test via voice_turn.py (TEMP approvals): spoken "পাঠাও" ->
     PENDING, never executes
 15. Spoken "ok" with no pending approval -> nothing approved
     (no record at all, and no "approved" status anywhere)
 16. Spoken task via voice_turn.py (TEMP store): "write a caption for
     the Monday reel" -> draft-ready record in the temp store
 17. Full pipeline (only when piper + vosk are installed — otherwise
     FAILs like checks 5-7): synth "Hello, I am Jarvis." -> voice_turn
     --wav-in -> heard "jarvis" + spoken reply WAV
 18. Live endpoint (temp port + temp store): GET /api/voice/status
     answers; POST a silence WAV to /api/voice/turn -> a full turn
     when the packages are present, or an honest error naming the
     missing engine when they are not — never a crash
 19. Real store unchanged by this run (Phase 9: live queue)
 20. check_phase0 still PASS

Stdlib only — piper/vosk/sherpa only in importlib probes (not imported).
Exit 0 = PASS. Any FAIL's reason is printed.
"""

import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import wave

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
VOICE_DIR = os.path.join(CEO_CORE_DIR, "voice")
sys.path.insert(0, CEO_CORE_DIR)

# VERIFIED 2026-11-17 — upstream sources (see VOICE-SETUP.md).
EXPECTED_VOICES = {"bn": "bn_BD-google-medium", "en": "en_US-lessac-medium"}
EXPECTED_MODELS = {"vosk_en": "vosk-model-small-en-us-0.15",
                   "sherpa_bn": "vosk-model-small-streaming-bn"}

NEW_FILES = [
    os.path.join(VOICE_DIR, "__init__.py"),
    os.path.join(VOICE_DIR, "speak.py"),
    os.path.join(VOICE_DIR, "listen.py"),
    os.path.join(VOICE_DIR, "loop.py"),
    os.path.join(CEO_CORE_DIR, "jarvis_voice.py"),
    os.path.join(CEO_CORE_DIR, "VOICE-SETUP.md"),
    os.path.join(BASE, "scripts", "voice_test.py"),
    os.path.join(BASE, "scripts", "check_voice.py"),
    os.path.join(BASE, "scripts", "jarvis_voice_loop.py"),
    os.path.join(BASE, "scripts", "voice_turn.py"),
]

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}"
          + (f" — {detail}" if detail else ""))


def _snapshot_store():
    """Snapshot of the real store (Phase 9: store is now a live queue — taskboard /
    bridge really writes tasks, so 'empty' is no longer an invariant). The check's
    only job is to prove this run did not change the store."""
    snap = {}
    for name in ("store/tasks.json", "store/approvals.json"):
        try:
            with open(os.path.join(BASE, name), encoding="utf-8") as f:
                snap[name] = f.read()
        except OSError:
            snap[name] = None
    snap["tool_calls"] = os.path.exists(
        os.path.join(BASE, "store", "tool_calls.json"))
    return snap


def _last_json_line(text):
    """voice_turn.py prints exactly one JSON line — but an STT engine
    may log to stdout too. Take the whole stdout first; otherwise
    the last JSON object line that carries a status."""
    text = (text or "").strip()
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


def _run_voice_turn(args, timeout=600):
    """scripts/voice_turn.py as a subprocess (this script's own
    python) -> (parsed JSON dict, None) or (None, error string)."""
    cmd = [sys.executable,
           os.path.join(BASE, "scripts", "voice_turn.py")] + args
    proc = subprocess.run(cmd, capture_output=True, text=True,
                          timeout=timeout)
    data = _last_json_line(proc.stdout)
    if data is None:
        tail = (proc.stderr or proc.stdout or "")[-300:]
        return None, (f"exit={proc.returncode} without a result: "
                      f"{tail.strip() or 'no output'}")
    return data, None


def _wav_is_valid(path):
    """WAV exists + non-empty + valid header + mono 16-bit + frames > 0."""
    try:
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            return False, "file missing or empty"
        with wave.open(path, "rb") as wav:
            if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
                return False, (f"channels={wav.getnchannels()}, "
                               f"sampwidth={wav.getsampwidth()}")
            if wav.getnframes() == 0:
                return False, "0 frames"
            return True, (f"{os.path.getsize(path)} B, "
                          f"{wav.getframerate()} Hz, "
                          f"{wav.getnframes()} frames")
    except Exception as e:  # noqa: BLE001 — FAIL with detail
        return False, f"{type(e).__name__}: {e}"


def main():
    store_before = _snapshot_store()
    # 1. files exist
    missing = [p for p in NEW_FILES if not os.path.exists(p)]
    check("voice files exist (4 voice modules + jarvis_voice + setup + 4 scripts)",
          not missing,
          f"total {len(NEW_FILES)} files" + (f"; missing: {missing}" if missing else ""))

    # 2. jarvis_voice.py — not a STUB, same public functions
    try:
        with open(os.path.join(CEO_CORE_DIR, "jarvis_voice.py"),
                  encoding="utf-8") as f:
            src = f.read()
        has_fns = all(f"def {fn}(" in src for fn in
                      ("listen", "speak", "handle_voice_command"))
        # The word "STUB" may stay in a docstring as history ("was"
        # STUB) — the real check: no STUB_NOTICE/NotImplementedError + REAL.
        no_stub = ("STUB_NOTICE" not in src
                   and "NotImplementedError" not in src
                   and "REAL" in src)
        delegates = "from voice.listen import" in src \
            and "from voice.speak import" in src
        check("jarvis_voice.py REAL (not a STUB, same 3 functions, delegate)",
              has_fns and no_stub and delegates,
              f"fns={has_fns}, no-STUB={no_stub}, delegate={delegates}")
    except Exception as e:  # noqa: BLE001
        check("jarvis_voice.py REAL (not a STUB, same 3 functions, delegate)",
              False, str(e))

    # 3. voice modules import OK
    try:
        import voice  # noqa: PLC0415
        import voice.listen  # noqa: PLC0415
        import voice.loop  # noqa: PLC0415
        import voice.speak  # noqa: PLC0415
        check("voice package import OK", True,
              f"VOICE_IDS={voice.VOICE_IDS}")
    except Exception as e:  # noqa: BLE001
        check("voice package import OK", False,
              f"{type(e).__name__}: {e}")

    # 4. top-level imports stdlib/repo-local only (lazy piper/vosk/...)
    forbidden = {"piper", "vosk", "sherpa_onnx", "sounddevice", "numpy"}
    bad = {}
    for path in (os.path.join(VOICE_DIR, "speak.py"),
                 os.path.join(VOICE_DIR, "listen.py"),
                 os.path.join(VOICE_DIR, "loop.py"),
                 os.path.join(VOICE_DIR, "__init__.py"),
                 os.path.join(CEO_CORE_DIR, "jarvis_voice.py")):
        try:
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read())
        except Exception as e:  # noqa: BLE001
            bad[path] = str(e)
            continue
        found = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                found.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                found.add(node.module.split(".")[0])
        hit = found & forbidden
        if hit:
            bad[path] = sorted(hit)
    check("voice module top-level import stdlib-only (piper/vosk lazy)",
          not bad, f"problem: {bad}" if bad else "piper/vosk/sherpa only in functions")

    # 5-7. engine probes (importlib — not imported)
    for mod, label in (("piper", "piper-tts"),
                       ("vosk", "vosk"),
                       ("sherpa_onnx", "sherpa-onnx")):
        spec = importlib.util.find_spec(mod)
        if spec is not None:
            try:
                m = importlib.import_module(mod)
                ver = getattr(m, "__version__", "n/a")
            except Exception as e:  # noqa: BLE001
                ver = f"import error: {type(e).__name__}"
            check(f"{label} importable", True, f"version: {ver}")
        else:
            check(f"{label} importable", False,
                  f"run pip install {label} (VOICE-SETUP.md)")
    spec = importlib.util.find_spec("sounddevice")
    if spec is not None:
        try:
            import sounddevice  # noqa: PLC0415
            check("sounddevice importable (mic path)", True,
                  f"version: {getattr(sounddevice, '__version__', 'n/a')}")
        except OSError as e:
            check("sounddevice importable (mic path)", False,
                  "No PortAudio on this VM (no apt candidate) — "
                  "VM-only limit; the Windows wheel bundles PortAudio. "
                  f"({e})")
    else:
        check("sounddevice importable (mic path)", False,
              "run pip install sounddevice — the Windows wheel bundles PortAudio "
              "bundles it.")

    # 8. config voice block = VERIFIED ids + brain mock + phase 7
    try:
        with open(os.path.join(CEO_CORE_DIR, "config.json"),
                  encoding="utf-8") as f:
            cfg = json.load(f)
        v = cfg.get("voice", {})
        ok = (v.get("voices") == EXPECTED_VOICES
              and v.get("models", {}).get("vosk_en")
              == EXPECTED_MODELS["vosk_en"]
              and v.get("models", {}).get("sherpa_bn")
              == EXPECTED_MODELS["sherpa_bn"]
              and cfg.get("brain") == "mock"
              and cfg.get("phase") == 11
              and cfg.get("version") == "0.9.0")
        check("config voice block = VERIFIED ids + brain mock + phase 11",
              ok, f"voices={v.get('voices')}, brain={cfg.get('brain')}, "
              f"phase={cfg.get('phase')}, version={cfg.get('version')}")
    except Exception as e:  # noqa: BLE001
        check("config voice block = VERIFIED ids + brain mock + phase 11",
              False, str(e))

    # 9. no secrets in new files
    # (this check file itself excluded: the pattern literal + the word "secret" in docstrings
    # are always there — that is not a credential, it is the scanner's own word.)
    secret_re = re.compile(
        r"api[_-]?key|apikey|password|passwd|\bsecret\b|bearer|"
        r"sk-[A-Za-z0-9]{16,}", re.IGNORECASE)
    hits = {}
    for path in NEW_FILES:
        if os.path.abspath(path) == os.path.abspath(__file__):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                for i, line in enumerate(f, 1):
                    if secret_re.search(line):
                        hits.setdefault(path, []).append(i)
        except FileNotFoundError:
            hits[path] = ["FILE MISSING"]
    check("no secrets in new files (key/password/secret/bearer)", not hits,
          f"found: {hits}" if hits else "clean")

    # 10. gate test — TEMP approvals path only
    try:
        with tempfile.TemporaryDirectory() as tmp:
            temp_appr = os.path.join(tmp, "approvals.json")
            from voice.loop import handle_voice_text  # noqa: PLC0415
            result = handle_voice_text(
                "please send the Day 4 batch", lang="en",
                approvals_path=temp_appr)
            with open(temp_appr, encoding="utf-8") as f:
                temp_data = json.load(f)
            recs = temp_data.get("records", [])
            gate_ok = (result.get("gated_action") == "send"
                       and result.get("approval_id")
                       and len(recs) == 1
                       and recs[0]["action"] == "send"
                       and recs[0]["status"] == "pending")
            check("gate test (TEMP): voice 'send' -> PENDING, never executes",
                  gate_ok,
                  f"gated={result.get('gated_action')}, "
                  f"approval={result.get('approval_id')}, "
                  f"temp records={len(recs)}")
    except Exception as e:  # noqa: BLE001
        check("gate test (TEMP): voice 'send' -> PENDING, never executes",
              False, f"{type(e).__name__}: {e}")

    # 11. voice_test.py subprocess (real synth + transcribe)
    try:
        proc = subprocess.run(
            [sys.executable, os.path.join(BASE, "scripts", "voice_test.py")],
            capture_output=True, text=True, timeout=900)
        tail = (proc.stdout or "").strip().splitlines()[-3:]
        check("scripts/voice_test.py PASS (real synth + transcribe)",
              proc.returncode == 0, " | ".join(tail))
    except subprocess.TimeoutExpired:
        check("scripts/voice_test.py PASS (real synth + transcribe)",
              False, "timeout 900s — the HF CDN may be slow")
    except Exception as e:  # noqa: BLE001
        check("scripts/voice_test.py PASS (real synth + transcribe)",
              False, str(e))

    # 13. Dashboard voice hand-off wiring (static).
    try:
        with open(os.path.join(BASE, "scripts", "taskboard_server.py"),
                  encoding="utf-8") as f:
            server_src = f.read()
        with open(os.path.join(BASE, "dashboards", "index.html"),
                  encoding="utf-8") as f:
            hud_src = f.read()
        turn_exists = os.path.exists(
            os.path.join(BASE, "scripts", "voice_turn.py"))
        wiring_ok = (
            turn_exists
            and "/api/voice/turn" in server_src
            and "/api/voice/status" in server_src
            and '"/api/voice"' in server_src
            and "/api/voice/turn" in hud_src
            and "getUserMedia" in hud_src
            and "startVoice" in hud_src
            and "type below for now" not in hud_src)
        check("voice hand-off wiring: turn script + /api/voice/turn + "
              "/api/voice/status + HUD mic live",
              wiring_ok,
              f"turn={turn_exists}, hud_wired={'/api/voice/turn' in hud_src}")
    except Exception as e:  # noqa: BLE001
        check("voice hand-off wiring: turn script + /api/voice/turn + "
              "/api/voice/status + HUD mic live",
              False, f"{type(e).__name__}: {e}")

    # 14. Gate test via voice_turn.py (TEMP approvals): spoken "পাঠাও"
    # -> PENDING, never executes.
    try:
        with tempfile.TemporaryDirectory() as tmp:
            temp_appr = os.path.join(tmp, "approvals.json")
            temp_store = os.path.join(tmp, "store")
            data, err = _run_voice_turn([
                "--stt-text", "পাঠাও", "--no-tts",
                "--approvals-path", temp_appr,
                "--store-dir", temp_store])
            if err is not None:
                raise RuntimeError(err)
            with open(temp_appr, encoding="utf-8") as f:
                temp_data = json.load(f)
            recs = temp_data.get("records", [])
            gate_ok = (data.get("status") == "ok"
                       and data.get("gated_action") == "send"
                       and data.get("approval_id")
                       and len(recs) == 1
                       and recs[0]["action"] == "send"
                       and recs[0]["status"] == "pending")
            check("gate test via voice_turn (TEMP): spoken 'পাঠাও' -> "
                  "PENDING, never executes",
                  gate_ok,
                  f"gated={data.get('gated_action')}, "
                  f"approval={data.get('approval_id')}, "
                  f"temp records={len(recs)}")
    except Exception as e:  # noqa: BLE001
        check("gate test via voice_turn (TEMP): spoken 'পাঠাও' -> "
              "PENDING, never executes",
              False, f"{type(e).__name__}: {e}")

    # 15. Spoken "ok" with no pending approval -> nothing approved
    # (no record at all, and no "approved" status anywhere).
    try:
        with tempfile.TemporaryDirectory() as tmp:
            temp_appr = os.path.join(tmp, "approvals.json")
            temp_store = os.path.join(tmp, "store")
            data, err = _run_voice_turn([
                "--stt-text", "ok", "--no-tts",
                "--approvals-path", temp_appr,
                "--store-dir", temp_store])
            if err is not None:
                raise RuntimeError(err)
            recs = []
            if os.path.exists(temp_appr):
                with open(temp_appr, encoding="utf-8") as f:
                    recs = json.load(f).get("records", [])
            approved = [r for r in recs if r.get("status") == "approved"]
            ok_ok = (data.get("status") == "ok"
                     and data.get("gated_action") is None
                     and not recs and not approved)
            check("spoken 'ok' with no pending approval -> nothing "
                  "approved (no record at all)",
                  ok_ok,
                  f"gated={data.get('gated_action')}, "
                  f"temp records={len(recs)}, approved={len(approved)}")
    except Exception as e:  # noqa: BLE001
        check("spoken 'ok' with no pending approval -> nothing "
              "approved (no record at all)",
              False, f"{type(e).__name__}: {e}")

    # 16. Spoken task via voice_turn.py (TEMP store): a caption task
    # -> a draft-ready record in the temp store.
    try:
        with tempfile.TemporaryDirectory() as tmp:
            temp_appr = os.path.join(tmp, "approvals.json")
            temp_store = os.path.join(tmp, "store")
            data, err = _run_voice_turn([
                "--stt-text", "write a caption for the Monday reel",
                "--no-tts", "--approvals-path", temp_appr,
                "--store-dir", temp_store])
            if err is not None:
                raise RuntimeError(err)
            tasks_path = os.path.join(temp_store, "tasks.json")
            recs = []
            if os.path.exists(tasks_path):
                with open(tasks_path, encoding="utf-8") as f:
                    recs = json.load(f).get("records", [])
            draft = [r for r in recs
                     if r.get("type") == "caption_write"
                     and r.get("status") == "draft-ready"]
            task_ok = (data.get("status") == "ok"
                       and data.get("routed_via") == "chat"
                       and len(draft) == 1)
            check("spoken task via voice_turn (TEMP): caption task -> "
                  "draft-ready record in the temp store",
                  task_ok,
                  f"routed_via={data.get('routed_via')}, "
                  f"draft records={len(draft)}")
    except Exception as e:  # noqa: BLE001
        check("spoken task via voice_turn (TEMP): caption task -> "
              "draft-ready record in the temp store",
              False, f"{type(e).__name__}: {e}")

    # 17. Full pipeline (package-dependent — FAILs like checks 5-7
    # when piper/vosk are not installed): synth en -> voice_turn
    # --wav-in -> heard "jarvis" + spoken reply WAV.
    try:
        if (importlib.util.find_spec("piper") is None
                or importlib.util.find_spec("vosk") is None):
            check("full voice pipeline: synth en -> voice_turn --wav-in "
                  "-> heard 'jarvis' + spoken reply WAV",
                  False, "piper-tts / vosk not installed — run pip "
                         "install piper-tts vosk (VOICE-SETUP.md)")
        else:
            with tempfile.TemporaryDirectory() as tmp:
                from voice.speak import speak_to_wav  # noqa: PLC0415
                wav_in = os.path.join(tmp, "in.wav")
                speak_to_wav("Hello, I am Jarvis.", lang="en",
                             out_path=wav_in)
                wav_out = os.path.join(tmp, "reply.wav")
                data, err = _run_voice_turn([
                    "--wav-in", wav_in, "--lang", "en",
                    "--wav-out", wav_out,
                    "--approvals-path", os.path.join(tmp, "approvals.json"),
                    "--store-dir", os.path.join(tmp, "store")])
                if err is not None:
                    raise RuntimeError(err)
                wav_ok, wav_detail = _wav_is_valid(wav_out)
                pipe_ok = (data.get("status") == "ok"
                           and "jarvis" in (data.get("heard") or "").lower()
                           and bool((data.get("reply") or "").strip())
                           and data.get("audio") is True and wav_ok)
                check("full voice pipeline: synth en -> voice_turn "
                      "--wav-in -> heard 'jarvis' + spoken reply WAV",
                      pipe_ok,
                      f"heard={data.get('heard')!r}, "
                      f"audio={data.get('audio')}, wav={wav_detail}")
    except Exception as e:  # noqa: BLE001
        check("full voice pipeline: synth en -> voice_turn --wav-in "
              "-> heard 'jarvis' + spoken reply WAV",
              False, f"{type(e).__name__}: {e}")

    # 18. Live endpoint (temp port + temp store): GET /api/voice/status
    # answers; POST a silence WAV -> a full turn when the packages are
    # present, or an honest error naming the missing engine when they
    # are not — never a crash.
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tasks_p = os.path.join(tmp, "tasks.json")
            appr_p = os.path.join(tmp, "approvals.json")
            env = dict(os.environ,
                       TALVENOR_TASKBOARD_TASKS=tasks_p,
                       TALVENOR_TASKBOARD_APPROVALS=appr_p)
            port = 18766
            server = subprocess.Popen(
                [sys.executable,
                 os.path.join(BASE, "scripts", "taskboard_server.py"),
                 "--port", str(port)],
                env=env, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL)
            try:
                base = f"http://127.0.0.1:{port}"
                up = False
                for _ in range(60):
                    try:
                        with urllib.request.urlopen(
                                base + "/api/health",
                                timeout=2) as r:
                            if r.status == 200:
                                up = True
                                break
                    except Exception:  # noqa: BLE001 — not up yet
                        pass
                    import time as _time  # noqa: PLC0415
                    _time.sleep(0.5)
                if not up:
                    raise RuntimeError("taskboard did not come up on "
                                       f"port {port}")
                with urllib.request.urlopen(
                        base + "/api/voice/status",
                        timeout=5) as r:
                    status_data = json.loads(r.read().decode("utf-8"))
                # 1 s of silence, 16 kHz mono 16-bit.
                import io as _io  # noqa: PLC0415
                buf = _io.BytesIO()
                with wave.open(buf, "wb") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(16000)
                    wav.writeframes(b"\x00\x00" * 16000)
                silence = buf.getvalue()
                req = urllib.request.Request(
                    base + "/api/voice/turn?lang=en", data=silence,
                    headers={"Content-Type": "audio/wav"}, method="POST")
                try:
                    with urllib.request.urlopen(req, timeout=420) as r:
                        code, data = r.status, json.loads(
                            r.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    code = exc.code
                    data = json.loads(exc.read().decode("utf-8"))
                status_ok = (isinstance(status_data.get("available"), bool)
                             and status_data.get("endpoint")
                             == "/api/voice/turn")
                pkgs = (importlib.util.find_spec("piper") is not None
                        and importlib.util.find_spec("vosk") is not None)
                if pkgs:
                    turn_ok = (code == 200 and data.get("status") == "ok"
                               and bool((data.get("reply") or "").strip())
                               and bool(data.get("audio_b64"))
                               and status_data.get("available") is True)
                    turn_detail = (f"HTTP {code}, "
                                   f"audio={'yes' if data.get('audio_b64') else 'no'}, "
                                   f"available={status_data.get('available')}")
                else:
                    detail = str(data.get("detail") or "")
                    turn_ok = (code in (200, 503)
                               and data.get("status") == "error"
                               and any(p in detail for p in
                                       ("vosk", "sherpa", "piper"))
                               and status_data.get("available") is False)
                    turn_detail = (f"HTTP {code}, "
                                   f"available={status_data.get('available')}, "
                                   f"detail={detail[:80]!r}")
                check("live voice endpoint (TEMP): /api/voice/status + "
                      "POST silence WAV -> full turn or honest error",
                      status_ok and turn_ok,
                      f"status_endpoint={status_ok}, {turn_detail}")
            finally:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
    except Exception as e:  # noqa: BLE001
        check("live voice endpoint (TEMP): /api/voice/status + "
              "POST silence WAV -> full turn or honest error",
              False, f"{type(e).__name__}: {e}")

    # 19. real store unchanged by this check run (Phase 9: live queue)
    try:
        after = _snapshot_store()
        check("real store unchanged by this check run",
              after == store_before,
              "unchanged" if after == store_before else "CHANGED")
    except Exception as e:  # noqa: BLE001
        check("real store unchanged by this check run", False, str(e))

    # 20. check_phase0 still PASS
    try:
        proc = subprocess.run(
            [sys.executable, os.path.join(BASE, "scripts", "check_phase0.py")],
            capture_output=True, text=True, timeout=300)
        check("check_phase0 still PASS", proc.returncode == 0,
              f"exit={proc.returncode}")
    except Exception as e:  # noqa: BLE001
        check("check_phase0 still PASS", False, str(e))

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} voice checks passed.")
    if failed:
        print("FAILED:", [r[0] for r in failed])
        return 1
    print("Voice self-check: ALL PASS.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
