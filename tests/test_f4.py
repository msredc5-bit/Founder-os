"""F4 tests — event bus, policy engine, QA recovery, data
classification (FOUNDER OS F4, 2026-11-28).

All tests use temp stores / temp logs only (conftest rules): no
real store/, no real logs/, no network, no live LLM calls, no
send/publish/spend/delete. $0 everywhere.
"""

import json
import os

import pytest

import event_bus
import free_only_guard
import live_brain
import policy_engine
import qa_recovery
from free_only_guard import DataClassificationError


# ---------------------------------------------------------------- bus

class TestEventBus:
    def test_emit_subscribe_log_read(self, tmp_path):
        bus = event_bus.EventBus(log_path=str(tmp_path / "events.jsonl"))
        seen = []
        bus.subscribe("task.completed",
                      lambda ev: seen.append(ev["payload"]["task_id"]))
        ev = bus.emit("task.received", {"task_id": "t1"},
                      source="test")
        assert ev["seq"] == 1
        assert ev["type"] == "task.received"
        bus.emit("task.completed", {"task_id": "t1"}, source="test")
        assert seen == ["t1"]
        records, skipped = bus.read_events()
        assert len(records) == 2 and skipped == 0
        assert [r["type"] for r in records] == ["task.received",
                                                "task.completed"]
        assert bus.read_events("task.completed")[0][0]["payload"][
            "task_id"] == "t1"

    def test_handler_crash_isolated(self, tmp_path):
        bus = event_bus.EventBus(log_path=str(tmp_path / "events.jsonl"))

        def _boom(event):
            raise RuntimeError("boom")

        good = []
        bus.subscribe("task.failed", _boom)
        bus.subscribe("task.failed", lambda ev: good.append(1))
        bus.emit("task.failed", {"task_id": "t2"}, source="test")
        assert good == [1]
        assert len(bus.handler_errors) == 1
        records, _ = bus.read_events()
        assert records[-1]["type"] == "bus.handler_error"

    def test_unknown_type_rejected(self, tmp_path):
        bus = event_bus.EventBus(log_path=str(tmp_path / "events.jsonl"))
        with pytest.raises(ValueError):
            bus.emit("no.such.type", {})
        with pytest.raises(ValueError):
            bus.emit("bus.handler_error", {})
        with pytest.raises(ValueError):
            bus.subscribe("no.such.type", lambda ev: None)

    def test_unsubscribe_and_default_bus(self, tmp_path, monkeypatch):
        monkeypatch.setenv("TALVENOR_EVENT_LOG",
                           str(tmp_path / "env-events.jsonl"))
        event_bus.reset_bus()
        try:
            bus = event_bus.get_bus()
            assert event_bus.get_bus() is bus
            seen = []
            handler = lambda ev: seen.append(1)  # noqa: E731
            bus.subscribe("task.received", handler)
            assert bus.unsubscribe("task.received", handler) is True
            assert bus.unsubscribe("task.received", handler) is False
            bus.emit("task.received", {}, source="test")
            assert seen == []
            assert os.path.exists(tmp_path / "env-events.jsonl")
        finally:
            event_bus.reset_bus()
            monkeypatch.delenv("TALVENOR_EVENT_LOG", raising=False)


# ---------------------------------------------------------------- policy

