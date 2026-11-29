"""QA-failure recovery + manager notification — FOUNDER OS F4
(QA recovery, Layer 16 Testing & Quality).

When a QA check fails (tenant_qa.run_qa -> verdict "fail"), this
module routes the failure to a bounded recovery path and notifies
the responsible manager. It is the recovery half the 2026-11-27
audit pinned as absent (tests/test_tenant.py and
tests/test_scenarios.py asserted no recovery mechanism existed).

Recovery routes (deterministic, from the failed check ids):
  * "quarantine" — a failed check means the draft is UNSAFE to use
    (it quotes a price or makes an invented claim). The draft is
    quarantined: recorded as unusable, never sent, never used for a
    call. No retry — a redraft of unsafe content is a new draft,
    not a recovery.
  * "retry_once" — the failure is a MISSING element only (greeting,
    disclosure, life-safety question, qualification, booking
    confirmation, transfer offer). A redraft can fix a missing
    element, so exactly one retry is allowed (attempt 0 only).
  * "escalate" — the retry was already spent (attempt >= 1), or the
    caller asks for it: the failure goes to the Founder as a
    decision record. Escalation is a record, not an execution.

Notification = a recorded event + a taskboard-visible entry. NOT
an email, NOT an external message, NOT a send of any kind:
  * an event on the bus ("manager.notified"),
  * a record in store/tasks.json with status "notified" — the
    Task Center (GET /api/tasks lists every record) shows it, and
    the drain never executes it (the drain only runs status
    "queued" records).
Recovery tasks are the same shape: a tasks.json record with
status "recovery" — visible in the Task Center, never executed
by the drain. A human (Boss / Chief) picks it up; the system
never auto-retries, auto-sends, auto-publishes, or auto-deletes.

Manager routing: tenant QA (receptionist call scripts) belongs to
the Agency division, so the default manager is the Agency Chief
of Staff ("chief_of_staff_agency"). Callers for other QA types
pass their own manager key.

This module never imports live_tools or tool_calling and never
calls a send/publish/spend/delete path. Its only writes are the
tasks.json records (locked, atomic, via store_io.update_json)
and the bus log.

Stdlib only. No network, no send, no publish, no spend, no delete.
"""

import os
import uuid
from datetime import datetime, timezone

try:
    from store_io import update_json
except ImportError:  # direct script run from another directory
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from store_io import update_json  # noqa: E402

try:
    import event_bus as _event_bus_module
except ImportError:  # pragma: no cover — path fallback
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import event_bus as _event_bus_module  # noqa: E402

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_STORE_DIR = os.path.join(_REPO_ROOT, "store")

# Tenant QA belongs to the Agency division — the Chief of Staff
# owns it. Other QA types pass their own manager key.
DEFAULT_MANAGER = "chief_of_staff_agency"

# A failed check in this set means the draft is UNSAFE to use.
UNSAFE_CHECKS = frozenset({"no_price_quoted", "no_invented_claims"})

# A failed check in this set means an element is MISSING — a
# redraft can fix it (one retry, attempt 0 only).
MISSING_CHECKS = frozenset({
    "greeting_names_business",
    "ai_disclosure_present",
    "life_safety_present",
    "qualification_present",
    "booking_confirmation",
    "transfer_rule_present",
})

RECOVERY_ROUTES = ("quarantine", "retry_once", "escalate")


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _new_id():
    return uuid.uuid4().hex[:12]


def route_for(failed_checks, attempt=0):
    """The bounded recovery route for a set of failed check ids.

    Unsafe content -> "quarantine" (never retry unsafe content).
    Missing elements -> "retry_once" on the first attempt,
    "escalate" once the retry is spent. Unknown check ids fail
    closed to "escalate".
    """
    failed = set(failed_checks or [])
    if not failed:
        return "retry_once" if attempt == 0 else "escalate"
    if failed & UNSAFE_CHECKS:
        return "quarantine"
    if failed - MISSING_CHECKS:
        return "escalate"
    if attempt >= 1:
        return "escalate"
    return "retry_once"


