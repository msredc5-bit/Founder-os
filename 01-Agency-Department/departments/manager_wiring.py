"""Shared F5 wiring for the 8 department managers — FOUNDER OS F5.

One place for the three F4 integrations every manager needs, so the
8 manager files do not each copy-paste the same wiring:

  * event bus — emit task lifecycle events (task.received /
    task.completed / task.failed, approval.requested, policy.blocked /
    policy.escalated) on the F4 bus. The bus is a record, not an
    executor: events observe the manager, they never drive it.
  * policy engine — evaluate the manager's intended action through
    the F4 PolicyEngine before the draft is built. The evaluation is
    recorded on the manager result ("policy" key) and a block /
    escalate decision is emitted as an event. It never overrides the
    ApprovalGateway: a blocked or escalated action routes INTO the
    existing gateway flow (pending-approval) — the gateway IS the
    Founder-approval path the policy escalates to. Internal work
    ("delegation" — the manager's non-gated work) is ALLOW.
  * QA recovery — read the pending QA-failure notifications for one
    manager (the "notified" records qa_recovery.notify_manager wrote
    to tasks.json) and return the bounded route for each
    (quarantine / retry_once / escalate, via qa_recovery.route_for).
    Read-only: the review never mutates the store.
  * reporting — compile the department's report via the shared
    department_runtime (reports/report.py), the same path the Chief
    uses.

Rules (hard):
  * Stdlib only. No network, no send, no publish, no spend, no
    delete, no live calls, no keys.
  * Every helper NEVER raises — a wiring failure degrades to a
    fail-closed policy decision / an empty review / an error dict,
    so a broken bus, policy engine, or store can never break a
    manager run.
  * The 8 manager keys are the AGENT_TOOLS keys from
    00-CEO-Core/permissions.py (F3's completed table): dept_sales,
    dept_marketing, dept_engineering, dept_operations, dept_strategy,
    dept_finance, dept_quality, dept_innovation. The QA "manager"
    field uses the same key (qa_recovery.notify_manager convention).
"""

from __future__ import annotations

import os
import sys

__all__ = [
    "MANAGER_KEYS",
    "manager_key_for",
    "emit_event",
    "evaluate_policy",
    "review_qa_notifications",
    "compile_manager_report",
]

# Department folder -> AGENT_TOOLS manager key (permissions.py, F3).
MANAGER_KEYS = {
    "01-sales-growth": "dept_sales",
    "02-marketing": "dept_marketing",
    "03-ai-engineering": "dept_engineering",
    "04-client-operations": "dept_operations",
    "05-research-strategy": "dept_strategy",
    "06-finance-admin": "dept_finance",
    "07-quality-security": "dept_quality",
    "08-product-innovation": "dept_innovation",
}

# Gate-word -> policy kind, mirroring the managers' _GATE_ACTION_MAP
# ("post it" / "upload it" are the Founder's words for "publish").
_GATE_ACTION_MAP = {"post it": "publish", "upload it": "publish"}

_CEO_CORE_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "00-CEO-Core"))
_DEPARTMENTS_DIR = os.path.dirname(os.path.abspath(__file__))


def manager_key_for(department):
    """The AGENT_TOOLS manager key for a department folder, or None."""
    if not isinstance(department, str):
        return None
    return MANAGER_KEYS.get(department.strip())


def _ensure_ceo_core_on_path():
    if _CEO_CORE_DIR not in sys.path:
        sys.path.insert(0, _CEO_CORE_DIR)


def _fail_closed_policy(reason):
    return {
        "decision": "require_founder_approval",
        "reason": reason,
        "rule": "evaluation-error-fail-closed",
        "escalate": True,
        "policy_id": None,
        "kind": None,
    }


def emit_event(event_type, payload=None, source="manager"):
    """Emit one event on the shared F4 bus. Never raises — returns
    True when the bus accepted the event, False only if the bus
    itself could not be reached (import failure, unknown type).
    A log-write failure is swallowed by the bus (F4 contract) — the
    event is still dispatched to handlers and counted, just not
    persisted — so True does not guarantee the line reached the
    log. A bus failure must not break a manager run."""
    try:
        _ensure_ceo_core_on_path()
        import event_bus  # noqa: PLC0415 (lazy, same pattern as run_office)
        event_bus.get_bus().emit(event_type, payload or {},
                                 source=source)
        return True
    except Exception:  # noqa: BLE001 — the bus never breaks a run
        return False


