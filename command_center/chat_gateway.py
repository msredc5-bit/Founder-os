#!/usr/bin/env python3
"""Chat gateway — Command Center live wiring (Phase 6, item 3).

Takes a typed Founder instruction from the Command Center chat
(module 2), parses it into a REAL run_office task, runs it through
scripts/run_office.py (the existing CLI routing — Main CEO ->
Chief -> worker), and returns a short reply for the chat
transcript.

What this module does NOT do:
  * It never executes a gated action itself. A gated task comes
    back PENDING from the Chief; the approval lives in
    store/approvals.json and is decided ONLY through
    ApprovalCentre.decide with the exact gate word (module 11).
    Even an approved gated action is never executed by a Chief —
    Boss executes it himself.
  * It never invents a task type. Input it cannot map returns
    status "clarify" with the command list — no guessing.
  * It tries the live brain FIRST (one-click app, 2026-11-29):
    chat_gateway asks scripts/brain_interpret.py (a SUBPROCESS,
    same pattern as run_office.py) to interpret the message into
    a run_office task. When the brain is mock or unavailable the
    keyword parser below decides instead — the chat works either
    way. The brain NEVER sets a gated action or a gate word; those
    come from the KNOWN_TYPES table only. It never calls a send,
    publish, spend or delete path.
  * Simple dashboard (2026-12-02): when the brain is live but the
    message is not a task (it declined to classify — "unmapped"),
    the gateway asks the SAME brain_interpret.py script in answer
    mode for a plain-words reply, using only counts from
    dashboards/status.json. The answer is conversation only — it
    never executes anything and never attaches a gate word.
  * It never executes a gated action itself. A gated task comes
  * It never attaches the gate word "ok" from chat text — "ok" is
    too common a casual word. Ok-gated drafts are approved in the
    Approval Center (module 11).

Stdlib only. No imports from the repo (the gateway must stay
importable by the taskboard server without pulling a Chief in).
"""

import json
import os
import re
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN_OFFICE = os.path.join(REPO_ROOT, "scripts", "run_office.py")
# Live-brain interpretation runs as a SUBPROCESS (same pattern as
# run_office.py — the gateway stays stdlib-only and no vendored
# `src` package ever loads into the taskboard server process).
BRAIN_INTERPRET = os.path.join(REPO_ROOT, "scripts", "brain_interpret.py")
BRAIN_TIMEOUT_S = 60
# Simple dashboard (2026-12-02): the brain also ANSWERS plain
# questions. A cold local model can take a while to load, so the
# answer call gets a longer timeout than classification.
BRAIN_ANSWER_TIMEOUT_S = 120
STATUS_PATH = os.path.join(REPO_ROOT, "dashboards", "status.json")
DEFAULT_STORE_DIR = os.path.join(REPO_ROOT, "store")
RUN_TIMEOUT_S = 300
MAX_MESSAGE_LEN = 2000

# ------------------------------------------------------------------
# Routing table (verified against the real Chief routing tables —
# the check script + tests re-derive them from the chief files by
# AST and assert every mapping here exists with the same gate word):
#   agency:   01-Agency-Department/chief_of_staff_agency.py
#             ROUTING (15) / SECTION_ROUTING (6) /
#             DEPARTMENT_ROUTING (8)
#   products: 02-Digital-Product-Department/chief_of_staff_products.py
#             ROUTING (4) / SECTION_ROUTING (3) / digital_state branch
#   content:  03-Content-Creation-Department/chief_of_staff_content.py
#             ROUTING (6) / SECTION_ROUTING (4) / content_state branch
# Gate word None = the type has no gate (draft has no gate).
# ------------------------------------------------------------------
KNOWN_TYPES = {
    "agency": {
        "prospect_research": None,
        "outreach_draft": "send",
        "reply_triage": "send",
        "negotiation_prep": "ok",
        "receptionist_build": "ok",
        "receptionist_qa": None,
        "onboarding_draft": "ok",
        "content_plan": "ok",
        "video_produce": "ok",
        "caption_write": None,
        "publish_prep": "post it",
        "objection_sim": "ok",
        "inbox_triage": None,
        "report_compile": None,
        "schedule_help": None,
        "find_skill": None,
        "client_intake": "send",
        "sales_close": "ok",
        "followup_draft": "send",
        "delivery_manage": "ok",
        "client_success": "send",
        "billing_invoice": "ok",
        "dept_sales": "ok",
        "dept_marketing": "ok",
        "dept_engineering": "ok",
        "dept_operations": "ok",
        "dept_strategy": "ok",
        "dept_finance": "ok",
        "dept_quality": "ok",
        "dept_innovation": "ok",
    },
    "products": {
        "kit_build": "ok",
        "clinic_research": None,
        "gate0_check": None,
        "launch_prep": "go",
        "kit_sales": "send",
        "kit_qa": "ok",
        "support_draft": "send",
        "digital_state": None,
    },
    "content": {
        "content_plan": "ok",
        "script_write": "ok",
        "video_produce": "ok",
        "caption_write": "ok",
        "publish_prep": "post it",
        "performance_track": "ok",
        "plan_weekly": "ok",
        "performance_analyze": "ok",
        "growth_research": "send",
        "repurpose_plan": "ok",
        "content_state": None,
    },
}