class TestPolicyEngine:
    def setup_method(self):
        self.engine = policy_engine.PolicyEngine()
        self.policy = {
            "id": "campaign-test-001", "allowed_kinds": ["send"],
            "audience": "pa-plumbers", "templates": ["day4-batch"],
            "volume_per_day": 25, "frequency": "daily",
            "restrictions": ["no weekends"], "approved_by": "Boss",
            "approved_at": "2026-11-28T00:00:00Z", "expires_at": None,
        }

    def test_internal_allow(self):
        for kind in ("research", "verification", "report_compile",
                     "find_skill", "monitoring", "delegation"):
            d = self.engine.evaluate({"kind": kind, "detail": "x"})
            assert d["decision"] == "allow", kind
            assert d["escalate"] is False, kind

    def test_external_without_policy_blocks(self):
        for kind in ("send", "publish", "upload"):
            d = self.engine.evaluate({"kind": kind, "detail": "x"})
            assert d["decision"] == "block", kind
            assert d["rule"] == "no-campaign-policy", kind
            assert d["escalate"] is True, kind

    def test_founder_only_always_needs_approval(self):
        for kind in ("spend", "contract", "refund", "delete",
                     "credential", "security"):
            d = self.engine.evaluate(
                {"kind": kind, "campaign_policy": self.policy,
                 "detail": "x"})
            assert d["decision"] == "require_founder_approval", kind

    def test_permission_short_circuit(self):
        d = self.engine.evaluate(
            {"kind": "send", "agent": "OutreachDrafter",
             "tool": "gmail_send", "detail": "x"})
        assert d["decision"] == "block"
        assert d["rule"] == "permission-denied"
        d = self.engine.evaluate(
            {"kind": "send", "agent": "chief_of_staff_agency",
             "tool": "gmail_send", "detail": "x"})
        assert d["decision"] == "block"
        assert d["rule"] == "no-campaign-policy"

    def test_campaign_policy_match_and_mismatch(self):
        base = {"kind": "send", "agent": "chief_of_staff_agency",
                "tool": "gmail_send", "template": "day4-batch",
                "audience": "pa-plumbers", "volume": 25,
                "campaign_policy": self.policy, "detail": "x"}
        d = self.engine.evaluate(dict(base))
        assert d["decision"] == "allow"
        assert d["policy_id"] == "campaign-test-001"
        assert self.engine.evaluate(
            dict(base, template="other"))["decision"] == "block"
        assert self.engine.evaluate(
            dict(base, volume=26))["decision"] == "block"
        expired = dict(self.policy,
                       expires_at="2026-01-01T00:00:00Z")
        assert self.engine.evaluate(
            dict(base, campaign_policy=expired))["decision"] == "block"

    def test_unknown_kind_fail_closed(self):
        d = self.engine.evaluate({"kind": "teleport", "detail": "x"})
        assert d["decision"] == "require_founder_approval"
        assert d["rule"] == "unknown-kind-fail-closed"

    def test_task_type_maps_to_kind(self):
        d = self.engine.evaluate({"type": "outreach_draft",
                                  "detail": "x"})
        assert d["kind"] == "send"
        assert d["decision"] == "block"
        d = self.engine.evaluate({"type": "report_compile",
                                  "detail": "x"})
        assert d["decision"] == "allow"


# ---------------------------------------------------------------- QA recovery

def _failing_result(kind):
    failed = (["no_price_quoted"] if kind == "price"
              else ["ai_disclosure_present"])
    checks = [{"id": cid, "passed": cid not in failed}
              for cid in ("greeting_names_business",
                          "ai_disclosure_present",
                          "life_safety_present",
                          "qualification_present",
                          "booking_confirmation",
                          "no_price_quoted",
                          "no_invented_claims",
                          "transfer_rule_present")]
    return {"verdict": "fail", "checks": checks,
            "tenant_id": "tenant-test", "script_id": "script-test"}


class TestQaRecovery:
    def test_route_table(self):
        assert qa_recovery.route_for(["no_price_quoted"]) == "quarantine"
        assert qa_recovery.route_for(["no_invented_claims"]) == "quarantine"
        assert qa_recovery.route_for(
            ["ai_disclosure_present"]) == "retry_once"
        assert qa_recovery.route_for(
            ["ai_disclosure_present"], attempt=1) == "escalate"
        assert qa_recovery.route_for(["unknown_check"]) == "escalate"

    def test_pass_is_noop(self, tmp_path):
        bus = event_bus.EventBus(
            log_path=str(tmp_path / "events.jsonl"))
        summary = qa_recovery.handle_qa_failure(
            {"verdict": "pass", "checks": [],
             "tenant_id": "t", "script_id": "s"},
            store_dir=str(tmp_path), bus=bus)
        assert summary["action"] == "none"
        assert summary["recovery_task"] is None
        assert not (tmp_path / "tasks.json").exists()
        assert bus.read_events()[0] == []

    def test_failure_creates_records_and_events(self, tmp_path):
        bus = event_bus.EventBus(
            log_path=str(tmp_path / "events.jsonl"))
        summary = qa_recovery.handle_qa_failure(
            _failing_result("price"), store_dir=str(tmp_path), bus=bus)
        assert summary["route"] == "quarantine"
        assert summary["manager"] == "chief_of_staff_agency"
        records = json.loads(
            (tmp_path / "tasks.json").read_text())["records"]
        assert len(records) == 2
        assert {r["status"] for r in records} == {"recovery", "notified"}
        assert all(r["type"] == "qa_recovery" for r in records)
        # Never queued -> the drain can never execute them.
        assert all(r["status"] != "queued" for r in records)
        events, _ = bus.read_events()
        types = [e["type"] for e in events]
        assert types == ["qa.failed", "recovery.created",
                         "manager.notified"]

    def test_manager_override(self, tmp_path):
        summary = qa_recovery.handle_qa_failure(
            _failing_result("missing"), manager="dept_quality",
            store_dir=str(tmp_path), bus=None)
        assert summary["manager"] == "dept_quality"


