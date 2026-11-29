"""test_f9.py — FOUNDER OS F9 tests for the Digital workers (REAL).

The 7 Digital section agents are real deterministic workers now (F9):
their output is computed from repo files (kit/, gate0.py, pa-vet-list
CSV, gate0-status.md) with no mock-brain call — draft-only, gated,
fail-closed. These tests assert the real-worker contract:
deterministic output, brain-independence, no "[MOCK DRAFT]",
mock_brain False, gates correct, sale/launch blocked at Gate 0.
Stdlib + pytest only; no network, no live call, $0.
"""

import importlib.util
import os
import shutil
import sys
import tempfile

import pytest

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPT_DIR = os.path.join(BASE, "02-Digital-Product-Department")
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")

sys.path.insert(0, CEO_CORE_DIR)
sys.path.insert(0, DEPT_DIR)

import chief_of_staff_products as chief  # noqa: E402
import digital_qa  # noqa: E402
import gate0  # noqa: E402
from brain import BrainFactory  # noqa: E402

WORKERS = digital_qa.WORKERS


def _load_agent(rel_path, module_name):
    spec = importlib.util.spec_from_file_location(
        module_name, os.path.join(DEPT_DIR, rel_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def tmp_paths():
    d = tempfile.mkdtemp()
    return (os.path.join(d, "tasks.json"), os.path.join(d, "approvals.json"))


def _run_worker(kind, title="test f9", payload=None, brain=None):
    for k, rel_path, cls_name, _g, _s, _r, _e in WORKERS:
        if k == kind:
            mod = _load_agent(rel_path, "f9_test_" + kind)
            agent = getattr(mod, cls_name)()
            tasks_p, appr_p = tmp_paths()
            task = {"type": kind, "title": title}
            if payload:
                task["payload"] = payload
            return agent.run(task, brain=brain, approvals_path=appr_p)
    raise AssertionError("unknown worker %s" % kind)


# --- workers table (2) ------------------------------------------------------

def test_workers_table_seven_real():
    inv = digital_qa.workers_inventory()
    assert inv["total"] == 7
    assert inv["real"] == 7
    assert inv["mock"] == 0
    assert [w["task_kind"] for w in inv["workers"]] == [
        "kit_build", "kit_qa", "clinic_research", "gate0_check",
        "launch_prep", "kit_sales", "support_draft"]


def test_workers_table_gates():
    assert [w[3] for w in WORKERS] == [
        "ok", "ok", None, None, "go", "send", "send"]
    assert [w[4] for w in WORKERS] == [
        "product", "product", "research", "finance",
        "launch", "sales", "support"]


# --- real output, one per worker (7) ----------------------------------------

@pytest.mark.parametrize("kind,expected", [
    ("kit_build", "draft-ready"),
    ("kit_qa", "draft-ready"),
    ("clinic_research", "draft-ready"),
    ("gate0_check", "draft-ready"),
    ("launch_prep", "blocked-gate0"),
    ("kit_sales", "draft-ready"),
    ("support_draft", "draft-ready"),
])
def test_worker_real_output(kind, expected):
    r = _run_worker(kind)
    text = (r.get("output") or "") + (r.get("notes") or "")
    assert r.get("status") == expected
    assert r.get("mock_brain") is False
    assert r.get("draft_only") is True
    assert "[MOCK DRAFT]" not in text


# --- determinism + brain-independence (2) ------------------------------------

def test_kit_build_deterministic_twice():
    r1 = _run_worker("kit_build")
    r2 = _run_worker("kit_build")
    assert r1.get("output") == r2.get("output")
    assert r1.get("status") == r2.get("status")
    assert r1.get("parts_built") == 6


def test_kit_build_brain_independent():
    brain = BrainFactory.get_brain("agency")
    r_brain = _run_worker("kit_build", brain=brain)
    r_none = _run_worker("kit_build", brain=None)
    assert r_brain.get("output") == r_none.get("output")
    assert "[MOCK DRAFT]" not in (r_brain.get("output") or "")


# --- fail-closed (3) ---------------------------------------------------------

def test_qa_kit_broken_dir_fails():
    tmp_kit = tempfile.mkdtemp()
    for name in ("01-reminder-cadence-pack.md",
                 "02-same-day-rebooking.md",
                 "03-waitlist-fill-sop.md",
                 "04-no-show-log-tracker.md",
                 "04-no-show-log-tracker.csv",
                 "05-deposit-policy-template.md"):
        shutil.copy(os.path.join(DEPT_DIR, "kit", name),
                    os.path.join(tmp_kit, name))
    result = digital_qa.qa_kit(tmp_kit)
    assert result["parts_built"] == 5
    assert result["per_part"]["front-desk-quick-card"].startswith("FAIL")


def test_gate0_missing_status_file_not_passed():
    assert gate0.read_gate0_status(
        "/nonexistent/gate0-status.md")["status"] == "NOT PASSED"
    assert gate0.gate0_passed("/nonexistent/gate0-status.md") is False


def test_unknown_gated_action_errors():
    r = _run_worker("kit_build", payload=None)
    assert r.get("status") == "draft-ready"
    mod = _load_agent("sections/product/agents/kit_builder.py",
                      "f9_test_gated_err")
    tasks_p, appr_p = tmp_paths()
    err = mod.KitBuilderAgent().run(
        {"type": "kit_build", "title": "bad gate",
         "gated_action": "explode"},
        brain=None, approvals_path=appr_p)
    assert err.get("status") == "error"
    assert "explode" in (err.get("error") or "")


# --- Chief digital_state (3) -------------------------------------------------

def test_chief_digital_state_draft_ready():
    tasks_p, appr_p = tmp_paths()
    r = chief.handle_task(
        {"type": "digital_state", "title": "test digital state"},
        tasks_path=tasks_p, approvals_path=appr_p)
    assert r["status"] == "draft-ready"
    out = r.get("output", {})
    assert out.get("gate0", {}).get("status") == "NOT PASSED"
    assert out.get("kit", {}).get("present") == 6
    assert out.get("qa", {}).get("parts_built") == 6


def test_chief_digital_state_workers_and_pa():
    tasks_p, appr_p = tmp_paths()
    r = chief.handle_task(
        {"type": "digital_state", "title": "test digital state workers"},
        tasks_path=tasks_p, approvals_path=appr_p)
    out = r.get("output", {})
    assert out.get("workers", {}).get("real") == 7
    assert out.get("workers", {}).get("mock") == 0
    assert out.get("workers_qa", {}).get("real") == 7
    assert out.get("pa_list", {}).get("rows") == 39


def test_chief_digital_state_launch_blocked():
    tasks_p, appr_p = tmp_paths()
    r = chief.handle_task(
        {"type": "digital_state", "title": "test digital state blocked"},
        tasks_path=tasks_p, approvals_path=appr_p)
    out = r.get("output", {})
    assert out.get("launch_blocked") is True
    assert len(out.get("blockers") or []) >= 3
    assert any("Gate 0" in b for b in out.get("blockers", []))
    assert any("Gate 1" in b for b in out.get("blockers", []))


# --- Chief carries digital + workers (2) --------------------------------------

def test_chief_carries_digital_workers_kit_build():
    tasks_p, appr_p = tmp_paths()
    r = chief.handle_task(
        {"type": "kit_build", "title": "test carries"},
        tasks_path=tasks_p, approvals_path=appr_p)
    assert r["status"] == "draft-ready"
    assert r.get("digital", {}).get("gate0", {}).get("status") == "NOT PASSED"
    assert r.get("digital", {}).get("kit", {}).get("present") == 6
    assert r.get("digital", {}).get("qa", {}).get("parts_built") == 6
    assert r.get("workers", {}).get("real") == 7


def test_chief_carries_digital_workers_kit_sales():
    tasks_p, appr_p = tmp_paths()
    r = chief.handle_task(
        {"type": "kit_sales", "title": "test carries sales"},
        tasks_path=tasks_p, approvals_path=appr_p)
    assert r["status"] == "draft-ready"
    assert r.get("digital", {}).get("kit", {}).get("present") == 6
    assert r.get("workers", {}).get("real") == 7
    assert r.get("mock_brain") is False


# --- QA agreement (2) ---------------------------------------------------------

def test_qa_kit_agrees_with_kit_qa_agent():
    kit = digital_qa.qa_kit()
    assert kit["parts_built"] == 6
    assert kit["global"] == "PASS"
    r = _run_worker("kit_qa")
    assert r.get("per_part") == kit["per_part"]
    assert r.get("parts_built") == kit["parts_built"]


def test_qa_workers_seven_real():
    result = digital_qa.qa_workers()
    assert result["real"] == 7
    assert result["total"] == 7
    assert all(v["verdict"] == "PASS"
               for v in result["workers"].values())


# --- gated / blocked (2) ------------------------------------------------------

def test_gated_send_pending_nothing_granted():
    tasks_p, appr_p = tmp_paths()
    r = chief.handle_task(
        {"type": "kit_sales", "title": "test gated send",
         "gated_action": "send"},
        tasks_path=tasks_p, approvals_path=appr_p)
    assert r["status"] == "pending-approval"
    import json  # noqa: PLC0415
    with open(appr_p, encoding="utf-8") as f:
        appr = json.load(f)
    assert len([x for x in appr["records"]
                if x["status"] == "approved"]) == 0
    assert len([x for x in appr["records"]
                if x["status"] == "pending"]) == 1


def test_mark_sold_blocked_gate0():
    tasks_p, appr_p = tmp_paths()
    r = chief.handle_task(
        {"type": "kit_build", "title": "test mark sold",
         "payload": {"mark_sold": True}},
        tasks_path=tasks_p, approvals_path=appr_p)
    assert r["status"] == "blocked-gate0"
    r2 = _run_worker("kit_sales", payload={"mark_sold": True})
    assert r2.get("status") == "blocked-gate0"


# --- no live path (1) ----------------------------------------------------------

def test_workers_have_no_live_send_path():
    for kind, rel_path, _cls, _g, _s, _r, _e in WORKERS:
        path = os.path.join(DEPT_DIR, rel_path)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for needle in ("smtplib", "requests.post", "os.system",
                       "subprocess", '"status": "sold"',
                       '"status": "launched"'):
            assert needle not in text, f"{kind}: {needle!r}"
