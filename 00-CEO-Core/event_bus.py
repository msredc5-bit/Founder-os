"""Event bus — FOUNDER OS F4 (event bus, Layer 08 Shared Execution Engine).

A local, stdlib-only event system for agent/task events. In-process
pub/sub + a durable JSON event log, so events are observable and
auditable after the fact.

What the bus DOES:
  * Records every emitted event as one JSON line in logs/events.jsonl
    (append-only, locked via store_io.append_json_line — the same
    helper the audit log uses). Each event carries an id, a
    sequence number, a UTC timestamp, a type, a source, and a payload.
  * Dispatches the event to in-process subscribers (subscribe by
    event type, or subscribe_all for every type).

What the bus does NOT do (by design — this is a record, not an
executor):
  * It never executes anything. There is no handler that sends,
    publishes, spends, deletes, or deploys. A subscriber that wants
    to act must go through its own gate (ApprovalGateway / the
    policy engine); the bus itself has no execution path.
  * It never raises into its callers for handler or log failures:
    a crashing handler is counted, its error is recorded as a
    `bus.handler_error` log line (written directly, never
    re-dispatched — no recursion), and emit() still returns the
    event. A bad payload (not JSON-serializable) is replaced with
    an error note, not dropped silently.
  * An unknown event type raises ValueError at emit() time — a typo
    in a type name must fail loudly in development, not vanish.

Event types (the canonical list — emit() rejects anything else):
  task.*        — run_office / drain lifecycle (received, completed,
                  failed, transition, control_halt)
  approval.*    — approval requested / decided (emitted by callers
                  that hold a bus; the gateway itself stays untouched)
  qa.*          — QA failure / recovery routing (qa_recovery.py)
  recovery.*    — recovery task created
  manager.*     — manager notified
  policy.*      — policy engine blocked / escalated a decision
  prospect.*    — prospect-facing events (e.g. a reply arrived)
  bus.*         — log-only internal records (handler_error)

The default log path is <repo>/logs/events.jsonl; the
TALVENOR_EVENT_LOG environment variable overrides it (tests point
it at a temp dir). Importing this module has no side effects — the
log file is created lazily on the first emit.

Stdlib only. No network, no send, no publish, no spend, no delete.
"""

import json
import os
import uuid
from datetime import datetime, timezone

try:
    from store_io import append_json_line, read_json_lines
except ImportError:  # direct script run from another directory
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from store_io import append_json_line, read_json_lines  # noqa: E402

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_LOG_PATH = os.path.join(_REPO_ROOT, "logs", "events.jsonl")

# Canonical event types. emit() rejects anything not in this set.
EVENT_TYPES = frozenset({
    "task.received",
    "task.completed",
    "task.failed",
    "task.transition",
    "task.control_halt",
    "approval.requested",
    "approval.decided",
    "qa.failed",
    "qa.recovered",
    "qa.escalated",
    "recovery.created",
    "manager.notified",
    "policy.blocked",
    "policy.escalated",
    "prospect.reply",
    # Log-only internal record (written directly by the bus when a
    # handler crashes; never dispatched to subscribers, never
    # emitted through emit()).
    "bus.handler_error",
})


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _default_log_path():
    return os.environ.get("TALVENOR_EVENT_LOG") or DEFAULT_LOG_PATH