# Business inference keywords (first match wins; default agency —
# the agency is the MAIN division, so an unmarked message goes there).
BUSINESS_KEYWORDS = {
    "products": ("kit", "vet", "clinic", "gate 0", "gate0",
                 "digital product", "polar", "lemon squeezy"),
    "content": ("creator", "toolpilot", "youtube", "script",
                "repurpose", "growth research", "performance"),
}

# Task keyword rules per business: ordered (patterns, type).
# First match wins. Patterns are lowercase substrings.
TASK_RULES = {
    "agency": [
        (("outreach", "cold email", "day 4", "day 5"), "outreach_draft"),
        (("reply triage", "triage the repl", "triage repl"), "reply_triage"),
        (("research", "prospect"), "prospect_research"),
        (("content plan",), "content_plan"),
        (("caption",), "caption_write"),
        (("publish prep", "prepare to publish", "ready to publish",
          "prep the post", "publish"), "publish_prep"),
        (("reel", "video"), "video_produce"),
        (("report",), "report_compile"),
        (("inbox",), "inbox_triage"),
        (("schedule",), "schedule_help"),
        (("receptionist build", "build the receptionist",
          "build a receptionist"), "receptionist_build"),
        (("receptionist qa", "qa the receptionist"), "receptionist_qa"),
        (("onboarding",), "onboarding_draft"),
        (("negotiat",), "negotiation_prep"),
        (("objection",), "objection_sim"),
        (("find skill", "skill for", "find a skill"), "find_skill"),
        (("follow up", "followup", "follow-up"), "followup_draft"),
        (("sales close", "close the sale", "close a client"), "sales_close"),
        (("client intake", "intake a client"), "client_intake"),
        (("delivery",), "delivery_manage"),
        (("invoice", "billing"), "billing_invoice"),
    ],
    "products": [
        (("gate 0", "gate0"), "gate0_check"),
        (("kit sales", "sell the kit", "sell kit"), "kit_sales"),
        (("kit qa", "qa the kit"), "kit_qa"),
        (("support draft", "support reply", "draft a support"),
         "support_draft"),
        (("clinic",), "clinic_research"),
        (("launch",), "launch_prep"),
        (("digital state", "digital status"), "digital_state"),
        (("kit",), "kit_build"),
    ],
    "content": [
        (("content plan",), "content_plan"),
        (("script",), "script_write"),
        (("publish prep", "prepare to publish", "ready to publish",
          "publish"), "publish_prep"),
        (("caption",), "caption_write"),
        (("performance analyze", "analyse performance",
          "analyze performance"), "performance_analyze"),
        (("performance",), "performance_track"),
        (("weekly plan", "plan weekly", "week plan"), "plan_weekly"),
        (("growth research",), "growth_research"),
        (("repurpose",), "repurpose_plan"),
        (("video", "reel"), "video_produce"),
        (("content state", "content status"), "content_state"),
    ],
}

# Explicit execution verbs that attach a gated_action — ONLY when
# the mapped type's gate word matches the verb. "ok" is deliberately
# absent (see the module docstring).
GATE_VERBS = {
    "send": "send",
    "post it": "post it",
    "publish": "post it",
    "go": "go",
}