def _append_task_record(store_dir, record):
    """Append one record to tasks.json (locked, atomic). Returns
    the stored record."""
    tasks_path = os.path.join(store_dir, "tasks.json")

    def _apply(data):
        records = data.get("records", []) if isinstance(data, dict) else []
        if not isinstance(records, list):
            records = []
        records.append(record)
        return {"schema": "tasks-v1", "records": records}

    update_json(tasks_path, _apply,
                default={"schema": "tasks-v1", "records": []})
    return record


def create_recovery_task(failure, store_dir=None, bus=None):
    """Create the bounded recovery task record for a QA failure.

    failure: {"tenant_id", "script_id", "failed_checks", "route",
              "attempt", "manager"}. The record's status is
    "recovery" — taskboard-visible, never drained, never executed.
    Emits "recovery.created" on the bus. Returns the record.
    """
    store_dir = store_dir or DEFAULT_STORE_DIR
    route = failure.get("route") or route_for(
        failure.get("failed_checks"), failure.get("attempt", 0))
    record = {
        "id": _new_id(),
        "status": "recovery",
        "type": "qa_recovery",
        "business": "agency",
        "title": ("QA recovery (%s): %s / %s"
                  % (route, failure.get("tenant_id"),
                     failure.get("script_id"))),
        "route": route,
        "failed_checks": list(failure.get("failed_checks") or []),
        "tenant_id": failure.get("tenant_id"),
        "script_id": failure.get("script_id"),
        "attempt": int(failure.get("attempt") or 0),
        "manager": failure.get("manager") or DEFAULT_MANAGER,
        "created_at": _now_iso(),
    }
    _append_task_record(store_dir, record)
    if bus is not None:
        bus.emit("recovery.created",
                 {"recovery_task_id": record["id"],
                  "route": route,
                  "tenant_id": record["tenant_id"],
                  "script_id": record["script_id"],
                  "failed_checks": record["failed_checks"]},
                 source="qa_recovery")
    return record


def notify_manager(manager, failure, store_dir=None, bus=None):
    """Notify the responsible manager — as a recorded event + a
    taskboard-visible entry. NOT an email or external message.

    The record's status is "notified" — the Task Center lists it
    and the drain never executes it. Emits "manager.notified" on
    the bus. Returns the record.
    """
    store_dir = store_dir or DEFAULT_STORE_DIR
    record = {
        "id": _new_id(),
        "status": "notified",
        "type": "qa_recovery",
        "business": "agency",
        "title": ("QA failure — %s notified: %s / %s (%s)"
                  % (manager, failure.get("tenant_id"),
                     failure.get("script_id"),
                     ", ".join(failure.get("failed_checks") or [])
                     or "no checks listed")),
        "manager": manager,
        "failed_checks": list(failure.get("failed_checks") or []),
        "route": failure.get("route"),
        "tenant_id": failure.get("tenant_id"),
        "script_id": failure.get("script_id"),
        "notified_at": _now_iso(),
    }
    _append_task_record(store_dir, record)
    if bus is not None:
        bus.emit("manager.notified",
                 {"notification_id": record["id"],
                  "manager": manager,
                  "tenant_id": record["tenant_id"],
                  "script_id": record["script_id"],
                  "failed_checks": record["failed_checks"],
                  "route": record["route"]},
                 source="qa_recovery")
    return record


