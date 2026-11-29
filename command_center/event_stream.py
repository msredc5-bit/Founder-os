#!/usr/bin/env python3
"""Event stream — Command Center live wiring (Phase 6, item 3).

Pure reads for the Command Center's live execution monitor
(module 12): recent events from the event bus log
(logs/events.jsonl), task state from store/tasks.json, approval
state from store/approvals.json.

Nothing is written, nothing is executed, nothing is invented:
when a file does not exist the feed is empty and says so, and
every event returned is a real log line (id / seq / ts / type /
payload as the bus wrote it).

Stdlib only.
"""

import json
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_EVENTS = os.path.join(REPO_ROOT, "logs", "events.jsonl")
DEFAULT_STORE_DIR = os.path.join(REPO_ROOT, "store")


def _events_path(store_dir=None):
    if store_dir:
        return os.path.join(store_dir, "events.jsonl")
    return DEFAULT_EVENTS


def _store_file(store_dir, name):
    base = store_dir or DEFAULT_STORE_DIR
    return os.path.join(base, name)


def _read_json_lines(path):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _read_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (json.JSONDecodeError, OSError):
        return default


def _event_title(event):
    """One human line per event, from the log line itself."""
    payload = event.get("payload") or {}
    detail = (payload.get("title") or payload.get("task")
              or payload.get("task_title") or payload.get("id") or "")
    if isinstance(detail, dict):
        detail = detail.get("title") or detail.get("type") or ""
    title = event.get("type", "event")
    if detail:
        title += f" — {detail}"
    return title


def recent_events(limit=50, event_type=None, store_dir=None):
    """Newest-first real events from the bus log. Empty list when
    the log does not exist (a fresh store) — never invented."""
    rows = _read_json_lines(_events_path(store_dir))
    rows = [r for r in rows if isinstance(r, dict) and r.get("type")]
    if event_type:
        rows = [r for r in rows if r.get("type") == event_type]
    rows = rows[-limit:] if limit else rows
    out = []
    for event in reversed(rows):
        out.append({
            "id": event.get("id"),
            "seq": event.get("seq"),
            "ts": event.get("ts"),
            "type": event.get("type"),
            "source": event.get("source"),
            "title": _event_title(event),
            "payload": event.get("payload") or {},
        })
    return out


def task_summary(store_dir=None):
    """Task state straight from store/tasks.json. The store file is
    {"schema": "tasks-v1", "records": [...]} — a plain list is
    accepted too (defensive; the writer is the dict form)."""
    data = _read_json(_store_file(store_dir, "tasks.json"), [])
    if isinstance(data, dict):
        tasks = data.get("records") or []
    elif isinstance(data, list):
        tasks = data
    else:
        tasks = []
    by_status = {}
    for task in tasks:
        if isinstance(task, dict):
            by_status[task.get("status", "unknown")] = \
                by_status.get(task.get("status", "unknown"), 0) + 1
    return {"total": len(tasks), "by_status": by_status,
            "recent": tasks[-10:]}


def approval_summary(store_dir=None):
    """Approval state straight from store/approvals.json. The
    gateway stores {"schema": "approvals-v1", "records": [...]} —
    a plain list or {"approvals": [...]} is accepted too."""
    data = _read_json(_store_file(store_dir, "approvals.json"), [])
    if isinstance(data, dict):
        approvals = data.get("records") or data.get("approvals") or []
    elif isinstance(data, list):
        approvals = data
    else:
        approvals = []
    pending = [a for a in approvals
               if isinstance(a, dict) and a.get("status") == "pending"]
    return {"total": len(approvals), "pending": pending,
            "pending_count": len(pending)}


def feed(limit=50, store_dir=None):
    """One JSON for GET /api/events: real events + task state +
    approval state, all from the same store."""
    return {"events": recent_events(limit=limit, store_dir=store_dir),
            "tasks": task_summary(store_dir=store_dir),
            "approvals": approval_summary(store_dir=store_dir)}


def main(argv=None):
    """CLI for a manual test: python3 event_stream.py [--limit N]
    [--store-dir DIR]. Prints the feed JSON."""
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--store-dir", default=None)
    args = parser.parse_args(argv)
    print(json.dumps(feed(limit=args.limit, store_dir=args.store_dir),
                     indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