COMMAND_EXAMPLES = (
    "write a caption for the Monday reel",
    "send the day 4 outreach email",
    "make a content plan for next week",
    "build the vet no-show kit",
    "gate 0 check for the kit",
    "write a script for the ToolPilot video",
)


def infer_business(text):
    """Agency by default; products/content only on a keyword hit."""
    text = (text or "").lower()
    for business, keywords in BUSINESS_KEYWORDS.items():
        if any(k in text for k in keywords):
            return business
    return "agency"


def _word_present(word, text):
    return re.search(r"\b" + re.escape(word) + r"\b", text) is not None


def _run_brain_interpret(message, business=None,
                         timeout=BRAIN_TIMEOUT_S, mode="classify"):
    """Subprocess call to scripts/brain_interpret.py. Returns the
    parsed JSON dict, or None on any failure (script missing,
    timeout, bad JSON, non-zero exit). Never raises — the caller
    falls back to the keyword parser.
    mode="classify" (default): business + task_type.
    mode="answer": the brain answers in plain words, using only
    counts from dashboards/status.json. Same call site — the
    wiring check allows exactly two subprocess call sites in
    this file, and this helper is one of them."""
    cmd = [sys.executable, BRAIN_INTERPRET, "--message", message]
    if business:
        cmd += ["--business", business]
    if mode == "answer":
        cmd += ["--answer", "--status", STATUS_PATH]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if proc.returncode != 0:
        return None
    try:
        data = json.loads((proc.stdout or "").strip())
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def answer_with_brain(message, business=None):
    """Ask the live brain for a plain-words answer. Only called
    when the brain already proved itself live by declining to
    classify ("unmapped"); on "mock"/"error" the caller never
    calls this. Returns the brain_interpret.py answer dict.
    Never raises."""
    result = _run_brain_interpret(
        message, business=business,
        timeout=BRAIN_ANSWER_TIMEOUT_S, mode="answer")
    if result is None:
        return {"status": "error",
                "detail": "brain_interpret.py did not answer"}
    return result


def interpret_with_brain(message, business=None):
    """Try the live brain FIRST. Returns the brain_interpret.py
    status dict ({"status": "ok"|"mock"|"unmapped"|"error", ...}).
    On "mock" (this VM) or any failure the caller falls back to
    the keyword parser. Never raises."""
    result = _run_brain_interpret(message, business=business)
    if result is None:
        return {"status": "error",
                "detail": "brain_interpret.py did not answer"}
    return result


def parse_message(message, business=None):
    """Parse typed input into a run_office task (or a clarify reply).

    Returns a dict with at least "status":
      * {"status": "task", "business", "task_type", "gated_action",
         "task", "reply"} — ready for run_chat().
      * {"status": "clarify", "reply"} — could not be mapped; the
        reply lists example commands. Never invents a type.
    """
    raw = message if isinstance(message, str) else ""
    text = raw.strip().lower()
    if not text:
        return {"status": "clarify",
                "reply": "Type an instruction first — for example: "
                         f"'{COMMAND_EXAMPLES[0]}'."}
    if len(raw) > MAX_MESSAGE_LEN:
        return {"status": "clarify",
                "reply": "That message is too long — keep it under "
                         f"{MAX_MESSAGE_LEN} characters."}

    business = business or infer_business(text)
    if business not in KNOWN_TYPES:
        return {"status": "clarify",
                "reply": f"Unknown business {business!r} — use agency, "
                         "products or content."}

    # 1. An explicit task-type name in the message wins. A type that
    #    exists in several businesses (caption_write) uses the
    #    inferred business.
    named = [t for t in KNOWN_TYPES[business] if t in text]
    if not named:
        for other in KNOWN_TYPES:
            if other == business:
                continue
            named = [t for t in KNOWN_TYPES[other] if t in text]
            if named:
                business = other
                break
    task_type = named[0] if named else None

    # 2. Keyword rules for the business, in order.
    if task_type is None:
        for patterns, candidate in TASK_RULES[business]:
            if any(p in text for p in patterns):
                task_type = candidate
                break

    if task_type is None:
        return {"status": "clarify",
                "reply": "I couldn't map that to a task. Try one of: "
                         + "; ".join(f"'{e}'" for e in COMMAND_EXAMPLES)
                         + "."}

    return _build_task(business, task_type, raw)