def evaluate_policy(manager_key, gated_action, title,
                    campaign_policy=None):
    """Evaluate the manager's intended action through the F4 policy
    engine. Returns the policy decision dict
    {"decision", "reason", "rule", "escalate", "policy_id", "kind"}.

    The action kind is the gated action when one is present
    ("send"/"publish"/"upload" -> external, BLOCK without a matching
    campaign policy; "spend"/"delete"/... -> founder-only), and
    "delegation" otherwise — the manager's non-gated work is internal
    delegation, autonomous under the bounded policy decision
    (2026-11-24). A campaign policy rides on the action when the
    task carries one, so a future approved policy can allow.

    Never raises — any failure returns require_founder_approval
    (fail-closed).
    """
    try:
        _ensure_ceo_core_on_path()
        import policy_engine  # noqa: PLC0415 (lazy)
        if isinstance(gated_action, str) and gated_action.strip():
            kind = _GATE_ACTION_MAP.get(gated_action.strip(),
                                        gated_action.strip())
        else:
            kind = "delegation"
        action = {
            "kind": kind,
            "agent": manager_key,
            "detail": title or "",
        }
        context = {}
        if isinstance(campaign_policy, dict):
            context["campaign_policy"] = campaign_policy
            action["campaign_policy"] = campaign_policy
        return policy_engine.PolicyEngine().evaluate(
            action, context or None)
    except Exception as exc:  # noqa: BLE001 — fail closed, never raise
        return _fail_closed_policy(
            "policy evaluation failed "
            f"({type(exc).__name__}: {exc}) — fail-closed")


def review_qa_notifications(manager_key, store_dir=None):
    """Pending QA-failure notifications for one manager.

    Reads tasks.json and returns every record with status "notified",
    type "qa_recovery", and manager == manager_key, each with its
    bounded route (qa_recovery.route_for on the failed checks,
    attempt 0). Read-only — the review never mutates the store.

    Returns {"manager", "pending": [records], "routes": {id: route}}.
    Never raises — on any failure returns the same shape with an
    "error" key and empty pending/routes.
    """
    try:
        _ensure_ceo_core_on_path()
        import qa_recovery  # noqa: PLC0415 (lazy)
        from store_io import read_json  # noqa: PLC0415 (lazy)
        store = store_dir or qa_recovery.DEFAULT_STORE_DIR
        data = read_json(os.path.join(store, "tasks.json"),
                         default={})
        records = (data.get("records", [])
                   if isinstance(data, dict) else [])
        if not isinstance(records, list):
            records = []
        pending = [r for r in records
                   if isinstance(r, dict)
                   and r.get("status") == "notified"
                   and r.get("type") == "qa_recovery"
                   and r.get("manager") == manager_key]
        routes = {}
        for record in pending:
            routes[record.get("id")] = qa_recovery.route_for(
                record.get("failed_checks") or [], attempt=0)
        return {"manager": manager_key, "pending": pending,
                "routes": routes}
    except Exception as exc:  # noqa: BLE001 — never raise
        return {"manager": manager_key, "pending": [], "routes": {},
                "error": f"{type(exc).__name__}: {exc}"}


def compile_manager_report(department, store_dir=None, tasks=None,
                           runs=None):
    """Compile one department's report via the shared
    department_runtime (reports/report.py). Never raises — any
    failure returns {"department": ..., "error": "<Type>: <msg>"}."""
    try:
        if _DEPARTMENTS_DIR not in sys.path:
            sys.path.insert(0, _DEPARTMENTS_DIR)
        import department_runtime  # noqa: PLC0415 (lazy)
        return department_runtime.compile_department_report(
            department, store_dir=store_dir, tasks=tasks, runs=runs)
    except Exception as exc:  # noqa: BLE001 — never raise
        return {"department": department,
                "error": f"{type(exc).__name__}: {exc}"}


if __name__ == "__main__":
    # Self-test — in-memory only (a temp event log + a temp store;
    # writes nothing to the real store/, no live calls, $0).
    import tempfile
    _tmp = tempfile.mkdtemp()
    os.environ["TALVENOR_EVENT_LOG"] = os.path.join(_tmp, "events.jsonl")
    import event_bus as _eb
    _eb.reset_bus()
    assert emit_event("task.received", {"task_id": "t1"},
                      source="self-test") is True
    _p = evaluate_policy("dept_sales", None, "self-test")
    assert _p["decision"] == "allow", _p
    assert _p["rule"] == "internal-autonomous", _p
    _p2 = evaluate_policy("dept_sales", "send", "self-test")
    assert _p2["decision"] == "block", _p2
    assert _p2["rule"] == "no-campaign-policy", _p2
    _p3 = evaluate_policy("dept_finance", "spend", "self-test")
    assert _p3["decision"] == "require_founder_approval", _p3
    assert manager_key_for("07-quality-security") == "dept_quality"
    assert manager_key_for("no-such-department") is None
    _r = review_qa_notifications("dept_quality", store_dir=_tmp)
    assert _r["pending"] == [] and _r["routes"] == {}, _r
    _rep = compile_manager_report("01-sales-growth", tasks=[], runs=[])
    assert isinstance(_rep, dict) and "error" not in _rep, _rep
    print("manager_wiring: OK (emit; policy allow/block/founder-only; "
          "manager keys; empty QA review; report compiles)")