def handle_qa_failure(qa_result, tenant_id=None, script_id=None,
                      attempt=0, manager=None, store_dir=None,
                      bus=None):
    """Route one QA failure end to end. Returns a summary dict.

    qa_result: the tenant_qa.run_qa() result (verdict + checks).
    A "pass" verdict returns {"action": "none", ...} — no recovery
    is created for a passing run. A "fail" verdict emits
    "qa.failed", creates the recovery task, notifies the manager,
    and returns the route + the two record ids.
    """
    manager = manager or DEFAULT_MANAGER
    verdict = (qa_result or {}).get("verdict")
    checks = (qa_result or {}).get("checks") or []
    failed = [c.get("id") for c in checks if not c.get("passed")]
    tenant_id = tenant_id or (qa_result or {}).get("tenant_id")
    script_id = script_id or (qa_result or {}).get("script_id")
    if verdict != "fail":
        return {
            "action": "none",
            "verdict": verdict,
            "route": None,
            "failed_checks": failed,
            "recovery_task": None,
            "notification": None,
            "manager": manager,
            "escalated": False,
        }
    route = route_for(failed, attempt)
    failure = {
        "tenant_id": tenant_id,
        "script_id": script_id,
        "failed_checks": failed,
        "route": route,
        "attempt": int(attempt or 0),
        "manager": manager,
    }
    if bus is not None:
        bus.emit("qa.failed",
                 {"tenant_id": tenant_id, "script_id": script_id,
                  "failed_checks": failed, "route": route,
                  "attempt": int(attempt or 0)},
                 source="qa_recovery")
        if route == "escalate":
            bus.emit("qa.escalated",
                     {"tenant_id": tenant_id, "script_id": script_id,
                      "failed_checks": failed,
                      "attempt": int(attempt or 0)},
                     source="qa_recovery")
    recovery = create_recovery_task(failure, store_dir=store_dir,
                                    bus=bus)
    notification = notify_manager(manager, failure,
                                  store_dir=store_dir, bus=bus)
    return {
        "action": "recovered",
        "verdict": "fail",
        "route": route,
        "failed_checks": failed,
        "recovery_task": recovery["id"],
        "notification": notification["id"],
        "manager": manager,
        "escalated": route == "escalate",
    }


if __name__ == "__main__":
    # Self-test — TEMP store + TEMP bus log only, the real store
    # and the real logs/events.jsonl are never touched.
    import tempfile

    import tenant_qa
    import tenant_schema

    tmp_store = tempfile.mkdtemp()
    tmp_log = os.path.join(tempfile.mkdtemp(), "events.jsonl")
    bus = _event_bus_module.EventBus(log_path=tmp_log)

    tenant = tenant_schema.synthetic_tenant()
    good = tenant_qa.run_qa(tenant, tenant_qa.synthetic_call_script(tenant))
    assert good["verdict"] == "pass"
    summary = handle_qa_failure(good, store_dir=tmp_store, bus=bus)
    assert summary["action"] == "none"
    assert summary["recovery_task"] is None

    def broken_price():
        script = tenant_qa.synthetic_call_script(tenant)
        script["turns"][-1]["text"] += " The visit costs $99."
        return tenant_qa.run_qa(tenant, script)

    result = broken_price()
    assert result["verdict"] == "fail"
    summary = handle_qa_failure(result, store_dir=tmp_store, bus=bus)
    assert summary["route"] == "quarantine", summary
    assert summary["recovery_task"] and summary["notification"]
    assert summary["escalated"] is False

    def broken_disclosure():
        script = tenant_qa.synthetic_call_script(tenant)
        script["turns"] = [t for t in script["turns"]
                           if "AI receptionist" not in t["text"]
                           and "speaking with Talvenor" not in t["text"]]
        for t in script["turns"]:
            t["text"] = t["text"].replace(
                " — this is Talvenor, the AI receptionist.",
                " — this is Talvenor.")
        return tenant_qa.run_qa(tenant, script)

    result = broken_disclosure()
    assert result["verdict"] == "fail"
    summary = handle_qa_failure(result, store_dir=tmp_store, bus=bus)
    assert summary["route"] == "retry_once", summary
    summary2 = handle_qa_failure(result, attempt=1,
                                 store_dir=tmp_store, bus=bus)
    assert summary2["route"] == "escalate"
    assert summary2["escalated"] is True

    from store_io import read_json
    records = read_json(os.path.join(tmp_store, "tasks.json"))["records"]
    statuses = sorted(r["status"] for r in records)
    assert statuses == ["notified", "notified", "notified",
                        "recovery", "recovery", "recovery"], statuses
    assert all(r["type"] == "qa_recovery" for r in records)
    assert all(r["status"] in ("recovery", "notified") for r in records)
    events, _ = bus.read_events()
    types = [e["type"] for e in events]
    assert types.count("qa.failed") == 3, types
    assert types.count("recovery.created") == 3, types
    assert types.count("manager.notified") == 3, types
    assert types.count("qa.escalated") == 1, types
    print("qa_recovery: OK (pass=no-op, price->quarantine, missing->"
          "retry_once, attempt 1->escalate, records visible not queued)")