def _build_task(business, task_type, raw):
    """Task dict + gated action + reply for a mapped (business, type).

    The gate word comes from KNOWN_TYPES only. A gated_action is
    attached ONLY on an explicit execution verb in the message that
    matches the mapped type's gate word — "ok" is never attached
    (see the module docstring). Used by both the keyword parser
    and the live-brain path, so the two paths can never disagree
    about gates.
    """
    text = raw.strip().lower()
    gate_word = KNOWN_TYPES[business][task_type]
    gated_action = None
    if gate_word in ("send", "post it", "go"):
        for verb, action in GATE_VERBS.items():
            if action == gate_word and _word_present(verb, text):
                gated_action = action
                break
    task = {
        "type": task_type,
        "title": raw.strip()[:120],
        "payload": {"message": raw.strip(),
                    "source": "command-center-chat"},
        "requested_by": "Command Center chat",
    }
    if task_type == "find_skill":
        # The CEO route reads a TOP-LEVEL "query" (main_ceo_bot.py
        # route_task) — the payload alone is not enough.
        task["query"] = raw.strip()
    if gated_action:
        task["gated_action"] = gated_action
    reply = (f"Routed to {business} / {task_type}"
             + (f" — gated action '{gated_action}' will be held for "
                "your approval." if gated_action else
                " — drafting (draft-only, nothing sent)."))
    return {"status": "task", "business": business,
            "task_type": task_type, "gated_action": gated_action,
            "task": task, "reply": reply}


def _excerpt(value, limit=280):
    if value is None:
        return ""
    if isinstance(value, str):
        text = value
    else:
        try:
            text = json.dumps(value, ensure_ascii=False)
        except (TypeError, ValueError):
            text = str(value)
    text = " ".join(text.split())
    return text[:limit] + ("…" if len(text) > limit else "")


def summarize_result(result):
    """One short chat reply from a Chief result dict. Never invents
    content — it quotes the result's own note/output, or says the
    status plainly."""
    status = result.get("status") if isinstance(result, dict) else None
    if not isinstance(result, dict):
        return "The task returned an unexpected result — see the task log."
    note = result.get("note") or ""
    if status == "draft-ready":
        out = _excerpt(result.get("output"))
        gate = result.get("gate")
        reply = note or "Draft ready."
        if out:
            reply += f" Draft: {out}"
        if gate:
            reply += (f" Gate word to use it: '{gate}' — approve in "
                      "module 11 (Approval Center).")
        return reply
    if status == "pending-approval":
        approval = result.get("approval") or {}
        reply = note or "Held for approval — nothing was sent."
        if approval.get("id"):
            reply += f" Approval {approval['id']}."
        if result.get("gated_action"):
            reply += (f" Gate word: '{result['gated_action']}' — decide "
                      "in module 11 (Approval Center).")
        return reply
    if status == "approved-not-executed":
        return (note or "Approved, but the Chief never executes — "
                       "Boss executes it himself.")
    if status == "route-only":
        return note or "Routed — no worker output for this task."
    if status == "unknown-task":
        return note or "Unknown task kind — no output was made."
    if status == "error":
        err = (result.get("error") or result.get("message") or note
               or "unknown error")
        return f"Error: {_excerpt(err, 200)}"
    return note or f"Task finished with status '{status}'."


def _parse_result_stdout(stdout):
    """run_office prints the result as JSON. Take the whole stdout
    first; if other lines crept in, take the last JSON object line
    that carries a status."""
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


