"""Command Center live wiring — 24 tests (Phase 6, item 3).

Real code under test (stdlib only, temp stores only — never the
real store/; no network, no live LLM calls, no send/publish/spend/
delete/deploy, $0):

  * command_center/chat_gateway.py — parse_message (keyword map
    over the REAL Chief routing types only; unknown input
    clarifies, never invents a type), summarize_result, run_chat
    (subprocess to scripts/run_office.py — the existing CLI
    routing, never in-process).
  * command_center/event_stream.py — recent_events / task_summary /
    approval_summary / feed, pure reads from the event-bus log +
    the store files.
  * scripts/check_command_wiring.py's routing derivation is
    re-implemented here independently (AST, no chief import — the
    two vendored `src` packages collide in one process, F8).
"""
import ast
import hashlib
import json
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "command_center"))

import chat_gateway  # noqa: E402
import event_stream  # noqa: E402

CHIEF_FILES = {
    "agency": REPO_ROOT / "01-Agency-Department"
    / "chief_of_staff_agency.py",
    "products": REPO_ROOT / "02-Digital-Product-Department"
    / "chief_of_staff_products.py",
    "content": REPO_ROOT / "03-Content-Creation-Department"
    / "chief_of_staff_content.py",
}
SPECIAL_BRANCHES = {
    # find_skill is a CEO-level route (main_ceo_bot.py route_task),
    # not a Chief route.
    "agency": {"find_skill": None},
    "products": {"digital_state": None},
    "content": {"content_state": None},
}


def _agent_gate(agent_path):
    if not agent_path.exists():
        return None
    m = re.search(r'^\s*gate\s*=\s*"([^"]+)"',
                  agent_path.read_text(encoding="utf-8"), flags=re.M)
    return m.group(1) if m else None


def _derive_routing(business):
    """{type: gate_word} re-derived from the chief file by AST."""
    tree = ast.parse(CHIEF_FILES[business].read_text(encoding="utf-8"))
    merged = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in (
                    "ROUTING", "SECTION_ROUTING", "DEPARTMENT_ROUTING")
                and isinstance(node.value, ast.Dict)):
            continue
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
            if (business == "content"
                    and node.targets[0].id == "SECTION_ROUTING"
                    and isinstance(val, ast.Tuple) and val.elts
                    and isinstance(val.elts[0], ast.Constant)):
                gate = _agent_gate(
                    CHIEF_FILES[business].parent
                    / val.elts[0].value)
            merged[key.value] = gate
    merged.update(SPECIAL_BRANCHES.get(business, {}))
    return merged


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ------------------------------------------------------------------
# parse_message
# ------------------------------------------------------------------

def test_business_inference_products():
    assert chat_gateway.infer_business("build the vet no-show kit") \
        == "products"
    assert chat_gateway.infer_business("gate 0 check") == "products"


def test_business_inference_content():
    assert chat_gateway.infer_business(
        "write a script for the ToolPilot video") == "content"
    assert chat_gateway.infer_business(
        "content plan for ToolPilot") == "content"
    # A bare "content plan" is agency work (the weekly social plan)
    # — the word "content" alone does not switch business.
    assert chat_gateway.infer_business(
        "content plan for next week") == "agency"


def test_business_default_agency():
    assert chat_gateway.infer_business("write a caption") == "agency"
    assert chat_gateway.infer_business("send the day 4 outreach") \
        == "agency"


def test_parse_caption_draft():
    got = chat_gateway.parse_message("write a caption for the Monday reel")
    assert got["status"] == "task"
    assert got["business"] == "agency"
    assert got["task_type"] == "caption_write"
    assert got["gated_action"] is None
    assert "gated_action" not in got["task"]


def test_parse_send_outreach():
    got = chat_gateway.parse_message("send the day 4 outreach email")
    assert got["status"] == "task"
    assert got["task_type"] == "outreach_draft"
    assert got["gated_action"] == "send"
    assert got["task"]["gated_action"] == "send"


def test_parse_post_it_publish():
    got = chat_gateway.parse_message("post it — publish the Monday reel")
    assert got["status"] == "task"
    assert got["task_type"] == "publish_prep"
    assert got["gated_action"] == "post it"


def test_parse_launch_go():
    got = chat_gateway.parse_message("launch the kit, go")
    assert got["status"] == "task"
    assert got["business"] == "products"
    assert got["task_type"] == "launch_prep"
    assert got["gated_action"] == "go"


def test_parse_kit_build():
    got = chat_gateway.parse_message("build the vet no-show kit")
    assert got["status"] == "task"
    assert got["business"] == "products"
    assert got["task_type"] == "kit_build"
    assert got["gated_action"] is None


def test_parse_explicit_type_name():
    got = chat_gateway.parse_message("run caption_write for the reel")
    assert got["status"] == "task" and got["task_type"] == "caption_write"
    got = chat_gateway.parse_message("run kit_build now")
    assert got["status"] == "task" and got["business"] == "products"
    assert got["task_type"] == "kit_build"


def test_parse_unknown_clarifies():
    got = chat_gateway.parse_message("what is the weather today")
    assert got["status"] == "clarify"
    assert "task_type" not in got or got.get("task_type") is None
    assert "caption" in got["reply"]  # the reply lists examples


def test_parse_empty_clarifies():
    assert chat_gateway.parse_message("")["status"] == "clarify"
    assert chat_gateway.parse_message("   ")["status"] == "clarify"


def test_parse_ok_not_attached_from_chat_text():
    # "ok" is a casual word — an ok-gated draft must NOT become a
    # gated action from chat text; Boss approves in module 11.
    got = chat_gateway.parse_message("ok, make a content plan")
    assert got["status"] == "task"
    assert got["task_type"] == "content_plan"
    assert got["gated_action"] is None