class EventBus:
    """In-process pub/sub + durable JSON-lines event log."""

    def __init__(self, log_path=None):
        self.log_path = log_path or _default_log_path()
        self._subscribers = {}      # event_type -> [handler, ...]
        self._all_subscribers = []  # handlers for every type
        self._seq = None            # lazy: log line count at first emit
        self._handler_errors = []   # [{event_id, handler, error}, ...]
        self._emitted = 0

    # -- subscription -------------------------------------------------

    def subscribe(self, event_type, handler):
        """Call handler(event) for every event of this type."""
        if event_type not in EVENT_TYPES:
            raise ValueError(
                f"Unknown event type {event_type!r}. Known: "
                f"{sorted(EVENT_TYPES)}")
        if not callable(handler):
            raise ValueError("handler must be callable")
        self._subscribers.setdefault(event_type, []).append(handler)
        return handler

    def subscribe_all(self, handler):
        """Call handler(event) for every event, any type."""
        if not callable(handler):
            raise ValueError("handler must be callable")
        self._all_subscribers.append(handler)
        return handler

    def unsubscribe(self, event_type, handler):
        """Remove a handler; True when it was subscribed."""
        handlers = self._subscribers.get(event_type, [])
        if handler in handlers:
            handlers.remove(handler)
            return True
        if handler in self._all_subscribers:
            self._all_subscribers.remove(handler)
            return True
        return False

    # -- emission -----------------------------------------------------

    def emit(self, event_type, payload=None, source=None):
        """Record + dispatch one event. Returns the event dict.

        Raises ValueError for an unknown event type. Never raises
        for a handler crash or a log-write failure.
        """
        if event_type not in EVENT_TYPES:
            raise ValueError(
                f"Unknown event type {event_type!r}. Known: "
                f"{sorted(EVENT_TYPES)}")
        if event_type == "bus.handler_error":
            raise ValueError(
                "'bus.handler_error' is log-only — it is written by "
                "the bus itself, never emitted.")
        payload = self._safe_payload(payload)
        if self._seq is None:
            self._seq = self._existing_count()
        self._seq += 1
        self._emitted += 1
        event = {
            "id": uuid.uuid4().hex[:12],
            "seq": self._seq,
            "ts": _now_iso(),
            "type": event_type,
            "source": source or "event_bus",
            "payload": payload,
        }
        try:
            append_json_line(self.log_path, event)
        except Exception:  # noqa: BLE001 — the log never breaks a caller
            pass
        for handler in list(self._subscribers.get(event_type, [])) \
                + list(self._all_subscribers):
            try:
                handler(event)
            except Exception as exc:  # noqa: BLE001 — isolate handlers
                self._record_handler_error(event, handler, exc)
        return event

    def _safe_payload(self, payload):
        if payload is None:
            return {}
        if not isinstance(payload, dict):
            return {"value": str(payload)}
        try:
            json.dumps(payload)
            return payload
        except (TypeError, ValueError):
            return {"error": "payload was not JSON-serializable",
                    "repr": repr(payload)[:280]}

    def _existing_count(self):
        try:
            records, _skipped = read_json_lines(self.log_path)
            return len(records)
        except Exception:  # noqa: BLE001 — a missing log starts at 0
            return 0

    def _record_handler_error(self, event, handler, exc):
        record = {
            "id": uuid.uuid4().hex[:12],
            "seq": None,
            "ts": _now_iso(),
            "type": "bus.handler_error",
            "source": "event_bus",
            "payload": {
                "event_id": event["id"],
                "event_type": event["type"],
                "handler": getattr(handler, "__name__",
                                  type(handler).__name__),
                "error": f"{type(exc).__name__}: {exc}",
            },
        }
        self._handler_errors.append({
            "event_id": event["id"],
            "handler": record["payload"]["handler"],
            "error": record["payload"]["error"],
        })
        try:
            append_json_line(self.log_path, record)
        except Exception:  # noqa: BLE001 — the log never breaks a caller
            pass

    # -- reading ------------------------------------------------------

    def read_events(self, event_type=None, limit=None):
        """(records, skipped) from the log — newest last. A corrupt
        line is skipped, never raised (store_io.read_json_lines)."""
        records, skipped = read_json_lines(self.log_path)
        if event_type is not None:
            records = [r for r in records
                       if r.get("type") == event_type]
        if limit is not None:
            records = records[-limit:]
        return records, skipped

    @property
    def emitted_count(self):
        """Events emitted by this bus instance."""
        return self._emitted

    @property
    def handler_errors(self):
        """Handler crashes recorded by this bus instance."""
        return list(self._handler_errors)


# -- module-level default bus (lazy singleton) -------------------------

_default_bus = None


def get_bus(log_path=None):
    """The shared default bus (created on first use). A log_path
    given here is used only when no default bus exists yet."""
    global _default_bus
    if _default_bus is None:
        _default_bus = EventBus(log_path=log_path)
    return _default_bus


def reset_bus():
    """Drop the default bus (tests only) — the next get_bus() makes
    a fresh one."""
    global _default_bus
    _default_bus = None


if __name__ == "__main__":
    # Self-test — TEMP log only, the real logs/events.jsonl is never
    # touched.
    import tempfile

    tmp_log = os.path.join(tempfile.mkdtemp(), "events.jsonl")
    bus = EventBus(log_path=tmp_log)
    seen = []
    bus.subscribe("task.completed", lambda e: seen.append(e["type"]))
    bus.subscribe_all(lambda e: seen.append("all:" + e["type"]))
    ev = bus.emit("task.received",
                  {"task_id": "t1", "title": "test"},
                  source="run_office")
    assert ev["seq"] == 1 and ev["type"] == "task.received"
    assert ev["payload"]["task_id"] == "t1"
    bus.emit("task.completed", {"task_id": "t1"}, source="run_office")
    assert seen == ["all:task.received", "task.completed",
                    "all:task.completed"], seen
    records, skipped = bus.read_events()
    assert len(records) == 2 and skipped == 0
    assert [r["type"] for r in records] == ["task.received",
                                            "task.completed"]
    assert bus.read_events("task.completed")[0][0]["payload"]["task_id"] == "t1"

    def _boom(event):
        raise RuntimeError("handler boom")

    bus.subscribe("task.failed", _boom)
    bus.emit("task.failed", {"task_id": "t2"}, source="run_office")
    assert len(bus.handler_errors) == 1
    assert bus.handler_errors[0]["error"].startswith("RuntimeError")
    records, _ = bus.read_events()
    assert records[-1]["type"] == "bus.handler_error"
    try:
        bus.emit("no.such.type", {})
        raise SystemExit("FAIL: unknown event type was accepted")
    except ValueError:
        pass
    try:
        bus.emit("bus.handler_error", {})
        raise SystemExit("FAIL: log-only type was emitted")
    except ValueError:
        pass
    assert bus.unsubscribe("task.completed", seen.append) is False
    print("event_bus: OK (emit/subscribe/log/read, handler-error "
          "isolation, unknown-type rejected)")
