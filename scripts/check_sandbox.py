#!/usr/bin/env python3
"""check_sandbox.py — FOUNDER OS F6 self-check for the sandbox
(00-CEO-Core/sandbox.py) + the run_office.py event-log redirect.

What it checks (offline ONLY — no network, no live call, ever;
$0; no send/publish/spend/delete anywhere):

  1. Sandbox imports + its MANAGERS table matches
     manager_wiring.MANAGER_KEYS (8/8) + all 8 manager files exist.
  2. A Sandbox creates a temp store (real tasks/approvals shapes)
     + a temp log; the temp store is not the real store; the real
     store is byte-identical after enter + exit.
  3. Manager task inside the sandbox (dept_sales, internal):
     draft-ready, policy allow (internal-autonomous), events
     [task.received, task.completed] in the TEMP log only; the real
     log line count is unchanged.
  4. Gated manager task inside the sandbox (send): pending-approval,
     policy block (no-campaign-policy), events [task.received,
     policy.blocked, approval.requested]; the real approvals.json is
     unchanged — the pending record lives in the temp approvals only.
  5. Policy engine inside the sandbox: send -> block, spend ->
     require_founder_approval, delegation -> allow.
  6. QA failure inside the sandbox: notify_qa writes the record to
     the TEMP tasks.json only (real tasks.json unchanged); review_qa
     returns the pending record with route retry_once and is
     read-only (temp tasks.json bytes identical before/after).
  7. Cleanup: the temp dir is gone after exit, TALVENOR_EVENT_LOG
     is restored, a fresh bus points at the real log again, and the
     real store is byte-identical.
  8. No execution path (static): sandbox.py has no send/publish/
     spend/delete call, no subprocess/urlopen, no import of
     live_tools or tool_calling; run_office.py sets
     TALVENOR_EVENT_LOG from --store-dir (the F6 D7 fix).
  9. run_office.py --store-dir keeps events in the temp log: a real
     CLI run against a temp store exits 0, writes its result to the
     temp tasks.json, and its events land in <temp>/events.jsonl —
     the real log line count is unchanged.
 10. Earlier checks still PASS: check_event_bus 8/8,
     check_policy_engine 8/8, check_qa_recovery 8/8,
     check_managers 10/10, check_phase6_local 10/10 (subprocesses,
     totals parsed).

Stdlib only. Every temp store is a per-run tempfile.mkdtemp() dir
(never a fixed /tmp path). Run: python3 scripts/check_sandbox.py
Exit 0 = 10/10.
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
SANDBOX_PY = os.path.join(CEO_CORE_DIR, "sandbox.py")
RUN_OFFICE_PY = os.path.join(BASE, "scripts", "run_office.py")
REAL_LOG = os.path.join(BASE, "logs", "events.jsonl")
REAL_TASKS = os.path.join(BASE, "store", "tasks.json")
REAL_APPROVALS = os.path.join(BASE, "store", "approvals.json")

sys.path.insert(0, CEO_CORE_DIR)
sys.path.insert(0, DEPARTMENTS_DIR)

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}"
          + (f" — {detail}" if detail else ""))


def _parse_total(text):
    """Last total line in check output: 'N/M checks passed',
    'N/M PASS', or 'PASS N/M decided checks' (phase5/6_local).
    Matches are taken in document order; the last one wins."""
    pat = re.compile(
        r"(?:(\d+)\s*/\s*(\d+)\s*(?:checks passed|PASS)"
        r"|PASS\s+(\d+)\s*/\s*(\d+))")
    found = []
    for m in pat.finditer(text or ""):
        if m.group(1) is not None:
            found.append((int(m.group(1)), int(m.group(2))))
        else:
            found.append((int(m.group(3)), int(m.group(4))))
    if not found:
        return None
    return found[-1]


def _log_lines(path):
    if not os.path.exists(path):
        return 0
    with open(path, encoding="utf-8") as fh:
        return sum(1 for line in fh if line.strip())


def _import_sandbox():
    spec = importlib.util.spec_from_file_location(
        "f6_sandbox", SANDBOX_PY)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    import sandbox  # noqa: PLC0415 (after sys.path, same as F5)
    import manager_wiring  # noqa: PLC0415

    # 1. Sandbox imports + MANAGERS table matches the wiring keys.
    try:
        table = {dept: mkey
                 for dept, _f, _c, mkey in sandbox.MANAGERS}
        keys = manager_wiring.MANAGER_KEYS
        missing = [p for dept, f, _c, _k in sandbox.MANAGERS
                   if not os.path.exists(os.path.join(
                       DEPARTMENTS_DIR, dept, "manager", f))]
        check("sandbox MANAGERS table matches manager_wiring (8/8)",
              table == dict(keys) and len(table) == 8 and not missing,
              f"{len(table)} keys; missing files: {missing}")
    except Exception as e:  # noqa: BLE001
        check("sandbox MANAGERS table matches manager_wiring (8/8)",
              False, str(e))

    # 2. Temp store + temp log; real store untouched.
    try:
        before = sandbox._snapshot_protected()
        with sandbox.Sandbox(label="check-2") as sb:
            tasks = json.load(open(os.path.join(sb.store_dir,
                                                "tasks.json"),
                                   encoding="utf-8"))
            appr = json.load(open(os.path.join(sb.store_dir,
                                               "approvals.json"),
                                  encoding="utf-8"))
            mid = (tasks == {"schema": "tasks-v1", "records": []}
                   and appr.get("schema") == "approvals-v1"
                   and appr.get("records") == []
                   and os.path.realpath(sb.store_dir)
                   != os.path.realpath(sandbox.REAL_STORE_DIR)
                   and sb.log_path != REAL_LOG
                   and sandbox._snapshot_protected() == before)
        check("sandbox creates temp store + temp log; real store "
              "untouched",
              mid and sb.real_store_unchanged,
              f"store={sb.store_dir}; real_store_unchanged="
              f"{sb.real_store_unchanged}")
    except Exception as e:  # noqa: BLE001
        check("sandbox creates temp store + temp log; real store "
              "untouched", False, str(e))

    # 3. Manager task inside the sandbox (internal -> allow, temp log).
    try:
        real_log_before = _log_lines(REAL_LOG)
        with sandbox.Sandbox(label="check-3") as sb:
            result = sb.run_manager_task(
                "dept_sales",
                {"title": "sandbox check",
                 "task_kind": "prospect_research"})
            rep = sb.report()
        types = [e["type"] for e in rep["events"]]
        check("manager task in sandbox: draft-ready, allow, temp log "
              "only",
              result.get("status") == "draft-ready"
              and result.get("policy", {}).get("decision") == "allow"
              and result.get("policy", {}).get("rule")
              == "internal-autonomous"
              and types == ["task.received", "task.completed"]
              and rep["event_log_lines"] == 2
              and _log_lines(REAL_LOG) == real_log_before
              and rep["real_store_unchanged"],
              f"status={result.get('status')} "
              f"policy={result.get('policy', {}).get('decision')} "
              f"events={types} log_lines={rep['event_log_lines']}")
    except Exception as e:  # noqa: BLE001
        check("manager task in sandbox: draft-ready, allow, temp log "
              "only", False, str(e))

    # 4. Gated send inside the sandbox (blocked, temp approvals only).
    try:
        appr_before = open(REAL_APPROVALS, "rb").read()
        with sandbox.Sandbox(label="check-4") as sb:
            result = sb.run_manager_task(
                "dept_sales",
                {"title": "sandbox check", "gated_action": "send"})
            rep = sb.report()
            temp_appr = json.load(open(os.path.join(
                sb.store_dir, "approvals.json"), encoding="utf-8"))
        types = [e["type"] for e in rep["events"]]
        check("gated send in sandbox: pending-approval, block, temp "
              "approvals only",
              result.get("status") == "pending-approval"
              and result.get("policy", {}).get("decision") == "block"
              and result.get("policy", {}).get("rule")
              == "no-campaign-policy"
              and types == ["task.received", "policy.blocked",
                            "approval.requested"]
              and open(REAL_APPROVALS, "rb").read() == appr_before
              and len(temp_appr.get("records", [])) == 1
              and rep["real_store_unchanged"],
              f"status={result.get('status')} "
              f"policy={result.get('policy', {}).get('decision')} "
              f"events={types} temp_approvals="
              f"{len(temp_appr.get('records', []))}")
    except Exception as e:  # noqa: BLE001
        check("gated send in sandbox: pending-approval, block, temp "
              "approvals only", False, str(e))

    # 5. Policy engine inside the sandbox.
    try:
        with sandbox.Sandbox(label="check-5") as sb:
            d_send = sb.evaluate({"kind": "send", "detail": "t",
                                  "agent": "dept_sales"})
            d_spend = sb.evaluate({"kind": "spend", "detail": "t",
                                   "agent": "dept_finance"})
            d_int = sb.evaluate({"kind": "delegation", "detail": "t",
                                 "agent": "dept_sales"})
        check("policy engine in sandbox: send block, spend founder, "
              "internal allow",
              d_send.get("decision") == "block"
              and d_spend.get("decision") == "require_founder_approval"
              and d_int.get("decision") == "allow",
              f"send={d_send.get('decision')} "
              f"spend={d_spend.get('decision')} "
              f"internal={d_int.get('decision')}")
    except Exception as e:  # noqa: BLE001
        check("policy engine in sandbox: send block, spend founder, "
              "internal allow", False, str(e))

    # 6. QA failure inside the sandbox (temp store only, read-only).
    try:
        tasks_before = open(REAL_TASKS, "rb").read()
        failure = {"tenant_id": "TEST", "script_id": "TEST-script",
                   "failed_checks": ["greeting_names_business"],
                   "route": "retry_once"}
        with sandbox.Sandbox(label="check-6") as sb:
            sb.notify_qa("dept_quality", failure)
            temp_tasks_a = open(os.path.join(sb.store_dir, "tasks.json"),
                                "rb").read()
            review = sb.review_qa("dept_quality")
            temp_tasks_b = open(os.path.join(sb.store_dir, "tasks.json"),
                                "rb").read()
            rep = sb.report()
        pending = review.get("pending", [])
        routes = review.get("routes", {})
        check("QA failure in sandbox: temp store only, route "
              "retry_once, review read-only",
              len(pending) == 1
              and pending[0].get("status") == "notified"
              and pending[0].get("type") == "qa_recovery"
              and list(routes.values()) == ["retry_once"]
              and temp_tasks_a == temp_tasks_b
              and open(REAL_TASKS, "rb").read() == tasks_before
              and rep["real_store_unchanged"],
              f"pending={len(pending)} routes={routes} "
              f"read_only={temp_tasks_a == temp_tasks_b}")
    except Exception as e:  # noqa: BLE001
        check("QA failure in sandbox: temp store only, route "
              "retry_once, review read-only", False, str(e))

    # 7. Cleanup: temp dir gone, env + bus restored, store unchanged.
    try:
        import event_bus  # noqa: PLC0415
        env_before = os.environ.get("TALVENOR_EVENT_LOG")
        before = sandbox._snapshot_protected()
        with sandbox.Sandbox(label="check-7") as sb:
            root = os.path.dirname(sb.store_dir)
            sb.run_manager_task("dept_sales", {"title": "t"})
        event_bus.reset_bus()
        bus = event_bus.get_bus()
        check("cleanup: temp dir gone, env + bus restored, store "
              "unchanged",
              not os.path.exists(root)
              and os.environ.get("TALVENOR_EVENT_LOG") == env_before
              and bus.log_path == REAL_LOG
              and sandbox._snapshot_protected() == before,
              f"temp_gone={not os.path.exists(root)} "
              f"bus_log={bus.log_path == REAL_LOG}")
    except Exception as e:  # noqa: BLE001
        check("cleanup: temp dir gone, env + bus restored, store "
              "unchanged", False, str(e))

    # 8. No execution path (static) + run_office redirect present.
    try:
        src = open(SANDBOX_PY, encoding="utf-8").read()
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
        office = open(RUN_OFFICE_PY, encoding="utf-8").read()
        redirect = ("TALVENOR_EVENT_LOG" in office
                    and "events.jsonl" in office)
        check("sandbox has no execution path; run_office redirects "
              "the event log for --store-dir",
              not bad and redirect,
              "; ".join(bad) if bad else (
                  "static clean" if redirect
                  else "run_office redirect missing"))
    except Exception as e:  # noqa: BLE001
        check("sandbox has no execution path; run_office redirects "
              "the event log for --store-dir", False, str(e))

    # 9. run_office --store-dir keeps events in the temp log.
    try:
        real_log_before = _log_lines(REAL_LOG)
        tmp = tempfile.mkdtemp(prefix="talvenor-sandbox-check9-")
        proc = subprocess.run(
            [sys.executable, RUN_OFFICE_PY, "--business", "agency",
             "--task", "content_plan",
             "--input", json.dumps({"title": "sandbox check"}),
             "--store-dir", tmp],
            capture_output=True, text=True, timeout=180, cwd=BASE)
        out = json.loads(proc.stdout) if proc.stdout.strip() else {}
        temp_log = os.path.join(tmp, "events.jsonl")
        temp_tasks = os.path.join(tmp, "tasks.json")
        lines = _log_lines(temp_log)
        types = set()
        if os.path.exists(temp_log):
            with open(temp_log, encoding="utf-8") as fh:
                for line in fh:
                    try:
                        types.add(json.loads(line).get("type"))
                    except (json.JSONDecodeError, AttributeError):
                        pass
        check("run_office --store-dir: events in temp log, real log "
              "unchanged",
              proc.returncode == 0
              and isinstance(out, dict) and "status" in out
              and lines >= 1 and "task.received" in types
              and os.path.exists(temp_tasks)
              and _log_lines(REAL_LOG) == real_log_before,
              f"rc={proc.returncode} status={out.get('status')} "
              f"temp_log_lines={lines} types={sorted(types)}")
    except Exception as e:  # noqa: BLE001
        check("run_office --store-dir: events in temp log, real log "
              "unchanged", False, str(e))

    # 10. Earlier checks still PASS (subprocesses, totals parsed).
    try:
        expected = {"check_event_bus.py": (8, 8),
                    "check_policy_engine.py": (8, 8),
                    "check_qa_recovery.py": (8, 8),
                    "check_managers.py": (10, 10),
                    "check_phase6_local.py": (10, 10)}
        bad = []
        for name, want in expected.items():
            proc = subprocess.run(
                [sys.executable, os.path.join(BASE, "scripts", name)],
                capture_output=True, text=True, timeout=300, cwd=BASE)
            total = _parse_total(proc.stdout + proc.stderr)
            if total != want:
                bad.append(f"{name}: {total} != {want}")
        check("earlier checks still PASS "
              "(bus/policy/qa/managers/phase6)",
              not bad,
              "; ".join(bad) if bad else "8/8, 8/8, 8/8, 10/10, 10/10")
    except Exception as e:  # noqa: BLE001
        check("earlier checks still PASS "
              "(bus/policy/qa/managers/phase6)", False, str(e))

    passed = sum(CHECKS)
    print(f"\n{passed}/{len(CHECKS)} checks passed.")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