# ------------------------------------------------------------------
# summarize_result
# ------------------------------------------------------------------

def test_summarize_draft_ready():
    reply = chat_gateway.summarize_result({
        "status": "draft-ready",
        "note": "DRAFT ONLY — mock brain ($0). Boss's gate word is "
                "needed to send/use the output: 'ok'.",
        "output": {"caption": "Never miss a call."},
        "gate": "ok"})
    assert "DRAFT ONLY" in reply
    assert "Never miss a call" in reply
    assert "'ok'" in reply


def test_summarize_pending_approval():
    reply = chat_gateway.summarize_result({
        "status": "pending-approval",
        "note": "Gated action refused — PENDING approval recorded.",
        "gated_action": "send",
        "approval": {"id": "abcdef123456", "status": "pending"}})
    assert "PENDING" in reply
    assert "abcdef123456" in reply
    assert "'send'" in reply
    assert "module 11" in reply


def test_summarize_error():
    reply = chat_gateway.summarize_result(
        {"status": "error", "error": "boom"})
    assert reply.startswith("Error:")
    assert "boom" in reply


# ------------------------------------------------------------------
# event_stream
# ------------------------------------------------------------------

def test_recent_events_empty_store(tmp_path):
    assert event_stream.recent_events(store_dir=str(tmp_path)) == []


def test_task_summary_empty_store(tmp_path):
    summary = event_stream.task_summary(store_dir=str(tmp_path))
    assert summary["total"] == 0
    assert summary["by_status"] == {}
    assert summary["recent"] == []


def test_feed_after_real_run(tmp_path):
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    draft = chat_gateway.run_chat(
        "write a caption for the Monday reel",
        store_dir=str(store_dir))
    assert draft["status"] == "draft-ready"
    gated = chat_gateway.run_chat(
        "send the day 4 outreach email", store_dir=str(store_dir))
    assert gated["status"] == "pending-approval"
    feed = event_stream.feed(store_dir=str(store_dir))
    types = [e["type"] for e in feed["events"]]
    assert "task.received" in types
    assert "task.completed" in types
    assert all(e.get("id") and e.get("ts") for e in feed["events"])
    assert feed["tasks"]["total"] >= 2
    # The Chief's gated block records the approval but emits no
    # approval.requested event — the pending approval shows in
    # approval_summary instead.
    assert feed["approvals"]["pending_count"] == 1


# ------------------------------------------------------------------
# run_chat end-to-end (temp stores only)
# ------------------------------------------------------------------

def test_run_chat_draft_only(tmp_path):
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat(
        "write a caption for the Monday reel",
        store_dir=str(store_dir))
    assert out["status"] == "draft-ready"
    assert out["result"]["draft_only"] is True
    tasks_data = json.loads((store_dir / "tasks.json").read_text())
    tasks = (tasks_data.get("records") if isinstance(tasks_data, dict)
             else tasks_data)
    assert any(t.get("type") == "caption_write" for t in tasks)
    approvals_path = store_dir / "approvals.json"
    if approvals_path.exists():
        data = json.loads(approvals_path.read_text())
        approvals = (data.get("records") or data.get("approvals")
                     if isinstance(data, dict) else data)
        assert len(approvals) == 0


def test_run_chat_gated_pending(tmp_path):
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat(
        "send the day 4 outreach email", store_dir=str(store_dir))
    assert out["status"] == "pending-approval"
    assert out["gated_action"] == "send"
    assert "output" not in out["result"]  # worker never ran
    data = json.loads((store_dir / "approvals.json").read_text())
    approvals = (data.get("records") or data.get("approvals")
                 if isinstance(data, dict) else data)
    assert len(approvals) == 1
    assert approvals[0]["status"] == "pending"
    assert approvals[0]["action"] == "send"


def test_run_chat_clarify_no_subprocess(tmp_path):
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    out = chat_gateway.run_chat(
        "what is the weather today", store_dir=str(store_dir))
    assert out["status"] == "clarify"
    assert out["result"] is None
    assert not (store_dir / "tasks.json").exists()


def test_run_chat_sandbox_isolation(tmp_path):
    store_dir = tmp_path / "store"
    store_dir.mkdir()
    protected = {
        "tasks": REPO_ROOT / "store" / "tasks.json",
        "approvals": REPO_ROOT / "store" / "approvals.json",
        "events": REPO_ROOT / "logs" / "events.jsonl",
    }
    before = {k: _sha(p) for k, p in protected.items() if p.exists()}
    chat_gateway.run_chat("write a caption for the Monday reel",
                          store_dir=str(store_dir))
    chat_gateway.run_chat("send the day 4 outreach email",
                          store_dir=str(store_dir))
    for key, path in protected.items():
        if key in before:
            assert _sha(path) == before[key], f"{key} changed"


# ------------------------------------------------------------------
# Routing table vs the real chiefs
# ------------------------------------------------------------------

def test_gateway_table_matches_chief_tables():
    for business in ("agency", "products", "content"):
        derived = _derive_routing(business)
        gw = chat_gateway.KNOWN_TYPES[business]
        assert set(gw) <= set(derived), \
            f"{business}: gateway types not in chief: " \
            f"{sorted(set(gw) - set(derived))}"
        for task_type, gate in gw.items():
            assert gate == derived[task_type], \
                f"{business}/{task_type}: gateway gate {gate!r} != " \
                f"chief gate {derived[task_type]!r}"


def test_chief_tables_covered_by_gateway():
    for business in ("agency", "products", "content"):
        derived = _derive_routing(business)
        gw = chat_gateway.KNOWN_TYPES[business]
        assert set(derived) <= set(gw), \
            f"{business}: chief types missing from gateway: " \
            f"{sorted(set(derived) - set(gw))}"
