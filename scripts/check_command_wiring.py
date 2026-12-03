#!/usr/bin/env python3
"""Command Center live wiring — 10 checks (Phase 6, item 3).

What it checks (offline ONLY — no network, no live call, ever;
temp stores only, never the real store/):
  1. Wiring inventory: command_center/ modules + README exist; the
     taskboard server has /api/chat + /api/events; the dashboard
     has the live chat input + the live events feed.
  2. Gateway KNOWN_TYPES match the REAL Chief routing tables
     (re-derived by AST from the three chief files — no imports,
     no src collision — plus the agent files' `gate = ...`, the
     digital_state / content_state special branches, and the
     CEO-level find_skill route in main_ceo_bot.py).
  3. parse_message maps the canonical commands (all three
     businesses + gated verbs) and clarifies the unknown — never
     invents a type.
  4. run_chat draft-only: a caption request returns draft-ready,
     no gated_action, a tasks.json entry, and NO new approval.
  5. run_chat gated PENDING: "send the day 4 outreach" returns
     pending-approval, the approval IS recorded, the worker is
     NOT run (no draft output).
  6. Approval decide works: the exact gate word approves, a wrong
     word refuses — straight through ApprovalCentre.decide.
  7. Event stream from REAL events: after checks 4+5 the temp
     log holds task.received + task.completed lines, and the
     gated approval shows in approval_summary (the Chief's gated
     block records the approval but emits no approval.requested
     event — only the department managers emit approval.*);
     an empty store feeds an empty feed, no crash.
  8. No live send/publish/spend/delete path: the new modules +
     the new server endpoints contain no live-execution call; the
     only subprocess targets are run_office.py + brain_interpret.py
     (brain classification, one-click app 2026-11-29).
  9. Sandbox isolation: the temp-store runs left the real store
     (tasks.json / approvals.json / logs/events.jsonl) byte-identical.
 10. HTML honesty: m2 chat input enabled + wired to /api/chat,
     "no fake replies" kept; m12 live feed wired to /api/events,
     the stale "no event bus until F4" text gone; m3 voice still
     disabled; m4 personas still display-only.

Usage: python3 scripts/check_command_wiring.py
Exit 0 when all 10 pass, 1 otherwise.
"""
import ast
import hashlib
import json
import os
import re
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "command_center"))
sys.path.insert(0, os.path.join(BASE, "00-CEO-Core"))

import chat_gateway  # noqa: E402
import event_stream  # noqa: E402
from approval_centre import ApprovalCentre  # noqa: E402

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


# ------------------------------------------------------------------
# 2. Re-derive the real routing tables by AST (no chief import).
# ------------------------------------------------------------------
CHIEF_FILES = {
    "agency": os.path.join(BASE, "01-Agency-Department",
                           "chief_of_staff_agency.py"),
    "products": os.path.join(BASE, "02-Digital-Product-Department",
                             "chief_of_staff_products.py"),
    "content": os.path.join(BASE, "03-Content-Creation-Department",
                            "chief_of_staff_content.py"),
}
SPECIAL_BRANCHES = {
    # find_skill is a CEO-level route, not a Chief route
    # (00-CEO-Core/main_ceo_bot.py route_task handles it directly —
    # business-agnostic, never goes to a Chief).
    "agency": {"find_skill": None},
    "products": {"digital_state": None},
    "content": {"content_state": None},
}
CEO_ROUTE_FILE = os.path.join(BASE, "00-CEO-Core", "main_ceo_bot.py")


def _agent_gate(agent_path):
    """The `gate = "..."` class attribute of a section agent file."""
    if not os.path.exists(agent_path):
        return None
    m = re.search(r'^\s*gate\s*=\s*"([^"]+)"', _read(agent_path),
                  flags=re.M)
    return m.group(1) if m else None


