#!/usr/bin/env python3
"""check_managers.py — FOUNDER OS F5 self-check for the 8 department managers.

What it checks (TEMP log + TEMP store only — the real logs/events.jsonl
and store/ are never touched; TALVENOR_EVENT_LOG points at a temp log
for this process and its subprocesses):
  1. manager_wiring.py imports; MANAGER_KEYS has the 8 departments,
     each matching the AGENT_TOOLS key in permissions.py.
  2. All 8 manager files import standalone (python3 -I) + class attrs
     correct (task_kind / gate / department / role / manager_key) +
     have run / _run_draft / review_qa_notifications / compile_report.
  3. Policy decisions via the wiring: internal (no gated action) ->
     allow; gated "send" -> block (no-campaign-policy); gated
     "spend" -> require_founder_approval; unknown gated action ->
     require_founder_approval; a matching campaign policy allows "send".
  4. Event emission: a manager run (overview, temp log) emits
     task.received + task.completed; unknown task_kind emits
     task.failed; gated "send" emits approval.requested +
     policy.blocked and returns pending-approval.
  5. The policy decision rides on the manager result ("policy" key)
     and the Chief-visible status is unchanged (draft-ready /
     pending-approval / unknown-task as before).
  6. QA review: a seeded "notified" record for dept_quality is
     returned with the right route (quarantine for an unsafe check,
     retry_once for a missing-element check, escalate for an unknown
     check); another manager's review is empty; the store is not
     mutated by the review.
  7. Report: every manager's compile_report returns a dict with no
     "error" (8 departments).
  8. Chief flow unchanged: run_office.py routes dept_sales
     (prospect_research, TEMP store) -> draft-ready, mock_brain,
     draft_only, worker ChiefGrowthAgent.
  9. manager_wiring has no execution path: no send/publish/spend/
     delete call, no subprocess/urlopen, no import of live_tools or
     tool_calling (static check).
 10. Earlier checks still PASS: check_departments 21/21,
     check_event_bus 8/8, check_policy_engine 8/8, check_qa_recovery
     8/8 (run as subprocesses, totals parsed).

Stdlib only. Run: python3 scripts/check_managers.py
"""

import ast
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
DEPARTMENTS_DIR = os.path.join(BASE, "01-Agency-Department",
                               "departments")
WIRING_PY = os.path.join(DEPARTMENTS_DIR, "manager_wiring.py")
RUN_OFFICE_PY = os.path.join(BASE, "scripts", "run_office.py")

sys.path.insert(0, CEO_CORE_DIR)
sys.path.insert(0, DEPARTMENTS_DIR)

CHECKS = []

# (department folder, manager file, class, task_kind, manager key,
#  chief task type, valid department task_kind for smoke test)
MANAGERS = [
    ("01-sales-growth", "chief_growth_agent.py", "ChiefGrowthAgent",
     "manage_sales_growth", "dept_sales", "dept_sales",
     "prospect_research"),
    ("02-marketing", "marketing_director_agent.py",
     "MarketingDirectorAgent", "manage_marketing", "dept_marketing",
     "dept_marketing", "content_plan"),
    ("03-ai-engineering", "cto_ai_engineering_agent.py",
     "CTOAIEngineeringAgent", "manage_ai_engineering",
     "dept_engineering", "dept_engineering", "receptionist_build"),
    ("04-client-operations", "coo_client_operations_agent.py",
     "COOClientOperationsAgent", "manage_client_operations",
     "dept_operations", "dept_operations", "client_intake"),
    ("05-research-strategy", "chief_strategy_agent.py",
     "ChiefStrategyAgent", "manage_research_strategy", "dept_strategy",
     "dept_strategy", "competitor_research"),
    ("06-finance-admin", "cfo_finance_agent.py", "CFOFinanceAgent",
     "manage_finance_admin", "dept_finance", "dept_finance",
     "billing_invoice"),
    ("07-quality-security", "chief_quality_security_agent.py",
     "ChiefQualitySecurityAgent", "manage_quality_security",
     "dept_quality", "dept_quality", "voice_quality_testing"),
    ("08-product-innovation", "chief_innovation_agent.py",
     "ChiefInnovationAgent", "manage_product_innovation",
     "dept_innovation", "dept_innovation", "new_ai_product_research"),
]

