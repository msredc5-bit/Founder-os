#!/usr/bin/env python3
"""Brain interpretation for the Command Center chat (one-click app).

Tries the LIVE brain FIRST (through the existing brain chain,
BrainFactory.get_brain) to interpret a typed Founder instruction
into a run_office task — business + task_type from the gateway's
KNOWN_TYPES tables ONLY. Anything else -> "unmapped", and the
caller (chat_gateway.py) falls back to the keyword parser. The
brain NEVER sets a gated action or a gate word; those come from
the KNOWN_TYPES table via the gateway's own _build_task.

Modes (config.json "brain"):
  * "mock" (default, this VM) — short-circuits fast with
    {"status": "mock"} WITHOUT constructing any adapter: no
    network, no key lookup, no LLM call.
  * "development" (Boss's PC) — the free-tier chain. On any
    provider failure the adapter falls back LOUDLY to the
    department mock, whose reply is not JSON -> "unmapped".
  * "live" — LOCKED unless production_brain.unlocked is true;
    asking for it raises, and this script reports "error".

Runs as a SUBPROCESS from chat_gateway.py (same pattern as
run_office.py): the gateway stays stdlib-only and no vendored
`src` package ever loads into the taskboard server process.
Stdout is exactly one JSON line:
  {"status": "ok"|"mock"|"unmapped"|"error",
   "business": ..., "task_type": ..., "detail": ...}
Exit 0 always (the status lives in the JSON); usage errors exit 2.

Usage:
  python3 scripts/brain_interpret.py --message "write a caption"
  python3 scripts/brain_interpret.py --message "..." --business agency
  python3 scripts/brain_interpret.py --message "..." --config PATH
  python3 scripts/brain_interpret.py --message "how many leads?" --answer
    --answer: the brain ANSWERS in plain words (simple dashboard chat)
    using only counts from dashboards/status.json — never names,
    emails or phones; drafts are labelled DRAFT; gated actions are
    never executed. Mock mode still short-circuits with
    {"status": "mock"}.
"""
import argparse
import json
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(REPO_ROOT, "00-CEO-Core")
CONFIG_PATH = os.path.join(CEO_CORE_DIR, "config.json")

sys.path.insert(0, os.path.join(REPO_ROOT, "command_center"))
import chat_gateway  # noqa: E402 — stdlib-only, no repo imports

KNOWN_TYPES = chat_gateway.KNOWN_TYPES

# The live-brain path is classification only. The prompt lists the
# exact tables; the reply must be one JSON object from those tables.
# The model is told to decline rather than guess.
_PROMPT_HEAD = (
    "You are the router of a Founder OS. A founder typed one "
    "instruction. Reply with EXACTLY one JSON object and no other "
    "text, in this shape:\n"
    '{"business": "<agency|products|content>", '
    '"task_type": "<one type from the lists below>"}\n'
    "If you cannot map the instruction confidently to one listed "
    "type, reply exactly: {\"status\": \"unmapped\"}\n"
    "Never invent a type, never add fields, never explain.\n"
)


def build_prompt(message, business=None):
    """The classification prompt: the exact KNOWN_TYPES tables +
    the instruction. When the founder already chose a business,
    only that business's types are listed."""
    lines = [_PROMPT_HEAD]
    businesses = [business] if business in KNOWN_TYPES else sorted(
        KNOWN_TYPES)
    for name in businesses:
        types = ", ".join(sorted(KNOWN_TYPES[name]))
        lines.append(f"{name.upper()} types: {types}")
    lines.append("Business hints: 'kit', 'vet', 'clinic' -> products; "
                 "'toolpilot', 'youtube', 'script' -> content; "
                 "otherwise agency.")
    lines.append(f"Instruction: {message!r}")
    return "\n".join(lines)


