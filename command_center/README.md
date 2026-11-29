# command_center/ — Command Center live wiring (Phase 6, item 3)

The unified in-app chat: typed input in the dashboard
(`dashboards/command-center.html`, module 2) → Main CEO
understands → Chief / worker drafts → the approval gate asks ok
→ only then anything goes out → the report comes back. Built
2026-11-29. No Antigravity; built and verified in this VM
(snapshot-only — Boss's PC untested).

## Files

| File | What it is |
| --- | --- |
| `chat_gateway.py` | Parses typed input into a REAL run_office task and runs it through `scripts/run_office.py` (subprocess — the existing CLI routing, Main CEO → Chief → worker). Returns a short reply for the chat transcript. |
| `event_stream.py` | Pure reads for module 12: recent events from the event-bus log (`logs/events.jsonl`), task state from `store/tasks.json`, approval state from `store/approvals.json`. Nothing written, nothing invented. |
| `README.md` | This file. |

## Server endpoints (in `scripts/taskboard_server.py`)

| Endpoint | What it does |
| --- | --- |
| `POST /api/chat` | `{message, business?}` → `chat_gateway.run_chat` → the Chief result + reply. Localhost only (CORS for `http://localhost:8765`). NOT token-gated — same as `POST /api/tasks` (conscious decision, M-19): the chat is a local-only draft path; the token gates only the decide action. |
| `GET /api/events` | `event_stream.feed()` — real events + task + approval state. Localhost only. |

Start the server with `python3 scripts/taskboard_server.py`
(port 8766; the dashboard on 8765 talks to it). `run_local.bat`
serves the dashboard only — it does not start this server.

## The contract

1. **Routing is by real task type only.** The gateway's keyword
   map covers the Chief routing tables (`KNOWN_TYPES` in
   `chat_gateway.py`); unknown input returns `clarify` with
   example commands — never an invented type.
2. **Draft-only until the gate okays.** A task without a gated
   action returns a DRAFT. A gated action (`send` / `post it` /
   `go`, only on an explicit verb in the message) is held PENDING
   by the Chief; the approval is decided ONLY through
   `ApprovalCentre.decide` with the exact gate word (module 11).
   Even an approved gated action is never executed by a Chief —
   Boss executes it himself.
3. **"ok" is never attached from chat text** — it is too common a
   casual word. Ok-gated drafts are approved in the Approval
   Center.
4. **No second runtime, no second approval path.** The wiring
   goes THROUGH `run_office.py` and the existing approval
   gateway, never around them.
5. **UI status comes from real runtime events** — the feed is
   the event-bus log, not a canned animation.

## What stays OUT of scope (separate Boss "go" each)

- Item 4 — real personality switcher (`personas.json` stays
  display-only).
- Item 5 — voice hand-off (`jarvis_voice_loop` stays standalone).
- Item 6 — library / routines / reports / health / settings screens.
- Item 7 — division expansion. Item 9 — n8n adapter.

## Verify

```bash
python3 scripts/check_command_wiring.py            # 10 checks
~/workspace/phase8-pytest-venv/bin/python -m pytest tests/test_command_wiring.py -q   # 24 tests
python3 command_center/chat_gateway.py --message "write a caption for the Monday reel" --store-dir /tmp/cc-smoke
python3 command_center/event_stream.py --store-dir /tmp/cc-smoke
```

Verification report:
`~/workspace/unified-business-os/command-center-wiring-completion-report-2026-11-29.md`
