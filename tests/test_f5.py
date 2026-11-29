"""F5 tests — department managers wired into the F4 event bus,
policy engine, and QA recovery (FOUNDER OS F5, 2026-11-28).

All tests use temp stores / temp logs only (conftest rules): no
real store/, no real logs/, no network, no live LLM calls, no
send/publish/send/delete. $0 everywhere.
"""

import importlib.util
import json
import os

import pytest

import event_bus
import manager_wiring
import permissions


def _load_manager(dept, fname):
    path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..",
        "01-Agency-Department", "departments", dept, "manager", fname)
    spec = importlib.util.spec_from_file_location(
        "f5_test_" + fname[:-3], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _set_temp_log(monkeypatch, tmp_path):
    monkeypatch.setenv("TALVENOR_EVENT_LOG",
                       str(tmp_path / "events.jsonl"))
    event_bus.reset_bus()


MANAGERS = [
    ("01-sales-growth", "chief_growth_agent.py", "ChiefGrowthAgent",
     "dept_sales"),
    ("02-marketing", "marketing_director_agent.py",
     "MarketingDirectorAgent", "dept_marketing"),
    ("03-ai-engineering", "cto_ai_engineering_agent.py",
     "CTOAIEngineeringAgent", "dept_engineering"),
    ("04-client-operations", "coo_client_operations_agent.py",
     "COOClientOperationsAgent", "dept_operations"),
    ("05-research-strategy", "chief_strategy_agent.py",
     "ChiefStrategyAgent", "dept_strategy"),
    ("06-finance-admin", "cfo_finance_agent.py", "CFOFinanceAgent",
     "dept_finance"),
    ("07-quality-security", "chief_quality_security_agent.py",
     "ChiefQualitySecurityAgent", "dept_quality"),
    ("08-product-innovation", "chief_innovation_agent.py",
     "ChiefInnovationAgent", "dept_innovation"),
]


# ---------------------------------------------------------------- wiring

class TestManagerWiring:
    def test_manager_keys_match_permissions(self):
        assert set(manager_wiring.MANAGER_KEYS) == {
            m[0] for m in MANAGERS}
        for _dept, _fn, _cls, key in MANAGERS:
            assert key in permissions.AGENT_TOOLS
            assert manager_wiring.manager_key_for(_dept) == key
        assert manager_wiring.manager_key_for("no-such-dept") is None

    def test_evaluate_policy_decisions(self):
        allow = manager_wiring.evaluate_policy("dept_sales", None, "t")
        assert allow["decision"] == "allow"
        assert allow["rule"] == "internal-autonomous"
        block = manager_wiring.evaluate_policy("dept_sales", "send",
                                               "t")
        assert block["decision"] == "block"
        assert block["rule"] == "no-campaign-policy"
        assert block["escalate"] is True
        founder = manager_wiring.evaluate_policy("dept_finance",
                                                 "spend", "t")
        assert founder["decision"] == "require_founder_approval"
        unknown = manager_wiring.evaluate_policy("dept_sales",
                                                 "archive", "t")
        assert unknown["decision"] == "require_founder_approval"
        policy = {
            "id": "test-policy-1", "allowed_kinds": ["send"],
            "audience": "test-audience", "templates": ["test-template"],
            "volume_per_day": 10, "frequency": "daily",
            "restrictions": "none", "approved_by": "test",
            "approved_at": "2026-11-28T00:00:00+00:00",
        }
        allowed = manager_wiring.evaluate_policy("dept_sales", "send",
                                                 "t", policy)
        assert allowed["decision"] == "allow"
        assert allowed["rule"] == "inside-campaign-policy"

    def test_emit_event_round_trip(self, tmp_path, monkeypatch):
        _set_temp_log(monkeypatch, tmp_path)
        assert manager_wiring.emit_event(
            "task.received", {"task_id": "t1"},
            source="test") is True
        records, skipped = event_bus.get_bus().read_events()
        assert skipped == 0 and len(records) == 1
        assert records[0]["type"] == "task.received"
        assert records[0]["source"] == "test"

    def test_emit_event_never_raises_on_broken_log(
            self, tmp_path, monkeypatch):
        # A log path inside a file (not a directory) cannot be
        # written. The F4 bus swallows log-write failures by design
        # (emit never raises) — so emit_event still returns True
        # (accepted + dispatched) and never raises; nothing is
        # persisted to the log.
        bad = tmp_path / "not-a-dir"
        bad.write_text("x", encoding="utf-8")
        monkeypatch.setenv("TALVENOR_EVENT_LOG",
                           str(bad / "events.jsonl"))
        event_bus.reset_bus()
        assert manager_wiring.emit_event("task.received", {},
                                         source="test") is True
        assert not (bad / "events.jsonl").exists()

    def test_review_qa_notifications_routes(self, tmp_path):
        store = tmp_path / "store"
        store.mkdir()
        seed = {"schema": "tasks-v1", "records": [
            {"id": "qa1", "status": "notified", "type": "qa_recovery",
             "manager": "dept_quality",
             "failed_checks": ["no_price_quoted"]},
            {"id": "qa2", "status": "notified", "type": "qa_recovery",
             "manager": "dept_quality",
             "failed_checks": ["booking_confirmation"]},
            {"id": "qa3", "status": "notified", "type": "qa_recovery",
             "manager": "dept_quality",
             "failed_checks": ["totally_unknown_check"]},
            {"id": "qa4", "status": "notified", "type": "qa_recovery",
             "manager": "dept_sales",
             "failed_checks": ["no_price_quoted"]},
            {"id": "qa5", "status": "done", "type": "qa_recovery",
             "manager": "dept_quality",
             "failed_checks": ["no_price_quoted"]},
        ]}
        (store / "tasks.json").write_text(json.dumps(seed),
                                          encoding="utf-8")
        before = (store / "tasks.json").read_text(encoding="utf-8")
        review = manager_wiring.review_qa_notifications(
            "dept_quality", store_dir=str(store))
        assert review["manager"] == "dept_quality"
        assert {r["id"] for r in review["pending"]} == {
            "qa1", "qa2", "qa3"}
        assert review["routes"] == {
            "qa1": "quarantine", "qa2": "retry_once",
            "qa3": "escalate"}
        sales = manager_wiring.review_qa_notifications(
            "dept_sales", store_dir=str(store))
        assert {r["id"] for r in sales["pending"]} == {"qa4"}
        empty = manager_wiring.review_qa_notifications(
            "dept_finance", store_dir=str(store))
        assert empty["pending"] == [] and empty["routes"] == {}
        after = (store / "tasks.json").read_text(encoding="utf-8")
        assert before == after  # review is read-only

    def test_compile_manager_report(self, tmp_path):
        rep = manager_wiring.compile_manager_report(
            "01-sales-growth", store_dir=str(tmp_path), tasks=[],
            runs=[])
        assert isinstance(rep, dict) and "error" not in rep
        bad = manager_wiring.compile_manager_report(
            "no-such-department")
        assert "error" in bad


# ---------------------------------------------------------------- wrapper

class TestManagerWrapper:
    def test_run_overview_policy_allow_and_events(
            self, tmp_path, monkeypatch):
        _set_temp_log(monkeypatch, tmp_path)
        mod = _load_manager("01-sales-growth", "chief_growth_agent.py")
        mgr = mod.ChiefGrowthAgent()
        result = mgr.run({"title": "t"},
                         approvals_path=str(tmp_path / "approvals.json"))
        assert result["status"] == "draft-ready"
        assert result["mock_brain"] is True
        assert result["draft_only"] is True
        assert result["policy"]["decision"] == "allow"
        assert result["policy"]["rule"] == "internal-autonomous"
        records, skipped = event_bus.get_bus().read_events()
        assert skipped == 0
        types = [r["type"] for r in records]
        assert types == ["task.received", "task.completed"]
        assert all(r["source"] == "ChiefGrowthAgent" for r in records)
        assert records[0]["payload"]["manager"] == "dept_sales"

    def test_run_unknown_task_policy_and_failed_event(
            self, tmp_path, monkeypatch):
        _set_temp_log(monkeypatch, tmp_path)
        mod = _load_manager("02-marketing",
                            "marketing_director_agent.py")
        mgr = mod.MarketingDirectorAgent()
        result = mgr.run({"title": "t", "task_kind": "no-such-kind"},
                         approvals_path=str(tmp_path / "approvals.json"))
        assert result["status"] == "unknown-task"
        assert result["policy"]["decision"] == "allow"
        records, _ = event_bus.get_bus().read_events()
        assert [r["type"] for r in records] == ["task.received",
                                                "task.failed"]

    def test_run_gated_send_pending_approval_and_blocked_event(
            self, tmp_path, monkeypatch):
        _set_temp_log(monkeypatch, tmp_path)
        mod = _load_manager("01-sales-growth", "chief_growth_agent.py")
        mgr = mod.ChiefGrowthAgent()
        result = mgr.run({"title": "t", "gated_action": "send"},
                         approvals_path=str(tmp_path / "approvals.json"))
        assert result["status"] == "pending-approval"
        assert result["policy"]["decision"] == "block"
        assert result["policy"]["rule"] == "no-campaign-policy"
        records, _ = event_bus.get_bus().read_events()
        assert [r["type"] for r in records] == [
            "task.received", "policy.blocked", "approval.requested"]

    def test_run_gated_spend_escalated_event(
            self, tmp_path, monkeypatch):
        _set_temp_log(monkeypatch, tmp_path)
        mod = _load_manager("06-finance-admin", "cfo_finance_agent.py")
        mgr = mod.CFOFinanceAgent()
        result = mgr.run({"title": "t", "gated_action": "spend"},
                         approvals_path=str(tmp_path / "approvals.json"))
        assert result["status"] == "pending-approval"
        assert result["policy"]["decision"] == "require_founder_approval"
        records, _ = event_bus.get_bus().read_events()
        assert [r["type"] for r in records] == [
            "task.received", "policy.escalated", "approval.requested"]

    def test_run_never_raises_without_wiring(
            self, tmp_path, monkeypatch):
        _set_temp_log(monkeypatch, tmp_path)
        mod = _load_manager("01-sales-growth", "chief_growth_agent.py")
        mgr = mod.ChiefGrowthAgent()
        monkeypatch.setattr(mgr, "_wiring",
                            lambda: (_ for _ in ()).throw(
                                RuntimeError("no wiring")))
        result = mgr.run({"title": "t"},
                         approvals_path=str(tmp_path / "approvals.json"))
        assert result["status"] == "draft-ready"
        assert result["policy"]["decision"] == "require_founder_approval"
        assert result["policy"]["rule"] == (
            "wiring-unavailable-fail-closed")

    def test_review_and_report_methods(self, tmp_path, monkeypatch):
        _set_temp_log(monkeypatch, tmp_path)
        mod = _load_manager("07-quality-security",
                            "chief_quality_security_agent.py")
        mgr = mod.ChiefQualitySecurityAgent()
        review = mgr.review_qa_notifications(store_dir=str(tmp_path))
        assert review["manager"] == "dept_quality"
        assert review["pending"] == []
        rep = mgr.compile_report(store_dir=str(tmp_path), tasks=[],
                                 runs=[])
        assert isinstance(rep, dict) and "error" not in rep


# ---------------------------------------------------------------- all eight

class TestAllManagersExposeF5:
    @pytest.mark.parametrize("dept,fname,cls,key", MANAGERS)
    def test_manager_f5_surface(self, dept, fname, cls, key,
                                tmp_path, monkeypatch):
        _set_temp_log(monkeypatch, tmp_path)
        mod = _load_manager(dept, fname)
        klass = getattr(mod, cls)
        assert klass.manager_key == key
        assert callable(getattr(klass, "run", None))
        assert callable(getattr(klass, "_run_draft", None))
        assert callable(getattr(klass, "review_qa_notifications",
                                None))
        assert callable(getattr(klass, "compile_report", None))
        mgr = klass()
        result = mgr.run({"title": "t"},
                         approvals_path=str(tmp_path / "approvals.json"))
        assert result["status"] == "draft-ready"
        assert result["policy"]["decision"] == "allow"
        records, _ = event_bus.get_bus().read_events()
        assert [r["type"] for r in records] == ["task.received",
                                                "task.completed"]
        assert records[0]["payload"]["manager"] == key