# A minimal valid campaign policy (all CAMPAIGN_POLICY_FIELDS).
TEST_POLICY = {
    "id": "test-policy-1",
    "allowed_kinds": ["send"],
    "audience": "test-audience",
    "templates": ["test-template"],
    "volume_per_day": 10,
    "frequency": "daily",
    "restrictions": "none",
    "approved_by": "test",
    "approved_at": "2026-11-28T00:00:00+00:00",
}


def check(name, ok, detail=""):
    CHECKS.append(bool(ok))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
    return ok


def _load_manager_file(path):
    spec = importlib.util.spec_from_file_location(
        "f5_mgr_" + os.path.splitext(os.path.basename(path))[0], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _parse_total(text):
    """Last 'N/M checks passed' (or 'N/M PASS') line in check output."""
    found = re.findall(r"(\d+)\s*/\s*(\d+)\s*(?:checks passed|PASS)",
                       text or "")
    if not found:
        return None
    return tuple(int(x) for x in found[-1])


def main():
    tmp_dir = tempfile.mkdtemp()
    tmp_log = os.path.join(tmp_dir, "events.jsonl")
    tmp_store = os.path.join(tmp_dir, "store")
    os.makedirs(tmp_store, exist_ok=True)
    tmp_approvals = os.path.join(tmp_dir, "approvals.json")
    os.environ["TALVENOR_EVENT_LOG"] = tmp_log

    import event_bus  # noqa: E402 — env var must be set first
    import manager_wiring  # noqa: E402
    import permissions  # noqa: E402
    event_bus.reset_bus()

    # 1. manager_wiring imports; MANAGER_KEYS matches permissions.py.
    try:
        keys = manager_wiring.MANAGER_KEYS
        table_keys = permissions.AGENT_TOOLS
        bad = []
        if set(keys) != {m[0] for m in MANAGERS}:
            bad.append(f"keys={sorted(keys)}")
        for dept, _fn, _cls, _kind, mkey, _tt, _vk in MANAGERS:
            if keys.get(dept) != mkey:
                bad.append(f"{dept}: {keys.get(dept)} != {mkey}")
            if mkey not in table_keys:
                bad.append(f"{mkey} not in AGENT_TOOLS")
            if manager_wiring.manager_key_for(dept) != mkey:
                bad.append(f"manager_key_for({dept}) wrong")
        if manager_wiring.manager_key_for("no-such-dept") is not None:
            bad.append("manager_key_for(unknown) should be None")
        check("manager_wiring MANAGER_KEYS match AGENT_TOOLS (8/8)",
              not bad, "; ".join(bad) if bad else "8/8")
    except Exception as e:  # noqa: BLE001
        check("manager_wiring MANAGER_KEYS match AGENT_TOOLS (8/8)",
              False, str(e))

    # 2. All 8 managers import standalone + attrs + F5 methods.
    try:
        code_lines = ["import importlib.util, sys"]
        payload = []
        for dept, fname, cls, kind, mkey, _tt, _vk in MANAGERS:
            path = os.path.join(DEPARTMENTS_DIR, dept, "manager", fname)
            payload.append((path, cls, kind, dept, mkey))
        code_lines.append(f"MANAGERS = {payload!r}")
        code_lines.append("out = []")
        code_lines.append("for path, cls, kind, dept, mkey in MANAGERS:")
        code_lines.append(
            "    spec = importlib.util.spec_from_file_location('m_' + cls, path)")
        code_lines.append("    mod = importlib.util.module_from_spec(spec)")
        code_lines.append("    spec.loader.exec_module(mod)")
        code_lines.append("    c = getattr(mod, cls)")
        code_lines.append("    assert c.task_kind == kind, (cls, c.task_kind)")
        code_lines.append("    assert c.gate == 'ok', (cls, c.gate)")
        code_lines.append("    assert c.department == dept, (cls, c.department)")
        code_lines.append("    assert c.manager_key == mkey, (cls, c.manager_key)")
        code_lines.append("    assert isinstance(c.role, str) and c.role")
        code_lines.append("    assert callable(getattr(c, 'run', None))")
        code_lines.append("    assert callable(getattr(c, '_run_draft', None))")
        code_lines.append(
            "    assert callable(getattr(c, 'review_qa_notifications', None))")
        code_lines.append(
            "    assert callable(getattr(c, 'compile_report', None))")
        code_lines.append("    out.append(cls)")
        code_lines.append("print('MANAGERS_OK ' + ','.join(out))")
        proc = subprocess.run(
            [sys.executable, "-I", "-c", "\n".join(code_lines)],
            capture_output=True, text=True, timeout=120, cwd=BASE)
        ok = proc.returncode == 0 and "MANAGERS_OK" in proc.stdout
        detail = (proc.stdout + proc.stderr).strip()[-300:]
        check("8 managers import standalone + attrs + F5 methods",
              ok, f"{len(MANAGERS)} managers; " + detail)
    except Exception as e:  # noqa: BLE001
        check("8 managers import standalone + attrs + F5 methods",
              False, str(e))

    # 3. Policy decisions via the wiring.
    try:
        p_allow = manager_wiring.evaluate_policy(
            "dept_sales", None, "t")
        p_block = manager_wiring.evaluate_policy(
            "dept_sales", "send", "t")
        p_founder = manager_wiring.evaluate_policy(
            "dept_finance", "spend", "t")
        p_unknown = manager_wiring.evaluate_policy(
            "dept_sales", "archive", "t")
        p_policy = manager_wiring.evaluate_policy(
            "dept_sales", "send", "t", TEST_POLICY)
        ok = (p_allow["decision"] == "allow"
              and p_allow["rule"] == "internal-autonomous"
              and p_block["decision"] == "block"
              and p_block["rule"] == "no-campaign-policy"
              and p_block["escalate"] is True
              and p_founder["decision"] == "require_founder_approval"
              and p_unknown["decision"] == "require_founder_approval"
              and p_policy["decision"] == "allow"
              and p_policy["rule"] == "inside-campaign-policy")
        check("policy decisions: allow/block/founder-only/policy-allow",
              ok, f"allow={p_allow['decision']}, "
              f"send={p_block['decision']}, "
              f"spend={p_founder['decision']}, "
              f"unknown={p_unknown['decision']}, "
              f"policy-send={p_policy['decision']}")
    except Exception as e:  # noqa: BLE001
        check("policy decisions: allow/block/founder-only/policy-allow",
              False, str(e))

    # 4 + 5. Event emission + policy key + unchanged statuses.
    try:
        sales_path = os.path.join(DEPARTMENTS_DIR, "01-sales-growth",
                                  "manager", "chief_growth_agent.py")
        mod = _load_manager_file(sales_path)
        mgr = mod.ChiefGrowthAgent()
        event_bus.reset_bus()
        overview = mgr.run({"title": "F5 smoke overview"},
                           approvals_path=tmp_approvals)
        unknown = mgr.run({"title": "F5 smoke unknown",
                           "task_kind": "no-such-kind"},
                          approvals_path=tmp_approvals)
        gated = mgr.run({"title": "F5 smoke gated",
                         "gated_action": "send"},
                        approvals_path=tmp_approvals)
        records, skipped = event_bus.get_bus().read_events()
        types = [r["type"] for r in records]
        sources = {r["source"] for r in records}
        ok_events = (types.count("task.received") == 3
                     and types.count("task.completed") == 1
                     and types.count("task.failed") == 1
                     and types.count("approval.requested") == 1
                     and types.count("policy.blocked") == 1
                     and skipped == 0
                     and "ChiefGrowthAgent" in sources)
        ok_status = (overview.get("status") == "draft-ready"
                     and overview.get("mock_brain") is True
                     and overview.get("draft_only") is True
                     and overview.get("policy", {}).get("decision")
                     == "allow"
                     and unknown.get("status") == "unknown-task"
                     and unknown.get("policy", {}).get("decision")
                     == "allow"
                     and gated.get("status") == "pending-approval"
                     and gated.get("policy", {}).get("decision")
                     == "block"
                     and gated.get("policy", {}).get("rule")
                     == "no-campaign-policy")
        check("manager run emits task/policy/approval events",
              ok_events, f"types={types}")
        check("policy key on results; statuses unchanged",
              ok_status,
              f"overview={overview.get('status')}/"
              f"{overview.get('policy', {}).get('decision')}, "
              f"unknown={unknown.get('status')}, "
              f"gated={gated.get('status')}/"
              f"{gated.get('policy', {}).get('decision')}")
    except Exception as e:  # noqa: BLE001
        check("manager run emits task/policy/approval events", False,
              str(e))
        check("policy key on results; statuses unchanged", False, str(e))

    # 6. QA review: seeded records, routes, isolation, read-only.
    try:
        seed = {"schema": "tasks-v1", "records": [
            {"id": "qa1", "status": "notified", "type": "qa_recovery",
             "manager": "dept_quality",
             "failed_checks": ["no_price_quoted"], "route": "quarantine",
             "tenant_id": "t1", "script_id": "s1"},
            {"id": "qa2", "status": "notified", "type": "qa_recovery",
             "manager": "dept_quality",
             "failed_checks": ["booking_confirmation"],
             "route": "retry_once", "tenant_id": "t2", "script_id": "s2"},
            {"id": "qa3", "status": "notified", "type": "qa_recovery",
             "manager": "dept_quality",
             "failed_checks": ["totally_unknown_check"],
             "route": "escalate", "tenant_id": "t3", "script_id": "s3"},
            {"id": "qa4", "status": "notified", "type": "qa_recovery",
             "manager": "dept_sales",
             "failed_checks": ["no_price_quoted"], "route": "quarantine",
             "tenant_id": "t4", "script_id": "s4"},
            {"id": "qa5", "status": "done", "type": "qa_recovery",
             "manager": "dept_quality",
             "failed_checks": ["no_price_quoted"], "route": "quarantine",
             "tenant_id": "t5", "script_id": "s5"},
        ]}
        tasks_path = os.path.join(tmp_store, "tasks.json")
        with open(tasks_path, "w", encoding="utf-8") as f:
            json.dump(seed, f)
        before = open(tasks_path, encoding="utf-8").read()
        q_path = os.path.join(DEPARTMENTS_DIR, "07-quality-security",
                              "manager", "chief_quality_security_agent.py")
        q_mgr = _load_manager_file(q_path).ChiefQualitySecurityAgent()
        review = q_mgr.review_qa_notifications(store_dir=tmp_store)
        s_path = os.path.join(DEPARTMENTS_DIR, "01-sales-growth",
                              "manager", "chief_growth_agent.py")
        s_mgr = _load_manager_file(s_path).ChiefGrowthAgent()
        s_review = s_mgr.review_qa_notifications(store_dir=tmp_store)
        after = open(tasks_path, encoding="utf-8").read()
        got = {r["id"] for r in review.get("pending", [])}
        ok = (review.get("manager") == "dept_quality"
              and got == {"qa1", "qa2", "qa3"}
              and review.get("routes", {}).get("qa1") == "quarantine"
              and review.get("routes", {}).get("qa2") == "retry_once"
              and review.get("routes", {}).get("qa3") == "escalate"
              and {r["id"] for r in s_review.get("pending", [])}
              == {"qa4"}
              and before == after)
        check("QA review: routes + isolation + read-only",
              ok, f"quality={sorted(got)}, "
              f"routes={review.get('routes')}, "
              f"sales={sorted(r['id'] for r in s_review.get('pending', []))}, "
              f"store_unchanged={before == after}")
    except Exception as e:  # noqa: BLE001
        check("QA review: routes + isolation + read-only", False, str(e))

    # 7. Report: every manager's compile_report has no "error".
    try:
        bad = []
        for dept, fname, cls, _kind, _mkey, _tt, _vk in MANAGERS:
            path = os.path.join(DEPARTMENTS_DIR, dept, "manager", fname)
            mgr = getattr(_load_manager_file(path), cls)()
            rep = mgr.compile_report(store_dir=tmp_store, tasks=[],
                                     runs=[])
            if not isinstance(rep, dict) or "error" in rep:
                bad.append(f"{dept}: {rep}")
        check("compile_report clean for all 8 departments",
              not bad, "; ".join(bad) if bad else "8/8")
    except Exception as e:  # noqa: BLE001
        check("compile_report clean for all 8 departments", False, str(e))

    # 8. Chief flow unchanged (one dept type via run_office subprocess).
    try:
        proc = subprocess.run(
            [sys.executable, RUN_OFFICE_PY, "--business", "agency",
             "--task", "dept_sales", "--input",
             json.dumps({"title": "F5 smoke chief",
                         "payload": {"task_kind": "prospect_research"}}),
             "--store-dir", tmp_store],
            capture_output=True, text=True, timeout=300)
        result = json.loads(proc.stdout)
        chief = result.get("chief_result", result)
        ok = (proc.returncode == 0
              and result.get("status") == "draft-ready"
              and chief.get("mock_brain") is True
              and chief.get("draft_only") is True
              and chief.get("worker") == "ChiefGrowthAgent"
              and chief.get("manager_department") == "01-sales-growth"
              and chief.get("gate") == "ok"
              and "[MOCK DRAFT]" in (chief.get("output") or "")
              + (chief.get("notes") or ""))
        check("Chief routes dept_sales -> draft-ready [MOCK DRAFT]",
              ok, f"status={result.get('status')}, "
              f"worker={chief.get('worker')}")
    except Exception as e:  # noqa: BLE001
        check("Chief routes dept_sales -> draft-ready [MOCK DRAFT]",
              False, str(e))

    # 9. manager_wiring has no execution path (static check).
    try:
        src = open(WIRING_PY, encoding="utf-8").read()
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
        check("manager_wiring has no execution path",
              not bad, "; ".join(bad) if bad else "static clean")
    except Exception as e:  # noqa: BLE001
        check("manager_wiring has no execution path", False, str(e))

    # 10. Earlier checks still PASS (subprocesses, totals parsed).
    try:
        expected = {"check_departments.py": (21, 21),
                    "check_event_bus.py": (8, 8),
                    "check_policy_engine.py": (8, 8),
                    "check_qa_recovery.py": (8, 8)}
        bad = []
        for name, want in expected.items():
            proc = subprocess.run(
                [sys.executable, os.path.join(BASE, "scripts", name)],
                capture_output=True, text=True, timeout=300, cwd=BASE)
            total = _parse_total(proc.stdout + proc.stderr)
            if total != want:
                bad.append(f"{name}: {total} != {want}")
        check("earlier checks still PASS (departments/bus/policy/qa)",
              not bad, "; ".join(bad) if bad else "21/21, 8/8, 8/8, 8/8")
    except Exception as e:  # noqa: BLE001
        check("earlier checks still PASS (departments/bus/policy/qa)",
              False, str(e))

    passed = sum(CHECKS)
    print(f"\n{passed}/{len(CHECKS)} checks passed.")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
