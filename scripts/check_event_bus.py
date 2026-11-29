#!/usr/bin/env python3
"""check_event_bus.py — FOUNDER OS F4 self-check for the event bus.

What it checks (TEMP log only — the real logs/events.jsonl is never
touched, except check 8 which points the bus at a temp log too):
  1. event_bus.py imports; EVENT_TYPES has the canonical types.
  2. Emit/subscribe round-trip: a subscriber receives the event.
  3. Durable log round-trip: the event is one JSON line with
     id/seq/ts/type/source/payload; seq increments.
  4. read_events() filters by type.
  5. Handler-crash isolation: a crashing handler does not break
     emit() or the other handlers; the crash is recorded as a
     bus.handler_error log line.
  6. Unknown event types are rejected (ValueError); the log-only
     bus.handler_error type cannot be emitted.
  7. The bus has no execution path: no send/publish/spend/delete
     call, no subprocess/urlopen, no import of live_tools or
     tool_calling (static check of event_bus.py).
  8. run_office wiring: run_one() emits task.received +
     task.completed for a real (in-process, draft-only) task, into
     a temp bus log.

Stdlib only. Run: python3 scripts/check_event_bus.py
"""

import ast
import importlib.util
import json
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
EVENT_BUS_PY = os.path.join(CEO_CORE_DIR, "event_bus.py")
RUN_OFFICE_PY = os.path.join(BASE, "scripts", "run_office.py")

sys.path.insert(0, CEO_CORE_DIR)

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append(ok)
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
    return ok


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    tmp_dir = tempfile.mkdtemp()
    tmp_log = os.path.join(tmp_dir, "events.jsonl")

    # 1. Module imports; canonical types present.
    try:
        import event_bus
        wanted = {"task.received", "task.completed", "task.failed",
                  "task.transition", "task.control_halt",
                  "approval.requested", "approval.decided",
                  "qa.failed", "qa.recovered", "qa.escalated",
                  "recovery.created", "manager.notified",
                  "policy.blocked", "policy.escalated",
                  "prospect.reply", "bus.handler_error"}
        check("event_bus imports; canonical types present",
              wanted <= set(event_bus.EVENT_TYPES),
              f"{len(event_bus.EVENT_TYPES)} types")
    except Exception as e:  # noqa: BLE001
        check("event_bus imports; canonical types present", False, str(e))
        return _finish()

    # 2. Emit/subscribe round-trip.
    try:
        bus = event_bus.EventBus(log_path=tmp_log)
        seen = []
        bus.subscribe("task.completed", lambda ev: seen.append(ev["type"]))
        bus.subscribe_all(lambda ev: seen.append("all:" + ev["type"]))
        ev = bus.emit("task.received", {"task_id": "t1"},
                      source="check")
        ok = (ev["type"] == "task.received"
              and ev["payload"]["task_id"] == "t1")
        bus.emit("task.completed", {"task_id": "t1"}, source="check")
        ok = ok and seen == ["all:task.received", "task.completed",
                             "all:task.completed"]
        check("emit/subscribe round-trip", ok, f"seen={seen}")
    except Exception as e:  # noqa: BLE001
        check("emit/subscribe round-trip", False, str(e))

    # 3. Durable log round-trip.
    try:
        records, skipped = bus.read_events()
        ok = (len(records) == 2 and skipped == 0
              and records[0]["seq"] == 1 and records[1]["seq"] == 2
              and all(set(r) >= {"id", "seq", "ts", "type", "source",
                                 "payload"} for r in records))
        check("durable log round-trip (id/seq/ts/type/source/payload)",
              ok, f"{len(records)} records, seq 1..2")
    except Exception as e:  # noqa: BLE001
        check("durable log round-trip (id/seq/ts/type/source/payload)",
              False, str(e))

    # 4. read_events() filters by type.
    try:
        completed, _ = bus.read_events("task.completed")
        check("read_events() filters by type",
              len(completed) == 1
              and completed[0]["payload"]["task_id"] == "t1",
              f"{len(completed)} completed")
    except Exception as e:  # noqa: BLE001
        check("read_events() filters by type", False, str(e))

    # 5. Handler-crash isolation.
    try:
        def _boom(event):
            raise RuntimeError("handler boom")

        bus.subscribe("task.failed", _boom)
        good = []
        bus.subscribe("task.failed", lambda ev: good.append(ev["type"]))
        bus.emit("task.failed", {"task_id": "t2"}, source="check")
        records, _ = bus.read_events()
        ok = (good == ["task.failed"]
              and len(bus.handler_errors) == 1
              and records[-1]["type"] == "bus.handler_error")
        check("handler crash isolated; crash recorded in log", ok,
              f"errors={len(bus.handler_errors)}")
    except Exception as e:  # noqa: BLE001
        check("handler crash isolated; crash recorded in log", False, str(e))

    # 6. Unknown types rejected; log-only type not emittable.
    try:
        rejected = 0
        for bad in ("no.such.type", "bus.handler_error"):
            try:
                bus.emit(bad, {})
            except ValueError:
                rejected += 1
        check("unknown / log-only event types rejected", rejected == 2,
              f"{rejected}/2 rejected")
    except Exception as e:  # noqa: BLE001
        check("unknown / log-only event types rejected", False, str(e))

    # 7. No execution path in the bus (static check).
    try:
        with open(EVENT_BUS_PY, encoding="utf-8") as f:
            src = f.read()
        tree = ast.parse(src)
        banned_calls = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = ""
                if isinstance(func, ast.Name):
                    name = func.id
                elif isinstance(func, ast.Attribute):
                    name = func.attr
                if name in ("send", "publish", "spend", "delete",
                            "urlopen", "run"):
                    banned_calls.add(name)
        banned_imports = [n for n in ("live_tools", "tool_calling",
                                      "subprocess")
                          if f"import {n}" in src]
        check("bus has no execution path (no send/publish/spend/"
              "delete, no live_tools/tool_calling)",
              not banned_calls and not banned_imports,
              f"calls={sorted(banned_calls)} imports={banned_imports}")
    except Exception as e:  # noqa: BLE001
        check("bus has no execution path (no send/publish/spend/"
              "delete, no live_tools/tool_calling)", False, str(e))

    # 8. run_office wiring: a real run_one() emits lifecycle events.
    try:
        run_log = os.path.join(tmp_dir, "run-events.jsonl")
        os.environ["TALVENOR_EVENT_LOG"] = run_log
        run_office = _load_module(
            "run_office_under_check", RUN_OFFICE_PY)
        tmp_store = os.path.join(tmp_dir, "store")
        result = run_office.run_one(
            "agency", "find_skill", {"query": "backup"}, tmp_store)
        assert isinstance(result, dict), result
        with open(run_log, encoding="utf-8") as f:
            logged = [json.loads(line) for line in f if line.strip()]
        types = [r["type"] for r in logged]
        check("run_office run_one() emits task.received + "
              "task.completed (temp log)",
              types == ["task.received", "task.completed"],
              f"types={types}")
    except Exception as e:  # noqa: BLE001
        check("run_office run_one() emits task.received + "
              "task.completed (temp log)", False, str(e))
    finally:
        os.environ.pop("TALVENOR_EVENT_LOG", None)

    return _finish()


def _finish():
    total = len(CHECKS)
    passed = sum(1 for c in CHECKS if c)
    print(f"\ncheck_event_bus: {passed}/{total} PASS")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