def _derive_routing(business):
    """{type: gate_word} from the chief file: dict-table gates from
    the last string element of each tuple value; content section
    gates from the agent files (their tuples carry no gate)."""
    text = _read(CHIEF_FILES[business])
    tree = ast.parse(text)
    tables = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in (
                    "ROUTING", "SECTION_ROUTING", "DEPARTMENT_ROUTING")
                and isinstance(node.value, ast.Dict)):
            continue
        table = {}
        for key, val in zip(node.value.keys, node.value.values):
            if not (isinstance(key, ast.Constant)
                    and isinstance(key.value, str)):
                continue
            gate = None
            if isinstance(val, ast.Tuple) and val.elts:
                last = val.elts[-1]
                if isinstance(last, ast.Constant) \
                        and isinstance(last.value, str):
                    gate = last.value
            # Content section agents: gate lives in the agent file.
            if (business == "content"
                    and node.targets[0].id == "SECTION_ROUTING"
                    and isinstance(val, ast.Tuple) and val.elts
                    and isinstance(val.elts[0], ast.Constant)):
                agent_path = os.path.join(
                    os.path.dirname(CHIEF_FILES[business]),
                    val.elts[0].value)
                gate = _agent_gate(agent_path)
            table[key.value] = gate
        tables[node.targets[0].id] = table
    merged = {}
    for table in tables.values():
        merged.update(table)
    merged.update(SPECIAL_BRANCHES.get(business, {}))
    return merged, tables


def _approvals_list(path):
    """Approvals file -> list. The gateway writes
    {"schema": "approvals-v1", "records": [...]}."""
    if not os.path.exists(path):
        return []
    data = json.loads(_read(path))
    if isinstance(data, dict):
        return data.get("records") or data.get("approvals") or []
    if isinstance(data, list):
        return data
    return []


