#!/usr/bin/env python3
"""One dashboard voice turn — HUD mic -> STT -> chat gateway/brain -> Piper TTS.

Run as a SUBPROCESS by the taskboard server (scripts/taskboard_server.py,
POST /api/voice/turn), the same pattern as brain_interpret.py: the server
stays stdlib-only and the voice packages (vosk / sherpa-onnx / piper-tts)
never load into the server process.

One turn:
  1. STT — WAV file -> text (Vosk en / sherpa-onnx bn, offline, $0).
     --stt-text bypasses STT with given text (a test hook for the
     hand-off checks; the dashboard never sends it).
  2. Heard text -> the EXISTING chat gateway (command_center/
     chat_gateway.run_chat): live brain FIRST (Ollama free model,
     qwen2.5-coder:1.5b — first in the dev chain; Gemini only as
     backup), keyword parser fallback, run_office.py task run.
     The brain NEVER sets a gated action or a gate word.
  3. Gate first — before the gateway: a spoken gate phrase
     ("send" / "post it" / "post all" / Bengali "পাঠাও", the exact
     GATE_PHRASES from voice/loop.py) only writes a PENDING record
     via the ApprovalGateway, never executes. "ok" is deliberately
     NOT a voice gate (too common in speech) — a spoken "ok" with
     no pending approval approves nothing.
  4. TTS — the reply -> Piper WAV (bn_BD-google-medium /
     en_US-lessac-medium, offline, $0) for browser playback.

Turn-based: one mic turn = one answer. Talking over the reply is
NOT supported in this stack (the browser stops the reply and starts
a new turn instead) — the HUD says so honestly.

Stdout is exactly one JSON line:
  {"status": "ok"|"error", "heard": ..., "reply": ...,
   "gated_action": null|"send"|"publish", "approval_id": ...,
   "routed_via": "gateway"|"chat"|null, "brain_status": ...,
   "audio": true|false, "wav_out": path|null, "detail": ...}
Exit 0 always (the status lives in the JSON); usage errors exit 2.
On "error" the heard/reply fields are still filled when known, so
the caller can show the text even when the audio could not be made.

Usage:
  python3 scripts/voice_turn.py --wav-in in.wav --lang bn --wav-out out.wav
  python3 scripts/voice_turn.py --wav-in in.wav --lang en --wav-out out.wav
    --approvals-path /tmp/approvals.json --store-dir /tmp/store
  # test hooks (checks only — the dashboard never sends these):
  python3 scripts/voice_turn.py --stt-text "write a caption" --no-tts
    --approvals-path /tmp/approvals.json --store-dir /tmp/store
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(ROOT, "00-CEO-Core")
COMMAND_CENTER_DIR = os.path.join(ROOT, "command_center")

sys.path.insert(0, CEO_CORE_DIR)
sys.path.insert(0, COMMAND_CENTER_DIR)

from voice.listen import transcribe_file  # noqa: E402
from voice.loop import (GATED_BN, GATED_EN, NOT_HEARD_BN,  # noqa: E402
                        NOT_HEARD_EN, detect_gated_action)
from voice.speak import speak_to_wav  # noqa: E402


def _gateway_request(action, heard, approvals_path):
    """A spoken gate phrase -> PENDING via the REAL gateway. Never executes."""
    from human_approval_gateway import ApprovalGateway  # noqa: PLC0415
    gateway = ApprovalGateway(approvals_path=approvals_path)
    return gateway.request(
        action,
        f"Voice command (dashboard): {heard}",
        "Dashboard voice turn",
    )


def _chat_reply(heard, store_dir):
    """Heard text -> the dashboard's own chat path (brain first,
    keyword fallback, run_office task run). Never raises."""
    import chat_gateway  # noqa: PLC0415 — stdlib-only, no repo imports
    result = chat_gateway.run_chat(heard, store_dir=store_dir)
    reply = result.get("reply") or ""
    return {
        "reply": reply,
        "brain_status": result.get("brain_status"),
        "chat_status": result.get("status"),
        "task_type": result.get("task_type"),
        "gated_action": result.get("gated_action"),
    }


def run_turn(wav_path=None, lang="bn", stt_text=None, approvals_path=None,
             store_dir=None, wav_out=None, voice_dir=None, model_dir=None,
             no_tts=False):
    """One voice turn -> result dict (see the module docstring).
    Never raises — every failure is a status "error" with a detail."""
    lang = (lang or "bn").lower()
    if lang not in ("bn", "en"):
        return {"status": "error", "heard": "", "reply": "",
                "gated_action": None, "approval_id": None,
                "routed_via": None, "brain_status": None,
                "audio": False, "wav_out": None,
                "detail": f"Unknown language {lang!r} — use bn or en."}

    # 1. STT (or the test hook).
    if stt_text is not None:
        heard = str(stt_text).strip()
    else:
        if not wav_path or not os.path.exists(wav_path):
            return {"status": "error", "heard": "", "reply": "",
                    "gated_action": None, "approval_id": None,
                    "routed_via": None, "brain_status": None,
                    "audio": False, "wav_out": None,
                    "detail": f"WAV file missing: {wav_path}"}
        try:
            heard = transcribe_file(wav_path, lang=lang,
                                    model_dir=model_dir) or ""
        except Exception as exc:  # noqa: BLE001 — honest error, never a crash
            return {"status": "error", "heard": "", "reply": "",
                    "gated_action": None, "approval_id": None,
                    "routed_via": None, "brain_status": None,
                    "audio": False, "wav_out": None,
                    "detail": f"Could not transcribe ({type(exc).__name__}): "
                              f"{exc}"}
        heard = heard.strip()

    # 2. Heard text -> reply.
    gated_action = None
    approval_id = None
    routed_via = None
    brain_status = None
    if not heard:
        reply = NOT_HEARD_BN if lang == "bn" else NOT_HEARD_EN
    else:
        action = detect_gated_action(heard)
        if action is not None:
            # Gate first: PENDING only, never execute.
            try:
                req = _gateway_request(action, heard, approvals_path)
                approval_id = req.get("id")
            except Exception as exc:  # noqa: BLE001 — gate write failed
                return {"status": "error", "heard": heard, "reply": "",
                        "gated_action": action, "approval_id": None,
                        "routed_via": "gateway", "brain_status": None,
                        "audio": False, "wav_out": None,
                        "detail": f"Could not record the approval "
                                  f"({type(exc).__name__}): {exc}"}
            reply = GATED_BN if lang == "bn" else GATED_EN
            gated_action = action
            routed_via = "gateway"
        else:
            try:
                chat = _chat_reply(heard, store_dir)
            except Exception as exc:  # noqa: BLE001 — chat path failed
                return {"status": "error", "heard": heard, "reply": "",
                        "gated_action": None, "approval_id": None,
                        "routed_via": "chat", "brain_status": None,
                        "audio": False, "wav_out": None,
                        "detail": f"Chat path failed "
                                  f"({type(exc).__name__}): {exc}"}
            reply = chat["reply"]
            brain_status = chat["brain_status"]
            routed_via = "chat"
    if not reply or not str(reply).strip():
        reply = NOT_HEARD_BN if lang == "bn" else NOT_HEARD_EN
    reply = str(reply)

    # 3. TTS (unless the test hook skips it).
    if no_tts:
        return {"status": "ok", "heard": heard, "reply": reply,
                "gated_action": gated_action, "approval_id": approval_id,
                "routed_via": routed_via, "brain_status": brain_status,
                "audio": False, "wav_out": None, "detail": ""}
    if not wav_out:
        return {"status": "error", "heard": heard, "reply": reply,
                "gated_action": gated_action, "approval_id": approval_id,
                "routed_via": routed_via, "brain_status": brain_status,
                "audio": False, "wav_out": None,
                "detail": "No --wav-out path given for the reply audio."}
    try:
        out_path = speak_to_wav(reply, lang=lang, out_path=wav_out,
                                voice_dir=voice_dir)
    except Exception as exc:  # noqa: BLE001 — honest error, text reply kept
        return {"status": "error", "heard": heard, "reply": reply,
                "gated_action": gated_action, "approval_id": approval_id,
                "routed_via": routed_via, "brain_status": brain_status,
                "audio": False, "wav_out": None,
                "detail": f"Could not speak the reply "
                          f"({type(exc).__name__}): {exc}"}
    return {"status": "ok", "heard": heard, "reply": reply,
            "gated_action": gated_action, "approval_id": approval_id,
            "routed_via": routed_via, "brain_status": brain_status,
            "audio": True, "wav_out": out_path, "detail": ""}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wav-in", default=None,
                        help="input WAV (16 kHz mono) to transcribe")
    parser.add_argument("--lang", default="bn", choices=["bn", "en"],
                        help="the language Boss speaks (default: bn)")
    parser.add_argument("--wav-out", default=None,
                        help="output WAV for the spoken reply")
    parser.add_argument("--stt-text", default=None,
                        help="TEST HOOK (checks only): use this text "
                             "instead of transcribing --wav-in")
    parser.add_argument("--approvals-path", default=None,
                        help="approvals JSON path (default: the real store)")
    parser.add_argument("--store-dir", default=None,
                        help="store dir for the chat path (default: real "
                             "store; tests pass a temp dir)")
    parser.add_argument("--voice-dir", default=None,
                        help="Piper voice dir (default: the repo models)")
    parser.add_argument("--model-dir", default=None,
                        help="STT model dir (default: the repo models)")
    parser.add_argument("--no-tts", action="store_true",
                        help="TEST HOOK (checks only): skip the Piper step")
    args = parser.parse_args(argv)
    if args.stt_text is None and not args.wav_in:
        parser.error("--wav-in is required unless --stt-text is given")
    if not args.no_tts and not args.wav_out:
        parser.error("--wav-out is required unless --no-tts is given")
    out = run_turn(
        wav_path=args.wav_in, lang=args.lang, stt_text=args.stt_text,
        approvals_path=args.approvals_path, store_dir=args.store_dir,
        wav_out=args.wav_out, voice_dir=args.voice_dir,
        model_dir=args.model_dir, no_tts=args.no_tts)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
