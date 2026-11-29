"""F6 tests — the sandbox: a safe, isolated execution environment
for the bounded runtime (FOUNDER OS F6, 2026-11-28).

All tests use temp stores / temp logs only (conftest rules): no
real store/, no real logs/, no network, no live LLM calls, no
send/publish/spend/delete. $0 everywhere.
"""

import ast
import json
import os

import pytest

import event_bus
import manager_wiring
import sandbox


def _real_log_lines():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "logs", "events.jsonl")
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as fh:
        return sum(1 for line in fh if line.strip())


# ---------------------------------------------------------------- creation

class TestSandboxCreation:
    def test_creates_temp_store_with_real_shapes(self):
        with sandbox.Sandbox(label="t") as sb:
            tasks = json.load(open(os.path.join(sb.store_dir,
                                                "tasks.json"),
                                   encoding="utf-8"))
            appr = json.load(open(os.path.join(sb.store_dir,
                                               "approvals.json"),
                                  encoding="utf-8"))
            assert tasks == {"schema": "tasks-v1", "records": []}
            assert appr["schema"] == "approvals-v1"
            assert appr["records"] == []
            assert os.path.exists(sb.log_path) is False  # created on emit

    def test_temp_store_is_not_real_store(self):
        with sandbox.Sandbox(label="t") as sb:
            assert os.path.realpath(sb.store_dir) != os.path.realpath(
                sandbox.REAL_STORE_DIR)
            assert sb.log_path != os.path.join(
                os.path.dirname(os.path.abspath(__file__)), "..",
                "logs", "events.jsonl")

    def test_real_store_unchanged_after_exit(self):
        before = sandbox._snapshot_protected()
        with sandbox.Sandbox(label="t"):
            pass
        assert sandbox._snapshot_protected() == before

    def test_nested_sandbox_refused(self):
        with sandbox.Sandbox(label="outer"):
            with pytest.raises(ValueError, match="already active"):
                sandbox.Sandbox(label="inner")


# ---------------------------------------------------------------- managers

class TestSandboxManager:
    def test_manager_task_internal_allow_and_temp_events(self):
        real_before = _real_log_lines()
        with sandbox.Sandbox(label="t") as sb:
            result = sb.run_manager_task(
                "dept_sales",
                {"title": "t", "task_kind": "prospect_research"})
            rep = sb.report()
        assert result["status"] == "draft-ready"
        assert result["policy"]["decision"] == "allow"
        assert result["policy"]["rule"] == "internal-autonomous"
        assert [e["type"] for e in rep["events"]] == [
            "task.received", "task.completed"]
        assert rep["event_log_lines"] == 2
        assert _real_log_lines() == real_before
        assert rep["real_store_unchanged"]

    def test_manager_task_gated_send_blocked_temp_approvals_only(self):
        real_appr = open(os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "store",
            "approvals.json"), "rb").read()
        with sandbox.Sandbox(label="t") as sb:
            result = sb.run_manager_task(
                "dept_sales",
                {"title": "t", "gated_action": "send"})
            rep = sb.report()
            temp_appr = json.load(open(os.path.join(
                sb.store_dir, "approvals.json"), encoding="utf-8"))
        assert result["status"] == "pending-approval"
        assert result["policy"]["decision"] == "block"
        assert result["policy"]["rule"] == "no-campaign-policy"
        assert [e["type"] for e in rep["events"]] == [
            "task.received", "policy.blocked", "approval.requested"]
        assert len(temp_appr["records"]) == 1
        assert open(os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "store",
            "approvals.json"), "rb").read() == real_appr

    def test_manager_task_gated_spend_escalated(self):
        with sandbox.Sandbox(label="t") as sb:
            result = sb.run_manager_task(
                "dept_finance",
                {"title": "t", "gated_action": "spend"})
            rep = sb.report()
        assert result["status"] == "pending-approval"
        assert result["policy"]["decision"] == "require_founder_approval"
        assert [e["type"] for e in rep["events"]] == [
            "task.received", "policy.escalated", "approval.requested"]

    def test_unknown_manager_key_raises(self):
        with sandbox.Sandbox(label="t") as sb:
            with pytest.raises(ValueError, match="unknown manager key"):
                sb.run_manager_task("dept_nope", {"title": "t"})


# ---------------------------------------------------------------- policy

class TestSandboxPolicy:
    def test_evaluate_send_blocked(self):
        with sandbox.Sandbox(label="t") as sb:
            d = sb.evaluate({"kind": "send", "detail": "t",
                             "agent": "dept_sales"})
        assert d["decision"] == "block"
        assert d["rule"] == "no-campaign-policy"

    def test_evaluate_spend_founder_only(self):
        with sandbox.Sandbox(label="t") as sb:
            d = sb.evaluate({"kind": "spend", "detail": "t",
                             "agent": "dept_finance"})
        assert d["decision"] == "require_founder_approval"

    def test_evaluate_internal_allow(self):
        with sandbox.Sandbox(label="t") as sb:
            d = sb.evaluate({"kind": "delegation", "detail": "t",
                             "agent": "dept_sales"})
        assert d["decision"] == "allow"