def interpret_reply(text, business=None):
    """Parse a brain reply into a status dict. Pure — no brain call.

    Returns {"status": "ok", "business", "task_type"} only when the
    reply is a JSON object naming a business + a type from that
    business's KNOWN_TYPES table (and, when `business` is given,
    from that business). Everything else -> {"status": "unmapped"}
    with a detail. Never raises, never invents."""
    if not isinstance(text, str) or not text.strip():
        return {"status": "unmapped", "detail": "empty brain reply"}
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return {"status": "unmapped",
                "detail": "no JSON object in brain reply"}
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return {"status": "unmapped",
                "detail": "brain reply is not valid JSON"}
    if isinstance(data, dict) and data.get("status") == "unmapped":
        return {"status": "unmapped",
                "detail": "brain declined to map the instruction"}
    if not isinstance(data, dict):
        return {"status": "unmapped",
                "detail": "brain reply JSON is not an object"}
    reply_business = data.get("business")
    task_type = data.get("task_type")
    if business is not None and reply_business != business:
        return {"status": "unmapped",
                "detail": f"brain answered {reply_business!r} but the "
                          f"business is fixed to {business!r}"}
    if reply_business not in KNOWN_TYPES:
        return {"status": "unmapped",
                "detail": f"unknown business {reply_business!r}"}
    if task_type not in KNOWN_TYPES[reply_business]:
        return {"status": "unmapped",
                "detail": f"unknown task type {task_type!r} for "
                          f"{reply_business}"}
    return {"status": "ok", "business": reply_business,
            "task_type": task_type}


# ------------------------------------------------------------------
# Answer mode (simple dashboard, 2026-12-02): the brain ANSWERS the
# founder in plain words instead of only classifying. The prompt
# carries ONLY counts from dashboards/status.json — never names,
# emails, phones, or any lead detail — so the brain cannot leak
# private data to a free-tier model and cannot invent a number.
# The brain NEVER sends, publishes, spends, deletes or uploads;
# anything it drafts is labelled DRAFT. Same call path as
# classification (BrainFactory.get_brain, same config); mock mode
# short-circuits fast with {"status": "mock"}.
# ------------------------------------------------------------------
_ANSWER_HEAD = (
    "You are the assistant inside the Talvenor Founder OS dashboard. "
    "A founder asked you a question. Answer in plain, simple English "
    "— short sentences, no jargon.\n"
    "Use ONLY the real numbers below. Never invent a number, a name, "
    "or a result. If you do not know, say so plainly and say what "
    "would tell you.\n"
    "You never send, publish, spend, delete or upload anything. If "
    "the founder asks you to do one of those, say it needs their "
    "approval in the Approval Center.\n"
    "If you draft anything (a caption, an email, a script), start "
    "the draft with \"DRAFT:\".\n"
    "Keep the answer short.\n"
)


def _num(status, *keys):
    """A count from the status dict, or 'unknown' — never a guess."""
    value = status
    for key in keys:
        if not isinstance(value, dict):
            return "unknown"
        value = value.get(key)
    if value is None:
        return "unknown"
    return value


def build_answer_prompt(message, status=None):
    """The answer prompt: the founder's question + the dashboard's
    real numbers (counts only). Pure — no brain call."""
    status = status if isinstance(status, dict) else {}
    lines = [_ANSWER_HEAD]
    lines.append("NUMBERS (from the dashboard — these are the only "
                 "numbers you may use):")
    lines.append(f"- Leads in the list: {_num(status, 'leads_total')}")
    lines.append(f"- First emails sent: {_num(status, 'first_mails')}")
    lines.append(f"- Paying clients: {_num(status, 'paying_clients')}")
    lines.append(f"- Email: {_num(status, 'email')}")
    lines.append(f"- Gate 0 (Vet Kit launch): {_num(status, 'gate0')}")
    lines.append(f"- Vet Kit sales: "
                 f"{_num(status, 'finance', 'gate0', 'kit_sales')}")
    lines.append(f"- Approvals waiting: "
                 f"{_num(status, 'approvals_pending')}")
    lines.append(f"- PA vet clinics listed: {_num(status, 'pa_list')}")
    lines.append(f"Question: {message!r}")
    return "\n".join(lines)


