"""F7 tests — Gate 0 re-definition (Polar decision-gated) + the Vet
No-Show Recovery Kit, 6/6 DRAFT (FOUNDER OS F7, 2026-11-28).

All tests use temp stores / temp files only (conftest rules): no
real store/, no real logs/, no network, no live LLM calls, no
send/publish/spend/delete. $0 everywhere.

One test pins the LIVE state (test_real_gate0_status_is_not_passed):
Gate 0 is NOT PASSED today. When Boss approves a rail and the test
passes, that test must be updated to the new state — it is a state
pin, not a forever-truth.
"""

import csv
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPT_DIR = REPO_ROOT / "02-Digital-Product-Department"
sys.path.insert(0, str(DEPT_DIR))

import gate0  # noqa: E402
import chief_of_staff_products as chief  # noqa: E402


def _load_agent(rel_path, module_name):
    spec = importlib.util.spec_from_file_location(
        module_name, os.path.join(str(DEPT_DIR), rel_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tmp_paths(tmp_path):
    return (str(tmp_path / "tasks.json"),
            str(tmp_path / "approvals.json"))


KIT_DIR = DEPT_DIR / "kit"
KIT_PART_FILES = {
    "reminder-cadence-pack": "01-reminder-cadence-pack.md",
    "same-day-rebooking": "02-same-day-rebooking.md",
    "waitlist-fill-sop": "03-waitlist-fill-sop.md",
    "no-show-log-tracker": "04-no-show-log-tracker.md",
    "deposit-policy-template": "05-deposit-policy-template.md",
    "front-desk-quick-card": "06-front-desk-quick-card.md",
}


# ---------------------------------------------------------------- rail table

class TestGate0RailTable:
    def test_polar_is_candidate_not_approved_net_46_05(self):
        pol = gate0.rails_table()["polar"]
        assert pol["status"] == "candidate"
        assert pol["approved"] is False
        assert pol["verified"] is True
        assert pol["net_49_usd"] == 46.05
        assert "BLOCKED" in pol["activation"]

    def test_lemon_squeezy_is_dead(self):
        lem = gate0.rails_table()["lemon_squeezy"]
        assert lem["status"] == "dead"
        assert lem["approved"] is False
        assert lem["net_49_usd"] is None
        assert "DEAD" in lem["activation"]

    def test_gumroad_is_backup_not_approved(self):
        gum = gate0.rails_table()["gumroad"]
        assert gum["status"] == "backup"
        assert gum["approved"] is False

    def test_no_rail_approved(self):
        assert gate0.approved_rail() is None
        assert gate0.APPROVED_RAIL is None


# ---------------------------------------------------------------- rule

class TestGate0Rule:
    def test_rule_needs_boss_approval_and_signup_test(self):
        assert "Boss approves" in gate0.GATE0_RULE
        assert "signup/payout test" in gate0.GATE0_RULE

    def test_definition_is_not_passed_with_polar_candidate(self):
        d = gate0.gate0_definition()
        assert d["status"] == "NOT PASSED"
        assert d["approved_rail"] is None
        assert d["candidate"] == "polar"
        assert d["dead_rail"] == "lemon_squeezy"

    def test_next_steps_are_boss_steps_only(self):
        steps = gate0.next_steps()
        assert len(steps) == 4
        assert steps[0].startswith("1. Boss approves")
        assert "Do NOT sign up" in gate0.rails_table()["polar"]["activation"]


# ---------------------------------------------------------------- fail-closed

class TestGate0FailClosed:
    def test_missing_status_file_is_not_passed(self, tmp_path):
        missing = str(tmp_path / "gate0-status.md")
        assert gate0.read_gate0_status(missing)["status"] == "NOT PASSED"
        assert gate0.gate0_passed(missing) is False

    def test_no_status_line_is_not_passed(self, tmp_path):
        p = tmp_path / "gate0-status.md"
        p.write_text("# Gate 0\n\nNo Status line here.\n", encoding="utf-8")
        assert gate0.read_gate0_status(str(p))["status"] == "NOT PASSED"

    def test_passed_line_is_read_as_passed(self, tmp_path):
        # Positive control: the success path really runs — a Status:
        # PASSED line is read as PASSED (this is how a future pass
        # will be recorded; today the real file says NOT PASSED).
        p = tmp_path / "gate0-status.md"
        p.write_text("Status: PASSED (2027-01-01; test evidence).\n",
                     encoding="utf-8")
        assert gate0.read_gate0_status(str(p))["status"] == "PASSED"
        assert gate0.gate0_passed(str(p)) is True

    def test_real_gate0_status_is_not_passed(self):
        # State pin: Gate 0 is NOT PASSED today (no rail approved).
        # Update this test when Boss approves a rail and the test passes.
        assert chief.read_gate0_status()["status"] == "NOT PASSED"
        assert gate0.read_gate0_status(
            str(DEPT_DIR / "gate0-status.md"))["status"] == "NOT PASSED"


# ---------------------------------------------------------------- Chief: kit

class TestChiefKit:
    def test_kit_build_draft_ready_6_of_6_real_files(self, tmp_path):
        tasks_p, appr_p = _tmp_paths(tmp_path)
        r = chief.handle_task({"type": "kit_build", "title": "t"},
                              tasks_path=tasks_p, approvals_path=appr_p)
        out = r["output"]
        assert r["status"] == "draft-ready"
        assert out["blueprint_present"] is True
        assert out["parts"] == gate0.KIT_PARTS
        assert out["price_usd_one_time"] == 49
        assert out["kit_status"] == "DRAFT"
        assert out["kit_parts_present"] == 6
        real = [s for s, p in out["kit_parts_built"].items()
                if p["present"] and p["chars"] > 500]
        assert len(real) == 6
        assert r["gate0"]["status"] == "NOT PASSED"
        assert r["draft_only"] is True and r["gate"] == "ok"

    def test_gate0_check_carries_rail_table(self, tmp_path):
        tasks_p, appr_p = _tmp_paths(tmp_path)
        r = chief.handle_task({"type": "gate0_check", "title": "t"},
                              tasks_path=tasks_p, approvals_path=appr_p)
        assert r["status"] == "draft-ready"
        assert r["output"]["gate0"]["status"] == "NOT PASSED"
        assert r["output"]["rails"]["polar"]["status"] == "candidate"
        assert r["output"]["approved_rail"] is None

    def test_mark_sold_is_blocked_gate0(self, tmp_path):
        tasks_p, appr_p = _tmp_paths(tmp_path)
        r = chief.handle_task(
            {"type": "kit_build", "title": "t",
             "payload": {"mark_sold": True}},
            tasks_path=tasks_p, approvals_path=appr_p)
        assert r["status"] == "blocked-gate0"
        assert "sales are still 0" in r["note"]

    def test_gated_send_is_pending_nothing_granted(self, tmp_path):
        tasks_p, appr_p = _tmp_paths(tmp_path)
        r = chief.handle_task(
            {"type": "kit_build", "title": "t", "gated_action": "send"},
            tasks_path=tasks_p, approvals_path=appr_p)
        assert r["status"] == "pending-approval"
        with open(appr_p, encoding="utf-8") as f:
            appr = json.load(f)
        assert all(x["status"] != "approved" for x in appr["records"])


# ---------------------------------------------------------------- agents

class TestKitAgents:
    def test_builder_draft_ready_6_of_6_sale_blocked(self, tmp_path):
        kb = _load_agent("sections/product/agents/kit_builder.py",
                         "test_f7_kit_builder")
        _t, appr_p = _tmp_paths(tmp_path)
        r = kb.KitBuilderAgent().run(
            {"type": "kit_build", "title": "t"},
            brain=None, approvals_path=appr_p)
        assert r["status"] == "draft-ready"
        assert r["parts_built"] == 6
        assert all(v == "PASS" for v in r["per_part"].values())
        sold = kb.KitBuilderAgent().run(
            {"type": "kit_build", "title": "t",
             "payload": {"mark_sold": True}},
            brain=None, approvals_path=appr_p)
        assert sold["status"] == "blocked-gate0"

    def test_qa_draft_ready_6_of_6_pass(self, tmp_path):
        qa = _load_agent("sections/product/agents/kit_qa.py",
                         "test_f7_kit_qa")
        _t, appr_p = _tmp_paths(tmp_path)
        r = qa.KitQAAgent().run(
            {"type": "kit_qa", "title": "t"},
            brain=None, approvals_path=appr_p)
        assert r["status"] == "draft-ready"
        assert r["parts_built"] == 6
        assert all(v == "PASS" for v in r["per_part"].values())
        assert "Gate 1" in r["output"] and "OPEN" in r["output"]

    def test_rails_checker_names_polar_candidate_lemon_dead(self, tmp_path):
        pr = _load_agent(
            "sections/finance/agents/payment_rails_checker.py",
            "test_f7_rails_checker")
        _t, appr_p = _tmp_paths(tmp_path)
        r = pr.PaymentRailsCheckerAgent().run(
            {"type": "gate0_check", "title": "t"},
            brain=None, approvals_path=appr_p)
        assert r["status"] == "draft-ready"
        assert "Lemon Squeezy is DEAD" in r["output"]
        assert "Polar" in r["output"]
        assert "NOT approved" in r["output"]


# ---------------------------------------------------------------- kit content

class TestKitContent:
    def test_tracker_sample_math_recomputes(self):
        with open(KIT_DIR / "04-no-show-log-tracker.csv",
                  encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        missed = [r for r in rows if r["status"] == "No-show"]
        rebooked = [r for r in missed if r["rebooked_date"].strip()]
        lost = sum(int(r["visit_value_usd"]) for r in missed)
        assert len(missed) == 10
        assert lost == 2000
        assert round(len(rebooked) / len(missed) * 100) == 40

    def test_policy_attorney_note_twice_and_not_legal_advice(self):
        text = (KIT_DIR / "05-deposit-policy-template.md").read_text(
            encoding="utf-8")
        assert text.lower().count(
            "have your own attorney review before using") >= 2
        assert "not legal advice" in text.lower()

    def test_quick_card_has_exactly_5_numbered_lines(self):
        text = (KIT_DIR / "06-front-desk-quick-card.md").read_text(
            encoding="utf-8")
        numbered = [ln for ln in text.splitlines()
                    if re.match(r"^\d+\. ", ln.strip())]
        assert len(numbered) == 5

    def test_talvenor_spelled_correctly_everywhere(self):
        all_kit = ""
        for fname in list(KIT_PART_FILES.values()) + ["README.md"]:
            all_kit += (KIT_DIR / fname).read_text(encoding="utf-8") + "\n"
        variants = sorted(set(re.findall(r"(?i)talven\w*", all_kit)))
        assert variants == ["Talvenor"]
