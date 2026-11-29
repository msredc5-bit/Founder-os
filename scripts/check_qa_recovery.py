#!/usr/bin/env python3
"""check_qa_recovery.py — FOUNDER OS F4 self-check for QA-failure
recovery + manager notification.

What it checks (TEMP store + TEMP bus log only — the real store
and the real logs/events.jsonl are never touched):
  1. qa_recovery.py imports; handle_qa_failure /
     create_recovery_task / notify_manager / route_for exist.
  2. A passing QA verdict is a no-op (no records, no events).
  3. Price-quoted failure -> "quarantine" route.
  4. Missing-element failure -> "retry_once" on attempt 0,
     "escalate" once the retry is spent (attempt 1).
  5. Records are taskboard-visible but never drained: status
     "recovery" / "notified" (never "queued"), type "qa_recovery".
  6. Bus events emitted: qa.failed, recovery.created,
     manager.notified, qa.escalated (on escalate).
  7. No send/publish/spend/delete path: the module imports
     neither live_tools nor tool_calling and defines no
     send/publish/delete/spend function (static check).
  8. Manager default is the Agency Chief of Staff; an explicit
     manager override is respected.

Stdlib only. Run: python3 scripts/check_qa_recovery.py
"""

import ast
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
QA_RECOVERY_PY = os.path.join(CEO_CORE_DIR, "qa_recovery.py")

sys.path.insert(0, CEO_CORE_DIR)

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append(ok)
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
    return ok


def _failing_result(kind):
    """A run_qa-shaped result: kind 'price' fails no_price_quoted,
    kind 'missing' fails ai_disclosure_present only."""
    if kind == "price":
        failed = ["no_price_quoted"]
    else:
        failed = ["ai_disclosure_present"]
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
            "tenant_id": "tenant-check", "script_id": "script-check"}