def _read_status(status_path):
    """dashboards/status.json -> dict, or {} when unreadable."""
    try:
        with open(status_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def answer_with_brain(message, config_path=CONFIG_PATH,
                      status_path=None, max_tokens=400):
    """One brain answer in plain words. Mock mode short-circuits
    fast (no adapter, no network). Any failure -> "error"; the
    caller falls back to the keyword clarify reply. Never raises."""
    mode = _brain_mode(config_path)
    if mode == "mock":
        return {"status": "mock",
                "detail": "brain is mock in this config — keyword "
                          "parser decides"}
    if status_path is None:
        status_path = os.path.join(REPO_ROOT, "dashboards", "status.json")
    try:
        if CEO_CORE_DIR not in sys.path:
            sys.path.insert(0, CEO_CORE_DIR)
        from brain import BrainFactory  # noqa: PLC0415
        brain = BrainFactory.get_brain("agency",
                                       config_path=config_path)
        reply = brain.complete(
            build_answer_prompt(message, _read_status(status_path)),
            max_tokens=max_tokens)
    except Exception as exc:  # noqa: BLE001 — reported, never raised
        return {"status": "error",
                "detail": f"{type(exc).__name__}: {exc}"}
    if not isinstance(reply, str) or not reply.strip():
        return {"status": "error", "detail": "empty brain reply"}
    return {"status": "ok", "answer": reply.strip()}


def _brain_mode(config_path=CONFIG_PATH):
    """config.json "brain" — "mock" when missing/unreadable."""
    try:
        with open(config_path, "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return "mock"
    mode = str(cfg.get("brain", "mock")).lower()
    return mode if mode in ("mock", "development", "live") else "mock"


def interpret_with_brain(message, business=None,
                         config_path=CONFIG_PATH, max_tokens=300):
    """One brain classification. Mock mode short-circuits fast
    (no adapter, no network). Any failure -> "error" or "unmapped";
    the caller falls back to the keyword parser. Never raises."""
    mode = _brain_mode(config_path)
    if mode == "mock":
        return {"status": "mock",
                "detail": "brain is mock in this config — keyword "
                          "parser decides"}
    try:
        if CEO_CORE_DIR not in sys.path:
            sys.path.insert(0, CEO_CORE_DIR)
        from brain import BrainFactory  # noqa: PLC0415
        brain = BrainFactory.get_brain("agency",
                                       config_path=config_path)
        reply = brain.complete(build_prompt(message, business),
                               max_tokens=max_tokens)
    except Exception as exc:  # noqa: BLE001 — reported, never raised
        return {"status": "error",
                "detail": f"{type(exc).__name__}: {exc}"}
    return interpret_reply(reply, business=business)


def main(argv=None):
    """CLI: prints exactly one JSON line to stdout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", required=True)
    parser.add_argument("--business", default=None,
                        choices=[None, "agency", "products", "content"])
    parser.add_argument("--config", default=CONFIG_PATH)
    parser.add_argument("--max-tokens", type=int, default=300)
    parser.add_argument("--answer", action="store_true",
                        help="answer mode: reply in plain words "
                             "instead of classifying")
    parser.add_argument("--status", default=None,
                        help="status.json path for answer mode "
                             "(default: dashboards/status.json)")
    args = parser.parse_args(argv)
    if args.answer:
        out = answer_with_brain(
            args.message, config_path=args.config,
            status_path=args.status,
            max_tokens=max(args.max_tokens, 400))
        print(json.dumps(out, ensure_ascii=False))
        return 0
    out = interpret_with_brain(args.message, business=args.business,
                               config_path=args.config,
                               max_tokens=args.max_tokens)
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
