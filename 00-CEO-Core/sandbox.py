"""Sandbox — FOUNDER OS F6. A safe, isolated execution environment
for the bounded runtime (F4 event bus + policy engine + QA recovery,
F5 wired managers).

What it is
----------
A Sandbox is a temp directory that stands in for the real store:
``<tmp>/store/tasks.json`` + ``approvals.json`` (same shapes as the
real store), plus ``<tmp>/events.jsonl`` as the event log. Inside it,
a bounded-runtime workflow runs exactly as it would for real — the
manager's F5 wrapper policy-evaluates the task, emits lifecycle
events, QA failures route through the F4 recovery — except every
write lands in the temp directory and the temp log. On exit the
sandbox verifies the real store is byte-identical to before, restores
the environment, and deletes the temp directory.

Guarantees (the check pins each one)
------------------------------------
1. NEVER the real store: the sandbox refuses a temp dir that resolves
   to the real store, and every store write it makes takes an
   explicit temp ``store_dir``.
2. NEVER a live external action: the sandbox has no execution path
   (no send/publish/spend/delete, no subprocess, no network, no live
   tools) and every gated action inside it is policy-evaluated by the
   F4 engine first — a ``send``/``publish``/``upload`` with no
   campaign policy is blocked/escalated, never executed.
3. NEVER the real event log: ``TALVENOR_EVENT_LOG`` is pointed at the
   temp log for the sandbox's lifetime (saved + restored), and the
   shared bus is reset so the fresh bus is built on the temp log.
4. Cleanup always runs: real-store verification + env restore + temp
   deletion happen in ``__exit__`` even when the workflow raised.
   The workflow's exception is recorded in the report AND re-raised
   after cleanup (D5) — the caller must know the workflow failed.

What it is NOT
--------------
- Not a container, VM, or subprocess jail: isolation is temp paths +
  policy + the absence of any execution path — the same isolation
  model as the Phase 6 lead-chain sandbox. No network/process
  sandboxing is claimed.
- Not a refactor of the lead chain: the Phase 6 chain keeps its own
  sandbox (it works, 10/10). The general sandbox hosts manager
  tasks and arbitrary callables; the chain adopts it only if a later
  phase refactors it (D2).
- Not a Digital/Content extension: those divisions' workers are
  still mock drafts (F7/F8 not built), so there is nothing real to
  extend yet (D1). The sandbox is built on the Agency runtime and
  extends to the other divisions once their workers are real.

Stdlib only. $0. No send, no publish, no spend, no delete, no
deploy, no network, no live calls. The brain is never touched here
(manager runs work with brain=None, as in test_f5.py).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile

__all__ = ["Sandbox", "run_in_sandbox", "MANAGERS", "REAL_STORE_DIR"]

# --- paths ---------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_HERE)
REAL_STORE_DIR = os.path.join(_REPO_ROOT, "store")
REAL_CONFIG = os.path.join(_REPO_ROOT, "00-CEO-Core", "config.json")
REAL_LOG_PATH = os.path.join(_REPO_ROOT, "logs", "events.jsonl")
_DEPARTMENTS_DIR = os.path.join(
    _REPO_ROOT, "01-Agency-Department", "departments")

if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

# --- the 8 wired managers (F5) -------------------------------------------
# (dept folder, manager file, class, AGENT_TOOLS key). Verified at
# runtime against manager_wiring.MANAGER_KEYS by the check.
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
_MANAGER_BY_KEY = {mkey: (dept, fname, cls)
                   for dept, fname, cls, mkey in MANAGERS}

# Files the sandbox must never touch (hashed before/after). Only files
# that exist are hashed; a missing file stays missing.
_PROTECTED = [
    os.path.join(REAL_STORE_DIR, "tasks.json"),
    os.path.join(REAL_STORE_DIR, "approvals.json"),
    os.path.join(REAL_STORE_DIR, "leads.json"),
    os.path.join(REAL_STORE_DIR, "memory.json"),
    REAL_CONFIG,
    REAL_LOG_PATH,
]

_ACTIVE = None  # the live Sandbox, if any — nesting is refused (D6).


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _snapshot_protected():
    """{path: sha256} for every protected file that exists now."""
    snap = {}
    for path in _PROTECTED:
        if os.path.exists(path):
            try:
                snap[path] = _sha256_file(path)
            except OSError:
                snap[path] = None
    return snap


def _load_manager_file(path):
    spec = importlib.util.spec_from_file_location(
        "f6_sandbox_" + os.path.splitext(os.path.basename(path))[0], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Sandbox:
    """One isolated run of the bounded runtime. Use as a context
    manager: ``with Sandbox() as sb: sb.run_manager_task(...)``.
    """

    def __init__(self, label=None):
        global _ACTIVE
        if _ACTIVE is not None:
            raise ValueError(
                "a Sandbox is already active — nested sandboxes are "
                "not supported (one isolated run at a time)")
        self.label = label or "sandbox"
        self._before = _snapshot_protected()
        self._root = tempfile.mkdtemp(prefix="talvenor-sandbox-")
        if os.path.realpath(self._root) == os.path.realpath(
                REAL_STORE_DIR):
            raise ValueError("sandbox root resolved to the real store")
        self.store_dir = os.path.join(self._root, "store")
        os.makedirs(self.store_dir, exist_ok=True)
        # Seed the temp store with the real shapes (empty records).
        with open(os.path.join(self.store_dir, "tasks.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"schema": "tasks-v1", "records": []}, fh)
        with open(os.path.join(self.store_dir, "approvals.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(
                {"note": "Every gated action needs Boss's exact gate "
                         "word. No auto-approve.",
                 "records": [], "schema": "approvals-v1"}, fh)
        self.log_path = os.path.join(self._root, "events.jsonl")
        self._saved_env = os.environ.get("TALVENOR_EVENT_LOG")
        os.environ["TALVENOR_EVENT_LOG"] = self.log_path
        import event_bus  # noqa: PLC0415 (lazy, same pattern as F5)
        event_bus.reset_bus()
        self._bus = event_bus.get_bus()
        self.events = []
        self._bus.subscribe_all(self.events.append)
        self._error = None
        self._cleaned_up = False
        self._log_lines = None  # captured in __exit__ before deletion
        _ACTIVE = self

    # -- context manager --------------------------------------------------
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        global _ACTIVE
        if exc is not None:
            self._error = f"{type(exc).__name__}: {exc}"
        try:
            self._after = _snapshot_protected()
        except OSError:
            self._after = {}
        # Capture the temp log's line count BEFORE deleting the dir —
        # report() runs after exit, when the file is gone.
        try:
            self._log_lines = self.event_log_lines()
        except Exception:  # noqa: BLE001 — a broken temp log reads as 0
            self._log_lines = 0
        # Restore the environment and the shared bus first, so no
        # later code can write to the temp log by accident.
        if self._saved_env is None:
            os.environ.pop("TALVENOR_EVENT_LOG", None)
        else:
            os.environ["TALVENOR_EVENT_LOG"] = self._saved_env
        try:
            import event_bus  # noqa: PLC0415
            event_bus.reset_bus()
        except Exception:  # noqa: BLE001 — restore must not mask the body
            pass
        shutil.rmtree(self._root, ignore_errors=True)
        self._cleaned_up = True
        _ACTIVE = None
        # The body's exception propagates (recorded in the report, D5).
        return False

    # -- state ------------------------------------------------------------
    @property
    def real_store_unchanged(self):
        """True when every protected file still hashes as before."""
        after = getattr(self, "_after", None) or _snapshot_protected()
        return after == self._before

    def event_log_lines(self):
        """Events persisted in the temp log (0 when the file is absent).
        After cleanup this returns the count captured at exit, since
        the temp dir is gone by then."""
        if self._log_lines is not None:
            return self._log_lines
        if not os.path.exists(self.log_path):
            return 0
        try:
            import event_bus  # noqa: PLC0415
            records, _skipped = event_bus.EventBus(
                log_path=self.log_path).read_events()
            return len(records)
        except Exception:  # noqa: BLE001 — a broken temp log reads as 0
            return 0

    def report(self):
        """What happened inside the sandbox (safe to call after exit)."""
        return {
            "label": self.label,
            "store_dir": self.store_dir,
            "log_path": self.log_path,
            "events": [dict(e) for e in self.events],
            "event_log_lines": self.event_log_lines(),
            "real_store_unchanged": self.real_store_unchanged,
            "cleaned_up": self._cleaned_up,
            "error": self._error,
        }

    # -- work inside the sandbox ------------------------------------------
    def run_manager_task(self, manager_key, task):
        """Run one wired manager's task inside the sandbox.

        The manager's F5 wrapper policy-evaluates the task and emits
        lifecycle events — to the TEMP log, never the real one — and
        its draft is built with the temp approvals path. Returns the
        manager's result dict. Unknown key -> ValueError.
        """
        if manager_key not in _MANAGER_BY_KEY:
            raise ValueError(f"unknown manager key {manager_key!r}")
        # The manager's _wiring() lazy-loads manager_wiring from a path
        # computed off __file__; the Chief and the tests also put
        # departments/ on sys.path before loading a manager, so the
        # sandbox does the same (defensive — the wiring must engage
        # for policy + events to be exercised inside the sandbox).
        if _DEPARTMENTS_DIR not in sys.path:
            sys.path.insert(0, _DEPARTMENTS_DIR)
        dept, fname, cls = _MANAGER_BY_KEY[manager_key]
        path = os.path.join(_DEPARTMENTS_DIR, dept, "manager", fname)
        mod = _load_manager_file(path)
        manager = getattr(mod, cls)()
        return manager.run(
            task or {},
            approvals_path=os.path.join(self.store_dir,
                                        "approvals.json"))

    def run_callable(self, fn, *args, **kwargs):
        """Run any callable inside the sandbox; it receives this
        Sandbox as its first argument (so it can use .store_dir /
        .log_path). Returns the callable's return value."""
        return fn(self, *args, **kwargs)

    def evaluate(self, action, context=None):
        """Policy-evaluate one action with the F4 engine (inside the
        sandbox — the engine is pure, it writes nothing)."""
        import policy_engine  # noqa: PLC0415 (lazy)
        return policy_engine.evaluate(action, context=context)

    def notify_qa(self, manager_key, failure):
        """Record a QA-failure notification for a manager — in the
        TEMP store only (F4 recovery, store_dir pointed at temp)."""
        import qa_recovery  # noqa: PLC0415 (lazy)
        return qa_recovery.notify_manager(
            manager_key, failure, store_dir=self.store_dir,
            bus=self._bus)

    def review_qa(self, manager_key):
        """Read-only review of the temp store's QA notifications for
        one manager (F5 wiring). Never mutates the store."""
        if _DEPARTMENTS_DIR not in sys.path:
            sys.path.insert(0, _DEPARTMENTS_DIR)
        import manager_wiring  # noqa: PLC0415 (lazy)
        return manager_wiring.review_qa_notifications(
            manager_key, store_dir=self.store_dir)


def run_in_sandbox(fn, label=None):
    """Run ``fn(sandbox)`` inside a fresh Sandbox. Returns
    ``(result, report)``. The callable's exception propagates after
    cleanup (recorded in the report as ``error``)."""
    with Sandbox(label=label) as sb:
        result = fn(sb)
    return result, sb.report()


if __name__ == "__main__":
    # Self-test — temp sandbox only; the real store is never touched.
    def _demo(sb):
        return sb.run_manager_task(
            "dept_sales", {"title": "sandbox self-test",
                           "task_kind": "prospect_research"})

    _result, _report = run_in_sandbox(_demo, label="self-test")
    print(f"SANDBOX_OK status={_result.get('status')} "
          f"policy={_result.get('policy', {}).get('decision')} "
          f"events={len(_report['events'])} "
          f"log_lines={_report['event_log_lines']} "
          f"real_store_unchanged={_report['real_store_unchanged']} "
          f"cleaned_up={_report['cleaned_up']}")