def main():
    protected = {
        "tasks": os.path.join(BASE, "store", "tasks.json"),
        "approvals": os.path.join(BASE, "store", "approvals.json"),
        "events": os.path.join(BASE, "logs", "events.jsonl"),
    }
    protected_before = {k: _sha(p) for k, p in protected.items()
                        if os.path.exists(p)}

    # ---------- 1. Wiring inventory ----------
    cc_dir = os.path.join(BASE, "command_center")
    server = _read(os.path.join(BASE, "scripts", "taskboard_server.py"))
    html = _read(os.path.join(BASE, "dashboards", "command-center.html"))
    inv_ok = (
        os.path.exists(os.path.join(cc_dir, "chat_gateway.py"))
        and os.path.exists(os.path.join(cc_dir, "event_stream.py"))
        and os.path.exists(os.path.join(cc_dir, "README.md"))
        and '"/api/chat"' in server and '"/api/events"' in server
        and '"/api/voice/turn"' in server and '"/api/voice/status"' in server
        and 'id="chat-input"' in html
        and 'id="exec-live-body"' in html)
    check("wiring inventory: command_center/ modules + /api/chat + "
          "/api/events + /api/voice/turn + /api/voice/status + live chat "
          "input + live feed table", inv_ok)

    # ---------- 2. Gateway table vs the real chief tables ----------
    derived = {}
    tables_ok = True
    details = []
    for business in ("agency", "products", "content"):
        merged, tables = _derive_routing(business)
        derived[business] = merged
        gw = chat_gateway.KNOWN_TYPES[business]
        missing = sorted(set(gw) - set(merged))
        extra = sorted(set(merged) - set(gw))
        bad_gate = sorted(
            t for t in gw if t in merged and gw[t] != merged[t])
        if missing or extra or bad_gate:
            tables_ok = False
        details.append(
            f"{business}: chief={len(merged)} gateway={len(gw)} "
            f"missing={missing} extra={extra} bad_gate={bad_gate}")
    # The CEO-level special routes live outside the chief files.
    ceo_text = _read(CEO_ROUTE_FILE)
    ceo_ok = 'task.get("type") == "find_skill"' in ceo_text
    tables_ok = tables_ok and ceo_ok
    check("gateway KNOWN_TYPES match the real Chief routing tables "
          "(AST re-derivation, gates included) + the CEO-level "
          "find_skill route", tables_ok,
          "; ".join(details) + f"; ceo find_skill branch={ceo_ok}")

    # ---------- 3. parse_message mapping ----------
    cases = [
        ("write a caption for the Monday reel",
         "agency", "caption_write", None),
        ("send the day 4 outreach email",
         "agency", "outreach_draft", "send"),
        ("post it — publish the Monday reel",
         "agency", "publish_prep", "post it"),
        ("make a content plan for next week",
         "agency", "content_plan", None),
        ("build the vet no-show kit",
         "products", "kit_build", None),
        ("gate 0 check for the kit",
         "products", "gate0_check", None),
        ("send the kit sales email",
         "products", "kit_sales", "send"),
        ("write a script for the ToolPilot video",
         "content", "script_write", None),
        ("launch the kit, go",
         "products", "launch_prep", "go"),
    ]
    map_ok = True
    for msg, biz, typ, gate in cases:
        got = chat_gateway.parse_message(msg)
        if not (got["status"] == "task" and got["business"] == biz
                and got["task_type"] == typ
                and got["gated_action"] == gate):
            map_ok = False
            print(f"    map FAIL: {msg!r} -> {got}")
    unknown = chat_gateway.parse_message("what is the weather today")
    map_ok = map_ok and unknown["status"] == "clarify"
    check("parse_message maps canonical commands (3 businesses + "
          "gated verbs) and clarifies the unknown", map_ok,
          f"{len(cases)} cases + clarify")

    # ---------- 4 + 5. run_chat in a temp store ----------
    tmp = tempfile.mkdtemp(prefix="cc-wiring-check-")
    store_dir = os.path.join(tmp, "store")
    os.makedirs(store_dir, exist_ok=True)

    draft = chat_gateway.run_chat(
        "write a caption for the Monday reel", store_dir=store_dir)
    tasks_after_draft = _read(
        os.path.join(store_dir, "tasks.json")) \
        if os.path.exists(os.path.join(store_dir, "tasks.json")) else "[]"
    approvals_raw = _read(
        os.path.join(store_dir, "approvals.json")) \
        if os.path.exists(os.path.join(store_dir, "approvals.json")) \
        else "[]"
    try:
        approvals_parsed = json.loads(approvals_raw)
    except json.JSONDecodeError:
        approvals_parsed = None
    if isinstance(approvals_parsed, dict):
        approvals_parsed = approvals_parsed.get("records") \
            or approvals_parsed.get("approvals") or []
    draft_ok = (
        draft["status"] == "draft-ready"
        and draft["gated_action"] is None
        and draft["result"] is not None
        and draft["result"].get("draft_only") is True
        and "caption" in tasks_after_draft
        and isinstance(approvals_parsed, list)
        and len(approvals_parsed) == 0)
    check("run_chat draft-only: caption -> draft-ready, no gated "
          "action, task logged, no approval created", draft_ok,
          f"status={draft['status']}")

    gated = chat_gateway.run_chat(
        "send the day 4 outreach email", store_dir=store_dir)
    approvals = _approvals_list(os.path.join(store_dir, "approvals.json"))
    gated_ok = (
        gated["status"] == "pending-approval"
        and gated["gated_action"] == "send"
        and gated["result"] is not None
        and gated["result"].get("draft_only") is True
        and "output" not in gated["result"]
        and len(approvals) == 1
        and approvals[0].get("status") == "pending"
        and approvals[0].get("action") == "send")
    check("run_chat gated PENDING: send outreach -> pending-approval, "
          "approval recorded, worker NOT run", gated_ok,
          f"status={gated['status']} approvals={len(approvals)}")
    approval_id = approvals[0]["id"] if gated_ok else None
    # Capture the pending count NOW — check 6 decides this approval,
    # so check 7 must not re-read it as pending.
    pending_after_gated = event_stream.approval_summary(
        store_dir=store_dir)["pending_count"] if gated_ok else None

    # ---------- 6. Approval decide through the real centre ----------
    decide_ok = False
    if approval_id:
        centre = ApprovalCentre(
            approvals_path=os.path.join(store_dir, "approvals.json"))
        try:
            centre.decide(approval_id, "approve", gate_word="ok")
            decide_ok = False  # wrong word must refuse
        except ValueError:
            record = centre.decide(approval_id, "approve",
                                   gate_word="send")
            decide_ok = record.get("status") == "approved"
    check("ApprovalCentre.decide: wrong gate word refuses, exact "
          "word 'send' approves", decide_ok,
          f"approval={approval_id}")

    # ---------- 7. Event stream from REAL events ----------
    # The Chief's gated block records the approval but does NOT
    # emit an approval.requested event (only the department
    # managers emit approval.* — the bus docstring says approval
    # events are "emitted by callers"). So the feed's proof for
    # the gated run is task.received + task.completed in the log
    # AND the pending approval in approval_summary.
    events = event_stream.recent_events(store_dir=store_dir)
    types = [e["type"] for e in events]
    approvals_feed = event_stream.approval_summary(store_dir=store_dir)
    feed_ok = (
        "task.received" in types
        and "task.completed" in types
        and pending_after_gated == 1
        and approvals_feed["total"] == 1
        and all(e.get("id") and e.get("ts") and e.get("seq") is not None
                for e in events))
    empty = event_stream.feed(store_dir=os.path.join(tmp, "empty-store"))
    feed_ok = feed_ok and empty["events"] == [] \
        and empty["tasks"]["total"] == 0 \
        and empty["approvals"]["pending_count"] == 0
    check("event stream reads REAL events (task.received + "
          "task.completed from the temp log; the gated approval "
          "shows in approval_summary); empty store feeds an empty "
          "feed", feed_ok,
          f"events={len(events)} types={sorted(set(types))} "
          f"pending_at_gate={pending_after_gated} "
          f"approvals_total={approvals_feed['total']}")

    # ---------- 8. No live send/publish/spend/delete path ----------
    banned = ("gmail_send(", "instagram", "requests.", "urllib",
              "http.client", "os.system", "eval(", "exec(", "openai",
              "anthropic", "vapi", "twilio", "stripe", "paypal")
    new_files = [os.path.join(cc_dir, "chat_gateway.py"),
                 os.path.join(cc_dir, "event_stream.py")]
    live_ok = True
    for path in new_files:
        text = _read(path).lower()
        hits = [b for b in banned if b in text]
        if hits:
            live_ok = False
            print(f"    live-path FAIL: {path} contains {hits}")
    # One-click app (2026-11-29): the gateway has exactly TWO
    # subprocess call sites — run_office.py (the task runner) and
    # brain_interpret.py (live-brain classification, D2). Nothing else.
    gw_text = _read(os.path.join(cc_dir, "chat_gateway.py"))
    sub_calls = re.findall(r"subprocess\.\w+\(", gw_text)
    live_ok = live_ok and sub_calls == ["subprocess.run(",
                                        "subprocess.run("] \
        and "RUN_OFFICE" in gw_text and "BRAIN_INTERPRET" in gw_text
    # The new server endpoints call only the gateway + the stream.
    live_ok = live_ok and "run_chat" in server \
        and "_event_stream().feed" in server
    check("no live send/publish/spend/delete path in the new modules; "
          "only subprocess targets are run_office.py + brain_interpret.py",
          live_ok,
          f"subprocess calls={sub_calls}")

    # ---------- 9. Sandbox isolation (real store untouched) ----------
    iso_ok = True
    for key, path in protected.items():
        if key in protected_before:
            now = _sha(path)
            if now != protected_before[key]:
                iso_ok = False
                print(f"    isolation FAIL: {key} changed "
                      f"{protected_before[key][:8]} -> {now[:8]}")
    check("sandbox isolation: temp-store runs left the real store "
          "byte-identical", iso_ok,
          f"checked={sorted(protected_before)}")

    # ---------- 10. HTML honesty ----------
    m2 = html[html.find('id="m2"'):html.find('id="m3"')]
    m3 = html[html.find('id="m3"'):html.find('id="m4"')]
    m4 = html[html.find('id="m4"'):html.find('id="m12"')]
    m12 = html[html.find('id="m12"'):html.find('id="m13"')]
    m2_input = m2[m2.find('id="chat-input"'):
                  m2.find('id="chat-input"') + 200]
    honesty_ok = (
        'disabled' not in m2_input
        and "not a live chat" not in m2 and "SHELL" not in m2
        and "no fake replies" in m2
        and "/api/chat" in html
        and "no event bus until F4" not in m12
        and "/api/events" in html
        and 'id="voice-mic"' in m3 and 'disabled' in m3
        and "the mic is off" in m3
        and "DISPLAY ONLY" in m4
        and "the underlying brain does not switch" in m4)
    check("HTML honesty: m2 chat enabled + wired to /api/chat, m12 "
          "live feed wired to /api/events, m3 voice still disabled, "
          "m4 personas still display-only", honesty_ok)

    total = sum(CHECKS)
    print(f"\n{total}/{len(CHECKS)} checks passed")
    return 0 if total == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