def main():
    tmp_store = tempfile.mkdtemp()
    tmp_log = os.path.join(tempfile.mkdtemp(), "events.jsonl")

    # 1. Module imports; API exists.
    try:
        import event_bus
        import qa_recovery
        from store_io import read_json
        ok = all(callable(getattr(qa_recovery, n, None))
                 for n in ("handle_qa_failure", "create_recovery_task",
                           "notify_manager", "route_for"))
        check("qa_recovery imports; handle_qa_failure / "
              "create_recovery_task / notify_manager / route_for exist",
              ok, "")
    except Exception as e:  # noqa: BLE001
        check("qa_recovery imports; handle_qa_failure / "
              "create_recovery_task / notify_manager / route_for exist",
              False, str(e))
        return _finish()

    bus = event_bus.EventBus(log_path=tmp_log)

    def _records():
        data = read_json(os.path.join(tmp_store, "tasks.json"),
                         default={"records": []})
        return data.get("records", [])

    # 2. Passing verdict -> no-op.
    try:
        summary = qa_recovery.handle_qa_failure(
            {"verdict": "pass", "checks": [],
             "tenant_id": "t", "script_id": "s"},
            store_dir=tmp_store, bus=bus)
        check("passing QA verdict is a no-op (no records, no events)",
              summary["action"] == "none"
              and summary["recovery_task"] is None
              and _records() == []
              and bus.read_events()[0] == [],
              f"action={summary['action']}")
    except Exception as e:  # noqa: BLE001
        check("passing QA verdict is a no-op (no records, no events)",
              False, str(e))

    # 3. Price failure -> quarantine.
    try:
        summary = qa_recovery.handle_qa_failure(
            _failing_result("price"), store_dir=tmp_store, bus=bus)
        check("price-quoted failure -> quarantine",
              summary["route"] == "quarantine"
              and summary["escalated"] is False,
              f"route={summary['route']}")
    except Exception as e:  # noqa: BLE001
        check("price-quoted failure -> quarantine", False, str(e))

    # 4. Missing element -> retry_once, then escalate.
    try:
        s0 = qa_recovery.handle_qa_failure(
            _failing_result("missing"), store_dir=tmp_store, bus=bus)
        s1 = qa_recovery.handle_qa_failure(
            _failing_result("missing"), attempt=1,
            store_dir=tmp_store, bus=bus)
        check("missing element -> retry_once (attempt 0), escalate "
              "(attempt 1)",
              s0["route"] == "retry_once" and s1["route"] == "escalate"
              and s1["escalated"] is True,
              f"attempt0={s0['route']}, attempt1={s1['route']}")
    except Exception as e:  # noqa: BLE001
        check("missing element -> retry_once (attempt 0), escalate "
              "(attempt 1)", False, str(e))

    # 5. Records visible, never drained.
    try:
        records = _records()
        ok = (len(records) == 6
              and all(r["type"] == "qa_recovery" for r in records)
              and all(r["status"] in ("recovery", "notified")
                      for r in records)
              and all(r["status"] != "queued" for r in records))
        check("records taskboard-visible but never drained "
              "(status recovery/notified, never queued)",
              ok, f"{len(records)} records")
    except Exception as e:  # noqa: BLE001
        check("records taskboard-visible but never drained "
              "(status recovery/notified, never queued)", False, str(e))

    # 6. Bus events emitted.
    try:
        events, _ = bus.read_events()
        types = [e["type"] for e in events]
        ok = (types.count("qa.failed") == 3
              and types.count("recovery.created") == 3
              and types.count("manager.notified") == 3
              and types.count("qa.escalated") == 1)
        check("bus events emitted (qa.failed / recovery.created / "
              "manager.notified / qa.escalated)", ok, f"types={types}")
    except Exception as e:  # noqa: BLE001
        check("bus events emitted (qa.failed / recovery.created / "
              "manager.notified / qa.escalated)", False, str(e))

    # 7. No send/publish/spend/delete path (static check).
    try:
        with open(QA_RECOVERY_PY, encoding="utf-8") as f:
            src = f.read()
        tree = ast.parse(src)
        bad_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in (
                    "send", "publish", "spend", "delete"):
                bad_names.add(node.name)
            if isinstance(node, ast.Call):
                func = node.func
                name = ""
                if isinstance(func, ast.Name):
                    name = func.id
                elif isinstance(func, ast.Attribute):
                    name = func.attr
                if name in ("send", "publish", "spend", "delete"):
                    bad_names.add(name)
        bad_imports = [n for n in ("live_tools", "tool_calling")
                       if f"import {n}" in src]
        bad_strings = [s for s in ("gmail_send", "n8n_trigger",
                                   "publish_post")
                       if s in src]
        check("no send/publish/spend/delete path (no such calls, "
              "no live_tools/tool_calling)",
              not bad_names and not bad_imports and not bad_strings,
              f"calls={sorted(bad_names)} imports={bad_imports} "
              f"strings={bad_strings}")
    except Exception as e:  # noqa: BLE001
        check("no send/publish/spend/delete path (no such calls, "
              "no live_tools/tool_calling)", False, str(e))

    # 8. Manager default + override.
    try:
        tmp_store2 = tempfile.mkdtemp()
        s_def = qa_recovery.handle_qa_failure(
            _failing_result("missing"), store_dir=tmp_store2, bus=None)
        s_ovr = qa_recovery.handle_qa_failure(
            _failing_result("missing"), manager="dept_quality",
            store_dir=tmp_store2, bus=None)
        check("manager default is Agency Chief of Staff; override "
              "respected",
              s_def["manager"] == "chief_of_staff_agency"
              and s_ovr["manager"] == "dept_quality",
              f"default={s_def['manager']}, override={s_ovr['manager']}")
    except Exception as e:  # noqa: BLE001
        check("manager default is Agency Chief of Staff; override "
              "respected", False, str(e))

    return _finish()


def _finish():
    total = len(CHECKS)
    passed = sum(1 for c in CHECKS if c)
    print(f"\ncheck_qa_recovery: {passed}/{total} PASS")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