# ---------------------------------------------------------------- QA

class TestSandboxQA:
    def _failure(self, checks):
        return {"tenant_id": "TEST", "script_id": "TEST-script",
                "failed_checks": checks, "route": "retry_once"}

    def test_notify_qa_temp_store_only(self):
        real_tasks = open(os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "store",
            "tasks.json"), "rb").read()
        with sandbox.Sandbox(label="t") as sb:
            rec = sb.notify_qa("dept_quality",
                               self._failure(["greeting_names_business"]))
            temp = json.load(open(os.path.join(sb.store_dir, "tasks.json"),
                                  encoding="utf-8"))
        assert rec["status"] == "notified"
        assert rec["type"] == "qa_recovery"
        assert len(temp["records"]) == 1
        assert temp["records"][0]["manager"] == "dept_quality"
        assert open(os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "store",
            "tasks.json"), "rb").read() == real_tasks

    def test_review_qa_routes_retry_once_and_read_only(self):
        with sandbox.Sandbox(label="t") as sb:
            sb.notify_qa("dept_quality",
                         self._failure(["greeting_names_business"]))
            before = open(os.path.join(sb.store_dir, "tasks.json"),
                          "rb").read()
            review = sb.review_qa("dept_quality")
            after = open(os.path.join(sb.store_dir, "tasks.json"),
                         "rb").read()
        assert len(review["pending"]) == 1
        assert list(review["routes"].values()) == ["retry_once"]
        assert before == after

    def test_review_qa_quarantine_for_unsafe(self):
        with sandbox.Sandbox(label="t") as sb:
            sb.notify_qa("dept_quality",
                         self._failure(["no_price_quoted"]))
            review = sb.review_qa("dept_quality")
        assert list(review["routes"].values()) == ["quarantine"]


# ---------------------------------------------------------------- cleanup

class TestSandboxCleanup:
    def test_temp_dir_removed_after_exit(self):
        with sandbox.Sandbox(label="t") as sb:
            root = os.path.dirname(sb.store_dir)
        assert not os.path.exists(root)

    def test_env_var_restored_after_exit(self):
        before = os.environ.get("TALVENOR_EVENT_LOG")
        with sandbox.Sandbox(label="t"):
            assert os.environ["TALVENOR_EVENT_LOG"].endswith(
                "events.jsonl")
        assert os.environ.get("TALVENOR_EVENT_LOG") == before

    def test_bus_points_at_real_log_after_exit(self):
        with sandbox.Sandbox(label="t"):
            pass
        event_bus.reset_bus()
        bus = event_bus.get_bus()
        assert bus.log_path == os.path.normpath(os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "logs",
            "events.jsonl"))


# ---------------------------------------------------------------- robustness

class TestSandboxRobustness:
    def test_exception_propagates_after_cleanup(self):
        before = sandbox._snapshot_protected()

        def _boom(sb):
            sb.run_manager_task("dept_sales", {"title": "t"})
            raise RuntimeError("workflow boom")

        with pytest.raises(RuntimeError, match="workflow boom"):
            with sandbox.Sandbox(label="t") as sb:
                root = os.path.dirname(sb.store_dir)
                sb.run_callable(_boom)
        assert not os.path.exists(root)
        assert sandbox._snapshot_protected() == before
        assert sb.report()["error"] == "RuntimeError: workflow boom"

    def test_run_in_sandbox_returns_result_and_report(self):
        def _work(sb):
            return sb.run_manager_task(
                "dept_sales", {"title": "t",
                               "task_kind": "prospect_research"})

        result, rep = sandbox.run_in_sandbox(_work, label="t")
        assert result["status"] == "draft-ready"
        assert rep["real_store_unchanged"] is True
        assert rep["cleaned_up"] is True
        assert rep["error"] is None
        assert len(rep["events"]) == 2

    def test_sandbox_has_no_execution_path(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "00-CEO-Core", "sandbox.py")
        src = open(path, encoding="utf-8").read()
        tree = ast.parse(src)
        bad = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                name = ""
                if isinstance(fn, ast.Name):
                    name = fn.id
                elif isinstance(fn, ast.Attribute):
                    name = fn.attr
                if name in ("send", "publish", "spend", "delete",
                            "subprocess", "urlopen", "Popen", "system"):
                    bad.append(f"call {name}")
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] in ("live_tools",
                                                 "tool_calling"):
                        bad.append(f"import {a.name}")
            if isinstance(node, ast.ImportFrom):
                if (node.module or "").split(".")[0] in (
                        "live_tools", "tool_calling"):
                    bad.append(f"import from {node.module}")
        for word in ("gmail_send", "n8n_trigger"):
            if word in src:
                bad.append(f"mentions {word}")
        assert not bad, "; ".join(bad)