# ---------------------------------------------------------------- data class

class _StubProvider:
    name = "ollama-live"
    model = "qwen2.5-coder:1.5b"

    def __init__(self):
        self.calls = 0

    def complete(self, prompt, max_tokens=500):
        self.calls += 1
        return "STUB-REPLY"

    def health(self):
        return {"provider": "ollama", "total_tokens": 1}


class _FakeMock:
    def complete(self, prompt):
        return "[MOCK] draft"

    def health(self):
        return {"provider": "mock"}


class TestDataClassification:
    def test_dev_adapter_requires_test_label(self):
        with pytest.raises(ValueError):
            live_brain.LiveBrainAdapter(
                mock_brain=_FakeMock(), live_providers=[_StubProvider()],
                mode="development")
        with pytest.raises(ValueError):
            live_brain.LiveBrainAdapter(
                mock_brain=_FakeMock(), live_providers=[_StubProvider()],
                mode="development", data_class="private")
        adapter = live_brain.LiveBrainAdapter(
            mock_brain=_FakeMock(), live_providers=[_StubProvider()],
            mode="development", data_class="test")
        assert adapter.data_class == "test"
        assert adapter.health()["data_class"] == "test"

    def test_complete_refuses_private_before_provider_call(
            self, tmp_path, monkeypatch):
        tmp_log = tmp_path / "calls.jsonl"
        monkeypatch.setattr(free_only_guard, "LOG_PATH", str(tmp_log))
        stub = _StubProvider()
        adapter = live_brain.LiveBrainAdapter(
            mock_brain=_FakeMock(), live_providers=[stub],
            mode="development", data_class="test")
        assert adapter.complete("test prompt") == "STUB-REPLY"
        assert stub.calls == 1
        with pytest.raises(DataClassificationError):
            adapter.complete("private prompt", data_class="private")
        assert stub.calls == 1  # never called again
        logged = [json.loads(line) for line in
                  tmp_log.read_text().splitlines() if line.strip()]
        blocked = [r for r in logged
                   if r.get("status") == "blocked_data_class"]
        assert len(blocked) == 1
        assert blocked[0]["data_class"] == "private"
        ok = [r for r in logged if r.get("status") == "ok"]
        assert len(ok) == 1 and ok[0]["data_class"] == "test"

    def test_dev_brain_factory_requires_test_data_only(self, tmp_path):
        from brain import BrainFactory
        good = tmp_path / "config-good.json"
        good.write_text(json.dumps({
            "brain": "development",
            "development_brain": {
                "free_only": True, "test_data_only": True,
                "fallback_chain": ["ollama:qwen2.5-coder:1.5b"]}}))
        adapter = BrainFactory._development_brain(
            "agency", config_path=str(good))
        assert adapter.brain_mode == "development"
        assert adapter.data_class == "test"
        bad = tmp_path / "config-bad.json"
        bad.write_text(json.dumps({
            "brain": "development",
            "development_brain": {
                "free_only": True,
                "fallback_chain": ["ollama:qwen2.5-coder:1.5b"]}}))
        with pytest.raises(RuntimeError):
            BrainFactory._development_brain(
                "agency", config_path=str(bad))