def run_chat(message, business=None, store_dir=None,
             timeout=RUN_TIMEOUT_S):
    """Parse + run one chat message. Returns a dict with "status"
    ("draft-ready" / "pending-approval" / "clarify" / "error" / …),
    "reply" (the chat text), and "result" (the raw Chief result
    when a task ran). The store defaults to the real store; pass a
    temp store_dir for tests / sandbox runs. run_office.py points
    its event log at the temp store when --store-dir is given.

    Interpretation order (one-click app): the live brain FIRST
    (brain_interpret.py subprocess), the keyword parser when the
    brain is mock / unmapped / unavailable. "interpretation" says
    which path decided ("brain" | "keyword" | "none"); "brain_status"
    is the brain's own status ("ok" | "mock" | "unmapped" | "error"
    | "skipped"). Both paths build the task through _build_task,
    so gates can never disagree."""
    raw = message if isinstance(message, str) else ""
    # Cheap guards first — no brain call for empty / over-long input.
    if not raw.strip() or len(raw) > MAX_MESSAGE_LEN:
        parsed = parse_message(message, business=business)
        return {"status": "clarify", "reply": parsed["reply"],
                "business": business, "task_type": None,
                "gated_action": None, "result": None,
                "interpretation": "none", "brain_status": "skipped"}

    brain = interpret_with_brain(raw, business=business)
    if brain.get("status") == "ok":
        parsed = _build_task(brain["business"], brain["task_type"], raw)
        interpretation = "brain"
    else:
        parsed = parse_message(message, business=business)
        interpretation = "keyword"
    if parsed["status"] != "task":
        # Simple dashboard (2026-12-02): the brain ANSWERS when it
        # is live. Classification said "unmapped" — the brain is up
        # but the message is not a task (a question, a status
        # check). Ask it in plain words; on any failure keep the
        # keyword clarify reply. "mock"/"error" mean the brain is
        # not there — no answer call is made.
        if brain.get("status") == "unmapped":
            ans = answer_with_brain(raw, business=business)
            if ans.get("status") == "ok" and ans.get("answer"):
                return {"status": "clarify",
                        "reply": ans["answer"],
                        "business": business, "task_type": None,
                        "gated_action": None, "result": None,
                        "interpretation": "brain",
                        "brain_status": "ok", "brain_answer": True}
        return {"status": "clarify", "reply": parsed["reply"],
                "business": business, "task_type": None,
                "gated_action": None, "result": None,
                "interpretation": interpretation,
                "brain_status": brain.get("status")}

    cmd = [sys.executable, RUN_OFFICE,
           "--business", parsed["business"],
           "--task", parsed["task_type"],
           "--input", json.dumps(parsed["task"], ensure_ascii=False)]
    if store_dir:
        cmd += ["--store-dir", store_dir]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"status": "error",
                "reply": (f"run_office timed out after {timeout}s — "
                          "the mock brain should be fast; check the "
                          "store path and try again."),
                "business": parsed["business"],
                "task_type": parsed["task_type"],
                "gated_action": parsed["gated_action"], "result": None,
                "interpretation": interpretation,
                "brain_status": brain.get("status")}
    except OSError as exc:
        return {"status": "error",
                "reply": f"Could not start run_office.py: {exc}",
                "business": parsed["business"],
                "task_type": parsed["task_type"],
                "gated_action": parsed["gated_action"], "result": None,
                "interpretation": interpretation,
                "brain_status": brain.get("status")}

    result = _parse_result_stdout(proc.stdout)
    if result is None:
        tail = (proc.stderr or proc.stdout or "")[-500:]
        return {"status": "error",
                "reply": (f"run_office exited {proc.returncode} without "
                          f"a result: {tail.strip() or 'no output'}"),
                "business": parsed["business"],
                "task_type": parsed["task_type"],
                "gated_action": parsed["gated_action"], "result": None,
                "interpretation": interpretation,
                "brain_status": brain.get("status")}

    # run_office wraps the Chief result: {"routed_to", "status",
    # "chief_result": {...}}. The chat reply + the status come from
    # the Chief result (note / output / gate / approval / draft_only
    # live there, not at the top level).
    routed_to = result.get("routed_to")
    inner = result.get("chief_result")
    if isinstance(inner, dict):
        result = inner

    return {"status": result.get("status"),
            "reply": summarize_result(result),
            "business": parsed["business"],
            "task_type": parsed["task_type"],
            "gated_action": parsed["gated_action"],
            "routed_to": routed_to,
            "result": result,
            "interpretation": interpretation,
            "brain_status": brain.get("status")}


def main(argv=None):
    """CLI for a manual test: python3 chat_gateway.py --message "..."
    [--business agency] [--store-dir DIR]. Prints the result JSON."""
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--message", required=True)
    parser.add_argument("--business", default=None)
    parser.add_argument("--store-dir", default=None)
    parser.add_argument("--timeout", type=int, default=RUN_TIMEOUT_S)
    args = parser.parse_args(argv)
    out = run_chat(args.message, business=args.business,
                   store_dir=args.store_dir, timeout=args.timeout)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
