# FOUNDER OS — Master Progress (Implementation Status Matrix)

**Source of truth for implementation status. Created by the full fresh audit of 2026-11-28.**
**Audit report:** `~/workspace/unified-business-os/founder-os-master-audit-2026-11-28.md`
**Repo snapshot audited:** `~/workspace/talvenor-master-os/` (883 files / 641 excl. cache; remote head `e0e7c382`; snapshot 28 files ahead of GitHub).
**Status labels:** `[VERIFIED COMPLETE]` / `[PARTIALLY COMPLETE]` / `[NOT STARTED]` / `[BLOCKED]` / `[NEEDS VERIFICATION]`. Nothing is marked complete without evidence.
**Priority scheme (directive §11):** P0 data safety/security · P1 stability/broken functionality · P2 brain/Command Center · P3 runtime/delegation · P4 memory · P5 agency · P6 digital business · P7 content · P8 unified · P9 production readiness.
**Layers:** the directive's 19 layers (00–18). "Implemented / Tested / Integrated / Operational / Production Ready" are different states — almost nothing below is Operational.

**Headline (2026-11-30):** 69 registry agents (46 `[MOCK DRAFT]` + 16 mock-LLM + 7 REAL deterministic Digital workers, 0 live) · 112 real skills · Command Center 21/21 (m2 live chat + m12 live feed; m3 SHELL, m4 display-only) · pytest 456/0/0 · suite loop 1003/1009 full-count (976/982 F10-method) · 0 clients · first mails 163 · email PAUSED · Gate 0 NOT PASSED · $0 spent · F10 hardening 9/10 + F3 complete (H4b map, check_live_tools 8/8, check_mcp 10/10) + F4 complete (event bus, policy engine, QA recovery, Gap 5 closed) + F5 complete (managers wired to bus/policy/QA, check_managers 10/10) + F6 complete (sandbox, check_sandbox 10/10) + F7 complete (Gate 0 re-defined decision-gated, kit 6/6 DRAFT, check_gate0 10/10) + F8 complete (Content publish gate manual + pack 6/6 DRAFT, check_content 10/10) + F9 complete (Digital workers REAL, check_digital 10/10) + Command Center wiring DONE 2026-11-29 (Phase 6 item 3, no F-number — Boss's GO ~19:10; `command_center/` gateway + event stream, taskboard `/api/chat` + `/api/events`, `check_command_wiring` 10/10; no push, no ZIP) + One-click Command Center app DONE 2026-11-30 (Phase 6 follow-up to the wiring, no F-number — Boss's GO 2026-11-29 ~23:58; `run_command_center.bat` starts dashboard 8765 + taskboard 8766 + health check, then opens the Command Center; `GET /api/health`; brain-first chat with keyword fallback; `check_command_center_app` 10/10; no push, no ZIP) · production-readiness plan DONE 2026-11-29 (decision #15, plan only — no gate flipped, recorded verdict still 0/8) · gaps: 3 closed, 2 partial, 0 open (readiness plan 2026-11-29 — gap 2 sanitisation unverified, gap 3 unknown-tool deny still open).

---

## A. COMPLETED — [VERIFIED COMPLETE]

### M-01 · Leads protection (F10 H1) — [VERIFIED COMPLETE] · Layers 12/13 · P0
- **Files:** `.gitignore`, `scripts/check_push_manifest.py`, `~/workspace/talvenor-master-os.muse-github-snapshot-sync.json`
- **Implemented:** `store/leads.json` gitignored (line 17, F10 comment block); pre-push refusal gate; sync record has 0/132 manifests containing leads.json.
- **Missing:** none in code. Residual is procedural: the gate helps only if run before a push; `.gitignore` cannot remove the file from history if ever committed (it never was).
- **Dependencies:** none.
- **Test evidence:** `check_push_manifest.py` self-check 5/5 (re-run 2026-11-28); independent recount of the sync record 0/132.
- **Security:** 524 prospects' PII protected; hashes match F10 baseline (`ba837980…`).
- **Next action:** maintain; run the gate before every push.

### M-02 · Dashboard localhost-only bind (F10 H2) — [VERIFIED COMPLETE] · Layers 01/17 · P0
- **Files:** `run_local.bat`
- **Implemented:** `python -m http.server 8765 --bind 127.0.0.1 --directory dashboards`; opens `command-center.html` (F10 D5).
- **Missing:** none. Live bind test is F10's prior record (ss + curl 200), not re-run in this audit — see M-57.
- **Dependencies:** none.
- **Test evidence:** code-verified (file read); F10 prior live record.
- **Security:** no LAN exposure.
- **Next action:** re-prove the live bind on the next PC run.

### M-03 · Taskboard hardening (F10 H3) — [VERIFIED COMPLETE] · Layers 08/12 · P0
- **Files:** `scripts/taskboard_server.py`, `dashboards/command-center.html`
- **Implemented:** host guard (127.0.0.1/localhost only, exit 2 otherwise); per-run token (`secrets.token_urlsafe(32)`, console only, never written to a file); 401 via `hmac.compare_digest` for decide; 12-hex approval-id validation; CORS allows only `http://localhost:8765`.
- **Missing:** POST `/api/tasks` is NOT token-gated (localhost-only by host guard) — recorded as a conscious design fact, see M-19.
- **Dependencies:** none.
- **Test evidence:** `check_command_center` 79/79 (re-run 2026-11-28) includes decide-without-token → 401, record still pending.
- **Security:** decide path fail-closed; token never persisted.
- **Next action:** none, except the M-19 decision record.

### M-04 · Default-deny for unidentified callers (F10 H4a) — [VERIFIED COMPLETE] · Layer 12 · P0
- **Files:** `00-CEO-Core/permissions.py`, `00-CEO-Core/tool_calling.py`, `tests/test_permissions.py`
- **Implemented:** `check_permission(None, <core tool>)` returns `(False, "No agent identified — default-deny (FOUNDER OS F10)…")`; legacy dispatcher path removed; sole production caller `mcp/mcp_server.py:113` may pass `context=None` → denied.
- **Missing:** none (F3 fixed the docstring — it now describes default-deny, and the legacy-allowed path is gone).
- **Dependencies:** none.
- **Test evidence:** self-tests OK (exit 0); `check_mcp` denials are the intended behaviour; `check_live_tools` 8/8 after F3 repaired the stale check (identified-Chief gate + unidentified-denial checks).
- **Security:** unidentified callers cannot use any of the 9 core tools.
- **Next action:** none.

### M-05 · Atomic safety-critical writers (F10 H5) — [VERIFIED COMPLETE] · Layer 13 · P0
- **Files:** `00-CEO-Core/store_io.py` (`write_json_atomic`/`write_text_atomic`: temp file + fsync + `os.replace`), `human_approval_gateway.py`, `trust_gate.py`, `owner_memory.py` (×2), `quiet_schedules.py`, `scripts/sync_status.py` (status.json)
- **Implemented:** all 5 audit sites converted + status.json atomic.
- **Missing:** residual non-atomic writers elsewhere (`status.html`, `skill_finder.py`, `vault.py`, `audit.py`, `honest_status.py`) — regenerable/cache files, low risk; see M-30.
- **Dependencies:** none.
- **Test evidence:** code-verified at each site; suite loop green.
- **Security:** no torn writes on the safety-critical stores.
- **Next action:** none for the 5 sites; residual writers are hygiene (roadmap item 14).

### M-06 · Library-check snapshot rule (F10 H6) — [VERIFIED COMPLETE] · Layers 01/16 · P1
- **Files:** `scripts/check_command_center.py:900–937`
- **Implemented:** disk files newer than the snapshot mtime are excluded from the name comparison; size check skipped for files modified after the snapshot.
- **Missing:** none. This fixed the H6 race (F10 baseline had 1 failed test `test_status_library_matches_disk`).
- **Dependencies:** none.
- **Test evidence:** `check_command_center` 79/79 (re-run 2026-11-28); pytest 277/2/1 with 0 failures.
- **Security:** n/a.
- **Next action:** none.

### M-07 · `check_live_brain` portability (F10 H7) — [VERIFIED COMPLETE] · Layer 09 · P1
- **Files:** `scripts/check_live_brain.py:101`
- **Implemented:** `DynamicCredentialError` defined locally (no import from the VM-only connector bin).
- **Missing:** the Boss-PC case (was 12/13) cannot be re-verified from this VM — see M-47.
- **Dependencies:** none.
- **Test evidence:** re-run 2026-11-28: 13/13 PASS (mock mode, no live call).
- **Security:** n/a.
- **Next action:** re-run on Boss's PC with the next ZIP.

### M-08 · Stale docs corrected + phase label (F10 H8/H10) — [VERIFIED COMPLETE] · Layer 18 · P2
- **Files:** `TALVENOR_CHANGELOG.md:1528`, `run_local.bat` (REM lists all 21 modules), `00-CEO-Core/config.json:131` (`"phase": 11`)
- **Implemented:** changelog entry corrected; `run_local.bat` header lists 21 modules (was "5 live modules"); config phase integer unchanged (F10 D4); config sha256 matches F10.
- **Missing:** other stale docstrings remain (`permissions.py:22–26`, `skill_finder.py` "114", `check_workflow_engine.py` "27") — F3 Part C + hygiene.
- **Dependencies:** none.
- **Test evidence:** direct reads; hash match.
- **Security:** n/a.
- **Next action:** fix the remaining stale docstrings (F3).

### M-09 · Engine wrapper fix (2026-11-28 09:42) — [VERIFIED COMPLETE] · Layers 05/06/07 · P1
- **Files:** `02-Digital-Product-Department/engine/tool_calling.py`, `03-Content-Creation-Department/engine/tool_calling.py`, `01-Agency-Department/engine/tool_calling.py`, `scripts/check_engines.py`
- **Implemented:** products + content wrappers take `context=None` and forward it (mirroring agency); `check_engines.py` identifies the tool owner per engine.
- **Missing:** none.
- **Dependencies:** none.
- **Test evidence:** `check_engines` 44/44; phase5 44/44, phase7 18/18, departments 21/21, specialists 41/41; phase6 14/14 after the check fix.
- **Security:** context now flows to the default-deny gate from all three engines.
- **Next action:** none.

### M-10 · Skill index, finder, doctor — [VERIFIED COMPLETE] · Layer 15 · P4
- **Files:** `00-CEO-Core/skill_finder.py` (770 lines), `skills/SKILL_INDEX.md`, `scripts/check_skills.py`, `logs/skill_executions.jsonl`
- **Implemented:** 112 real skills verified three ways (`build_index()` 112; `doctor()` 112 found / 0 problems; `check_skills` 17/17); frontmatter-validated; finder returns correct results; bare-name collisions logged/warned; 5 pointer files are intentional "Moved" redirects.
- **Missing:** 0 `SKILL.md` files (Agent Skills format not used); `skill_finder.py` docstring says "114 skill files" (stale — 118 raw / 112 real).
- **Dependencies:** none.
- **Test evidence:** `check_skills` 17/17 (fresh loop); live `find_skills` calls in the audit.
- **Security:** n/a.
- **Next action:** fix the docstring (F3 hygiene). Most complete layer in the repo.

### M-11 · Brain mock + free-only guard — [VERIFIED COMPLETE] · Layers 00/09 · P2
- **Files:** `00-CEO-Core/brain.py`, `00-CEO-Core/live_brain.py`, `00-CEO-Core/free_only_guard.py`, `00-CEO-Core/config.json`, `01-Agency-Department/engine/workers/src/live/` (8 adapters)
- **Implemented:** brain `mock` by default; `development` reads only `development_brain`; `live` reads only `production_brain` and is locked (`unlocked: false`); dev fallback chain ollama qwen2.5-coder:1.5b → gemini gemini-3.5-flash-lite → openrouter/free; guard allowlists gemini-3.5-flash-lite / gemini-2.0-flash / `:free` / any Ollama; meta/openai/anthropic/kimi/grok never free; 429 = hard stop; gemini-2.5-flash-lite excluded everywhere live.
- **Missing:** Gap 5 data-classification check (see M-41); production brain locked by design.
- **Dependencies:** none in this VM.
- **Test evidence:** `check_live_brain` 13/13, `check_dev_brain` 13/13, `check_providers` 56/56 (all mock/offline).
- **Security:** keys only from Windows env vars, none in any file (providers config verified).
- **Next action:** none until a live-brain decision; Gap 5 before any free-tier live use on non-test data.

### M-12 · Test suite green — [VERIFIED COMPLETE] · Layer 16 · P1
- **Files:** `tests/` (15 files), `scripts/check_*.py` (36 scripts)
- **Implemented:** pytest 338 passed / 0 skipped / 0 xfailed / 0 failed (7.99 s / 8.20 s; was 318/0/0 — +20 F6 tests in `tests/test_f6.py`); full loop 953/959 full-count (926/932 F10-method, +10 passed vs F5: the new F6 check — `check_sandbox` 10/10); `check_live_tools` 8/8, `check_mcp` 10/10; `check_workflow_engine` 29/29; `check_unified_phase2` 177/177, phase3 49/49, phase4 70/70; render ALL PASS (command-center.html).
- **Missing:** 6 loop failures remain (voice-environment only); no single canonical suite counting method (denominators 901/881/907/875/908/939 in circulation); render tally differs from the prior audit's 46/46.
- **Dependencies:** none.
- **Test evidence:** fresh full loops 2026-11-28 (two identical after-loops, 953/959; `check_specialists` 41/41 confirmed by a standalone run — it exceeds the loop's 300 s per-script cap and prints nothing on timeout; the loop's `exit=$?` reports `tail`'s status, not the script's, so a timeout is invisible in the loop file — the F6 driver captures the real exit code via a file redirect instead); raw output `~/workspace/unified-business-os/f6-suite-after-1-2026-11-28.txt` (+ after-2 file); the F6 baseline loop reproduced F5 exactly (943/949, pytest 338 — the 20 new F6 tests were written before the loop's pytest step ran, so the pre-F6 pytest total is the F5 after-loops' 318/0/0); one after-loop attempt (68 s) was discarded — the EPERM write-rate limit recurred mid-build and its checks failed on `mkdtemp` (see M-14); the two after-loops ran after the block cleared.
- **Security:** n/a.
- **Next action:** pin one counting method + the render tally.

### M-13 · Store integrity — [VERIFIED COMPLETE] · Layer 13 · P0
- **Files:** `store/leads.json` (524), `store/memory.json` (13 boxes / 3 entries), `00-CEO-Core/config.json`, `store/usage_ledger.json` (64 records, $0.00), `store/tasks.json` (1 done)
- **Implemented:** all three protected hashes byte-identical to the F10 baseline (leads `ba837980…`, memory `8da998af…`, config `96528f97…`); ledger total $0.00; F10 backup 872 files + F3 backup 890 files (`~/workspace/backups/f3-before-2026-11-28/`) + F4 backup 890 files (`~/workspace/backups/f4-before-2026-11-28/`) + F6 backup 909 files (`~/workspace/backups/f6-before-2026-11-28/`, diff-verified identical excl. `__pycache__`) usable for rollback. F5 took no fresh full backup (EPERM blocked `cp -a`); rollback is the F4 backup — verified byte-identical (sha256) for all 8 manager files before editing, and F4 did not touch them. The 3 new F5 files (`manager_wiring.py`, `check_managers.py`, `test_f5.py`) are deletable for rollback; the 4 master-doc edits are small and their exact pre-F5 text is recorded in the F5 report. F6 rollback is the F6 backup: 3 new files deletable (`sandbox.py`, `check_sandbox.py`, `test_f6.py`); `run_office.py` + the 8 manager files revert by a 1-line-per-file restore (exact diffs in the F6 report §2); the 4 master-doc edits are small and their exact pre-F6 text is recorded in the F6 report §2.
- **Missing:** no `audit.log`, no `control.json` in `store/` (see M-30).
- **Dependencies:** none.
- **Test evidence:** fresh sha256 + counts, 2026-11-28 (re-verified after F3, after F4, after F5, and after F6: all three hashes byte-identical).
- **Security:** F10 + wrapper fix + audit + F3 touched none of the protected files.
- **Next action:** maintain; re-hash after every build.

### M-14 · EPERM incident cleared — [VERIFIED COMPLETE] · Layer 17 · P1
- **Files:** n/a (environment)
- **Implemented:** Python-process file writes work again (`mkstemp+write: OK`, `open/write: OK`, probed 2026-11-28). **Recurrence 1:** the limit came back 2026-11-28 ~12:54 Dhaka — Python writes failed VM-wide (`PermissionError: [Errno 1]`; even a single `tempfile.mkdtemp()` failed; Python stdout redirected to a file died silently, rc=120; shell redirections and `muse.write`/`muse.edit` still worked) — and cleared again ~13:33 the same day. F5's baseline loop and fresh backup could not run during the recurrence (F5 report §1); verification ran on slow loops only, after the block cleared. **Recurrence 2:** the limit came back again 2026-11-28 ~15:05 Dhaka (~09:05 UTC) — same symptoms (single `mkdtemp` failed; burst 0/20; `/tmp` 36,917 entries) — and cleared ~15:39 Dhaka (~09:39 UTC), ~35 min later. It killed F6's first after-loop attempt (68 s, 31 checks exit 1, discarded — not counted as verification); the two after-loops ran after the block cleared. During recurrence 2 a file-redirect wait driver proved unreliable (its probe lines never landed in its output file — file writes fail while the block is active); pipe-stdout reporting works. The exec service restarted during the wait (~15:38 Dhaka); no background process survived it, and the post-restart probe showed the block already cleared.
- **Missing:** `/tmp` holds 15,701 stale `tmp*` dirs (down from 36,917 at the recurrence peak — cause of the reduction [UNKNOWN], possibly the service restart clearing temp files); tmpfs usage unmeasured this run.
- **Dependencies:** none.
- **Test evidence:** probe run first in the audit, before any other check.
- **Security:** n/a.
- **Next action:** clean `/tmp` (hygiene item); watch for recurrence.

### M-40 · H4b — complete AGENT_TOOLS map (FOUNDER OS F3) — [VERIFIED COMPLETE] · Layer 12 · P1
- **Files:** `00-CEO-Core/permissions.py` (`AGENT_TOOLS`, 78 keys), `scripts/generate_permission_matrix.py`, `TALVENOR_PERMISSION_MATRIX.md` (78 rows, regenerated), `tests/test_permissions.py` (+3 F3 tests), `scripts/check_live_tools.py` (8 checks), `00-CEO-Core/mcp/mcp_client.py` + `check_mcp.py` (10 checks)
- **Implemented:** all 69 registry entries covered by a decided assignment. The 46 uncovered entries (45 unique classes — QAEngineer registered twice) were added as **explicit empty sets**, per the DRAFT's "Gets no tool — works in worker code" decision (rule 4): no core tool covers their work, and the gated tools stay Chief-only (rule 3) — **no new gate-request assignment was made** (the audit's OutreachDrafter suggestion would contradict the DRAFT and is a policy change, not map completion; recorded in the F3 report). The existing 33 keys are unchanged. `check_permission(None)` stays False; unknown agents stay False. The two stale docstrings (`permissions.py:22–26`, `skill_finder.py` "114" → "112") are fixed; `check_live_tools` 8/8 and `check_mcp` 10/10.
- **Missing:** nothing. The map is complete; a future registry addition needs its own table entry (pinned by test).
- **Dependencies:** none remaining (Boss's "go" for F3 given 2026-11-28 11:12).
- **Test evidence:** `tests/test_permissions.py` 6/6 (3 new F3 tests: all-69 coverage, 78 keys + no new gated assignments, 45 explicit empty sets); `permissions.py` self-test OK (asserts 78 keys); matrix rows == table keys (78 == 78); registry resolution re-run post-F3: 0 entries missing. Full pytest 277/2/1 (was 274 — +3 F3 tests); two full loops 902/908.
- **Security:** explicit-empty is stronger than deny-by-absence (an omission is now distinguishable from a decision); over-granting was controlled by following the DRAFT, not by granting tools. Default-deny unchanged; only the Chief holds the gated tools.
- **Next action:** none (complete). The policy engine (F4) can now evaluate against the finished table.

### M-35 · Event bus (FOUNDER OS F4) — [VERIFIED COMPLETE] · Layer 08 · P3
- **Files:** `00-CEO-Core/event_bus.py` (EventBus, 16 canonical types, JSONL log via `store_io`), `scripts/check_event_bus.py` (8 checks), `scripts/run_office.py` (wired: task.received/completed/failed/transition/control_halt)
- **Implemented:** in-process pub/sub + durable JSON event log (`logs/events.jsonl`, `TALVENOR_EVENT_LOG` override, lazy creation). Handler-crash isolation (recorded as `bus.handler_error`, never re-dispatched); seq from existing log count; `get_bus()`/`reset_bus()` singleton. The bus records events only — no execution path (pinned by an AST check in `check_event_bus.py`). `run_office` emits `task.received` before routing and `task.completed`/`task.failed` after; the drain emits transitions + `control_halt`.
- **Missing:** nothing in F4 scope. The workflow engine and taskboard emit through `run_office`'s paths; Command Center m12 still shows records, not a live stream — the bus now supplies the records.
- **Dependencies:** none remaining (Boss's "go" for F4 given 2026-11-28 12:09).
- **Test evidence:** `scripts/check_event_bus.py` 8/8 (emit/subscribe/log/read, handler isolation, unknown-type rejection, no-execution-path AST check, live `run_one` emitting `task.received` + `task.completed` into a temp log); `tests/test_f4.py` bus tests pass; the audit's skipped test `tests/test_phase8_worker_b.py::test_event_bus_prospect_reply` is un-skipped and passes (`prospect.reply` → reply_triage `hot_lead`, `sendable` False).
- **Security:** log-only; a handler exception cannot break a run (`_emit` never raises; the task flow is unaffected).
- **Next action:** none (complete). F5 done 2026-11-28: the 8 managers emit lifecycle/policy events on the bus (`task.received`/`task.completed`/`task.failed`, `policy.blocked`/`policy.escalated`, `approval.requested`) and review QA notifications from the store. F6 done 2026-11-28: the sandbox runs the bus on a temp log (`TALVENOR_EVENT_LOG` + `reset_bus()`), and `run_office.py` now routes `--store-dir` runs' events to `<store-dir>/events.jsonl` (the F5 D7 leak, fixed in F6).

### M-36 · Policy engine (FOUNDER OS F4) — [VERIFIED COMPLETE] · Layer 12 · P0
- **Files:** `00-CEO-Core/policy_engine.py` (`PolicyEngine.evaluate`), `scripts/check_policy_engine.py` (8 checks)
- **Implemented:** pure evaluator encoding the 2026-11-24 bounded policy decision. Rule order: (1) founder-only kinds (spend/contract/refund/payment/delete/credential/security/deploy/production) → REQUIRE_FOUNDER_APPROVAL; (2) permission-table short-circuit via `permissions.check_permission` when a core tool is named → BLOCK on denial; (3) external kinds (send/publish/upload) → ALLOW only inside a matching campaign policy (id, allowed_kinds, audience, templates, volume_per_day, frequency, restrictions, approved_by, approved_at, expires_at; all conditions must hold) else BLOCK + escalate; (4) internal kinds → ALLOW; (5) unknown kinds → REQUIRE_FOUNDER_APPROVAL. Sits BEHIND the approval gate — the gateway gained no policy method (pinned by test); it never approves an external action by itself.
- **Missing:** no campaign policy exists yet (none approved) — so external actions stay BLOCKED + escalated, exactly as designed.
- **Dependencies:** F3's completed 78-key permission table (input to the short-circuit).
- **Test evidence:** `scripts/check_policy_engine.py` 8/8; `tests/test_f4.py` policy tests pass; the audit's absence test is rewritten as `test_policy_engine_api_exists` and the skipped `test_policy_engine_execution` is un-skipped and passes.
- **Security:** fail-closed everywhere — unknown kinds require Founder approval; an expired/unapproved/over-volume/mismatched policy blocks.
- **Next action:** none (complete). A campaign policy needs Boss's separate approval before any external action can be allowed.

### M-37 · QA-failure recovery (FOUNDER OS F4) — [VERIFIED COMPLETE] · Layer 16 · P3
- **Files:** `00-CEO-Core/qa_recovery.py` (`route_for` / `create_recovery_task` / `notify_manager` / `handle_qa_failure`), `scripts/check_qa_recovery.py` (8 checks)
- **Implemented:** on a QA failure — record `qa.failed` on the event bus, create a bounded recovery task (`tasks.json`, status "recovery", type "qa_recovery"), notify the responsible manager (`tasks.json` record, status "notified" — taskboard-visible via `GET /api/tasks`; never queued, so the drain can never execute it). Routing: unsafe checks (`no_price_quoted`, `no_invented_claims`) → quarantine; missing-element checks → retry_once (attempt 0) then escalate; unknown → escalate. Notification is a recorded event + taskboard entry, NOT an email. `run_qa` itself stays pure (verdict only).
- **Missing:** nothing in F4 scope. The retry is a bounded path (one retry, then escalate) — no auto-send/publish/delete anywhere.
- **Dependencies:** event bus (M-35); tenant QA verdict (`run_qa`).
- **Test evidence:** `scripts/check_qa_recovery.py` 8/8; `tests/test_f4.py` recovery tests pass; the audit's pinned tests are rewritten — `tests/test_tenant.py::test_qa_failure_creates_recovery_task_and_notifies_manager` and `tests/test_scenarios.py::test_qa_failure_recovery_flow` (Scenario D end-to-end) both pass.
- **Security:** recovery records are never status "queued"; no external channel is touched.
- **Next action:** none (complete).

### M-41 · Data-classification check for free-tier models (Gap 5) (FOUNDER OS F4) — [VERIFIED COMPLETE] · Layers 09/12 · P0
- **Files:** `scripts/check_data_classification.py` (7 checks), `00-CEO-Core/free_only_guard.py` (`DataClassificationError`; `log_call` keeps `data_class`), `00-CEO-Core/live_brain.py` (`data_class` on the adapter + `complete()`), `00-CEO-Core/brain.py` (`_development_brain` requires `test_data_only` + constructs with `data_class="test"`)
- **Implemented:** development mode REQUIRES explicit `data_class="test"` (ValueError otherwise, also for "private"); `complete()` raises `DataClassificationError` BEFORE any provider call when the effective class is not "test" in development mode, and logs `blocked_data_class`. The check script verifies: config `test_data_only` + `free_only`; fallback chain all free-only; the construction gate; the `complete()` gate (stub 0 extra calls, `blocked_data_class` logged); no direct provider construction outside `live_brain.py` / `brain.py` / `setup_brain.py` / check scripts / tests (AST-based Call-node detection — docstrings/comments do not match); dev-brain call-log scan; `brain.py` declaration.
- **Missing:** nothing in F4 scope. The rule "never send private client data to free models" is now enforced in code, not just in policy.
- **Dependencies:** none remaining.
- **Test evidence:** `scripts/check_data_classification.py` 7/7; `tests/test_f4.py` classification tests pass (adapter construction gate, per-call refusal before any provider call, factory gate).
- **Security:** Gap 5 — the last fully open audit gap — is CLOSED. A free-tier live brain on non-test data is now blocked by construction.
- **Next action:** none (complete). Free-tier live use on non-test data still requires a separate Boss decision + a classification regime beyond this check.

### M-61 · Sandbox (FOUNDER OS F6) — [VERIFIED COMPLETE] · Layer 08 · P3
- **Files:** `00-CEO-Core/sandbox.py` (Sandbox, `run_in_sandbox`, MANAGERS table; 337 lines, stdlib only), `scripts/check_sandbox.py` (10 checks), `tests/test_f6.py` (20 tests); `scripts/run_office.py` (event-log redirect for `--store-dir`, F6 D7 fix); 8 manager files (F5 `_wiring()` path fix, 1 line each)
- **Implemented:** a Sandbox is a temp directory standing in for the real store — `<tmp>/store/tasks.json` + `approvals.json` (real shapes, empty records) + `<tmp>/events.jsonl` as the event log (`TALVENOR_EVENT_LOG` + `reset_bus()`). Inside it a bounded-runtime workflow runs as it would for real: a wired manager's `run()` policy-evaluates + emits lifecycle events to the temp log; a gated send comes back pending-approval + policy block with the record in the temp approvals only; QA failures notify + route inside the temp store (read-only review); the policy engine evaluates send → block, spend → founder-only, internal → allow. On exit the sandbox verifies the real store byte-identical, restores the env + bus, and deletes the temp dir; a workflow exception is recorded in the report AND re-raised after cleanup. Nesting is refused (fail-closed). The sandbox has no execution path (AST-pinned). `run_office.py --store-dir <temp>` now writes its events to `<temp>/events.jsonl` (real log untouched) — the F5 D7 leak is closed.
- **Missing:** nothing in F6 scope. The sandbox is in-process + temp-dir isolation (the Phase 6 model) — no container/VM/process jail is claimed. The lead chain keeps its own sandbox (not refactored); Digital/Content extension waits for their workers to be real (F7/F8).
- **Dependencies:** F4 (bus/policy/QA) + F5 (wired managers) done 2026-11-28; Boss's "go" for F6 given 2026-11-28 14:39.
- **Test evidence:** `scripts/check_sandbox.py` 10/10 (direct run + both after-loops); `tests/test_f6.py` 20 tests pass (pytest 338/0/0); two identical after-loops 953/959 full-count (926/932 F10-method, +10 = the new check); `check_specialists` 41/41 standalone; protected hashes byte-identical.
- **Security:** the sandbox never touches the real store (hash-verified before/after every run), never a live external action (policy-evaluated, no execution path), never the real event log; a gated action inside it is blocked/escalated, never executed.
- **Next action:** none (complete). Next build is F9 (Digital workers).

---

## B. PARTIALLY COMPLETED — [PARTIALLY COMPLETE]

### M-15 · Agent workforce (69 registry agents) — [PARTIALLY COMPLETE] · Layer 04 · P3
- **Files:** `01-Agency-Department/agents/agent-registry/registry.json` + `registry.md`, 57 distinct worker files, 4 shared files (`acquisition.py`, `marketing.py`, `admin.py`, `delivery.py`)
- **Implemented:** registry complete (69 EXISTING, 0 missing files); all worker/skill paths exist; 4 shared `WorkerBase` files are real coded workers.
- **Missing:** 53 emit literal `[MOCK DRAFT]`; 16 emit mock-LLM `MOCK-PLAN:` text; **0 live**; 8 dept managers not in registry; `AGENT_TOOLS` covers all 69/69 (M-40, F3).
- **Dependencies:** live brain (Boss's PC proof exists 2026-11-26; production locked); F4 (event bus/policy engine).
- **Test evidence:** `check_agent_runtime` 29/29; `check_departments` 21/21; `check_specialists` 41/41.
- **Security:** default-deny + explicit-empty table (M-40, F3).
- **Next action:** F4 (event bus/policy engine) → live-brain wiring per Boss's word.

### M-16 · Command Center display — [PARTIALLY COMPLETE] · Layer 01 · P2
- **Files:** `dashboards/command-center.html`, `dashboards/status.json`, `dashboards/ceo-report.json`, `scripts/sync_status.py`, `scripts/check_command_center.py`, `command_center/chat_gateway.py`, `command_center/event_stream.py`, `scripts/check_command_wiring.py`, `run_command_center.bat`, `scripts/brain_interpret.py`, `scripts/app_health.py`, `scripts/check_command_center_app.py`
- **Implemented:** 21/21 modules; all 14 directive §16 capabilities mapped; data contract holds (status.json + ceo-report.json + localhost:8766 taskboard only); `check_command_center` 79/79; render ALL PASS (live page). **Command Center wiring (2026-11-29, Phase 6 item 3):** m2 is LIVE — typed input → `POST /api/chat` → `chat_gateway.run_chat` → `run_office.py` subprocess (Main CEO → Chief → worker), draft-only until the gate okays, gated actions PENDING to module 11; m12 has a live event feed — a table polling `GET /api/events` every 10 s (real bus log + task + approval state, never faked). `check_command_wiring` 10/10; `tests/test_command_wiring.py` 24/24. **One-click app (2026-11-30, Phase 6 follow-up to the wiring):** `run_command_center.bat` starts the dashboard server (8765) + the taskboard server (8766), runs `scripts/app_health.py` (exit 0 both up / 1 taskboard down / 2 dashboard down), then opens the Command Center — no hand-typed command; `run_local.bat` untouched (dashboard-only); `GET /api/health` on the taskboard (`{"status": "ok", "service": "taskboard"}`); the gateway tries the live brain FIRST (`scripts/brain_interpret.py`, classification-only subprocess — never sets a gated action or gate word; mock short-circuits, no adapter, no network) and falls back to the keyword parser; unknown input clarifies, never invents; the dashboard's server-down notes now name `run_command_center.bat` (the old "Start it with run_local.bat" instruction was wrong — `run_local.bat` never started the taskboard). `check_command_center_app` 10/10; `tests/test_command_center_app.py` 24/24.
- **Missing:** m3 is a SHELL (disabled mic); m4/m8/m9/m20/m21 DISPLAY ONLY; m12's snapshot cards still show records (the live feed table below them is the stream); m10/m11 need the taskboard server; published health record is pre-F10 (suite 895/901, pytest 268, 78 checks — stale); ceo-report.json content 4 days old (generated 2026-11-24); status.json has no `generated_at` key.
- **Dependencies:** taskboard server (for m2/m10/m11/m12 live); event bus (for m12 live); live brain (for m2/m3 drafts to be more than mock — the wiring works with the mock brain in this VM; live only on Boss's PC).
- **Test evidence:** `check_command_center` 79/79 (fresh run); render harness ALL PASS, 14 PASS lines; `check_command_wiring` 10/10 (direct + two identical after-loops 993/999); live server smoke on a repo copy (port 8767): `POST /api/chat` → draft-ready + pending-approval with a real approval id, `GET /api/events` → real `task.received`/`task.completed` + pending approval, error cases 400/404, preflight 204. **One-click app:** `check_command_center_app` 10/10 (direct + two identical after-loops 1003/1009, pytest 456/0/0); live smoke on test ports 18765/18766 from a slim repo copy (`POST /api/chat` → draft-ready, `GET /api/events` → 200, `GET /api/health` → 200 `{"status": "ok"}`); the full suite's pytest section collects 456 tests (the new test file's first version shadowed `control` — `sys.path.insert(0, scripts)` made `import control` resolve to the CLI wrapper `scripts/control.py` instead of `00-CEO-Core/control.py`, circular import; fixed by appending scripts/ to `sys.path`, full suite re-run 456 passed).
- **Security:** no third-party fetch; failure banner if status.json unreadable; chat is local-only (CORS `http://localhost:8765`); `POST /api/chat` is NOT token-gated (same as `POST /api/tasks`, M-19) — the token gates only the decide action; no send/publish/spend/delete path in the new modules (scoped grep, check 8).
- **Next action:** refresh the health record after each suite run; add `generated_at` to status.json; pin the suite counting method; personality switcher (build-plan item 4) needs Boss's separate "go"; **PC verification of the one-click app** — the `.bat` on real Windows + the live-brain path in chat (both [NEEDS PC VERIFICATION], snapshot-only here).

### M-17 · 3D dashboard — [PARTIALLY COMPLETE] · Layer 01 · P2
- **Files:** `dashboards/dashboard-3d.html` (46,000 B)
- **Implemented:** fallback data current (`phase: "F2 batch 5"`, `first_mails: 163`, "Mira voice" ×3); F10 H9 data refresh verified.
- **Missing:** "Jarvis" on 21 lines (nav, "Talk to Jarvis", "JARVIS CORE" panel, sphere node, handlers); hardcoded "Phase 9" chip shows until JS replaces it; does not read status.json (baked-in `S` object); no render harness (harness crashes with `TypeError: document.querySelectorAll is not a function`).
- **Dependencies:** Boss's voice-identity decision (see M-28).
- **Test evidence:** no pass/fail verdict exists for this page.
- **Security:** n/a.
- **Next action:** rename Jarvis branding (with the voice decision); add a 3D render harness or mark the page unverified.

### M-18 · Workflow engine + queue — [PARTIALLY COMPLETE] · Layer 08 · P3
- **Files:** `00-CEO-Core/workflow_engine/` (engine, queue, scheduler, n8n_adapter, test_double, examples), `scripts/run_office.py`, `scripts/check_workflow_engine.py`
- **Implemented:** queue + scheduler + n8n adapter (test double) + example workflow (`talvenor-lead-triage.json`, no send/publish node); `run_office.py` routes CEO→Chief, `lead_chain` tasks bypass to `ChainRunner` (draft-only); drain runs each task in its own subprocess; `check_workflow_engine` 29/29.
- **Missing:** no runner attached; no event bus; no policy engine; no QA recovery; gate preservation is check-level only.
- **Dependencies:** F4 (event bus/policy engine); bridge adoption word (M-51).
- **Test evidence:** `check_workflow_engine` 29/29 (fresh loop). Note: its docstring enumerates 27 checks — the docstring count is stale or two checks are unnumbered.
- **Security:** n8n adapter refuses non-localhost base URLs; webhook secret → 401; draft workflows only.
- **Next action:** F4; bridge adoption decision.

### M-19 · Taskboard queueing — [PARTIALLY COMPLETE] · Layer 08 · P3
- **Files:** `scripts/taskboard_server.py` (21,744 B), `store/tasks.json` (1 record, done)
- **Implemented:** host guard, per-run token, id validation, decide flow with gate word, validated queueing (title/type/business/priority/idempotency), CORS restricted to `http://localhost:8765`.
- **Missing:** POST `/api/tasks` is NOT token-gated (only decide is); server not started by `run_local.bat`; server does not run tasks (queues only).
- **Dependencies:** queue runner (M-51); live brain for execution.
- **Test evidence:** `check_command_center` 79/79 covers the decide flow; `check_taskboard` 7/7.
- **Security:** localhost-only by host guard; decide fail-closed (401). The ungated POST must be a recorded conscious decision (see DECISIONS.md).
- **Next action:** record the POST-gating decision; wire the runner on Boss's word.

### M-20 · Scheduler / quiet schedules — [PARTIALLY COMPLETE] · Layer 08 · P3
- **Files:** `00-CEO-Core/quiet_schedules.py`, `scripts/run_quiet_schedules.py`, `scripts/check_quiet_schedules.py`, `store/schedules.json`
- **Implemented:** 4 job definitions, all created paused, actions restricted to `watch | report | draft`; activation requires approval; a paused job is never due; `check_quiet_schedules` 16/16.
- **Missing:** the only schedule (`taskboard-queue-watch`) is paused, 0 runs, `last_run_at` null, "no runner attached yet".
- **Dependencies:** bridge adoption word (M-51).
- **Test evidence:** `check_quiet_schedules` 16/16 (fresh loop).
- **Security:** paused-by-default is the safe default; activation requires approval.
- **Next action:** attach a runner only on Boss's word.

### M-21 · Memory & knowledge — [PARTIALLY COMPLETE] · Layer 10 · P4
- **Files:** `store/memory.json` (13 boxes / 3 entries), `skills/drawer-memory-box.md`, `00-CEO-Core/owner_memory.py`, `00-CEO-Core/skill_finder.py`
- **Implemented:** memory store works (schema `owner-memory-v1`); skill finder + 112 skills; m13 shows metadata only (no quote text).
- **Missing:** only 3 memory entries; no RAG/vector store; no retrieval beyond the finder.
- **Dependencies:** F4 (memory + intelligence depth).
- **Test evidence:** `check_memory_ledger` 19/19; `check_skills` 17/17.
- **Security:** memory hashes match F10; no PII in the audit record.
- **Next action:** grow entries through real use; RAG is a Phase 4 build, not yet scoped.

### M-22 · Digital Business division — [PARTIALLY COMPLETE] · Layer 06 · P6
- **Files:** `02-Digital-Product-Department/` (47 files): engine, sections, PA vet list (39/100), `kit-outline.md`, `gate0-status.md`, `chief_of_staff_products.py`, `gate0.py` (F7), `kit/` 6/6 DRAFT (F7), `digital_qa.py` (F9)
- **Implemented:** engine + sections; kit blueprint (6 parts, all named); Gate 0 status file; chief code fail-closes with `blocked-gate0` while the status file does not say PASSED. **F9 (2026-11-28):** the 7 section agents are now REAL deterministic workers — NEW `02-Digital-Product-Department/digital_qa.py` (standalone mechanical QA: `qa_kit()` per-part PASS/FAIL + global verdict, `qa_workers()` runs all 7 with brain=None, `qa_all()`, `workers_inventory()` static 7 REAL / 0 mock); each agent's `_draft_with_brain` wrapper removed, output is the deterministic text computed from repo files (`mock_brain: False`, no `[MOCK DRAFT]`, brain argument accepted but never called); the Chief loads `digital_qa.py` and answers a new `digital_state` type (draft-ready with Gate 0 + kit 6/6 + QA 6/6 + PA list 39/100 + workers 7 REAL + workers QA 7/7 + launch blocked + blockers), and every draft-ready result now carries `digital` (state) + `workers` (inventory). Sale/launch stay `blocked-gate0`; gated send stays PENDING.
- **Missing:** Gate 0 NOT PASSED (Polar decision pending since 2026-11-26); Gate 1 (AAHA/PetDesk review) not done; Shopify/Amazon/Etsy/eBay rails not built; no live execution (brain still mock in this VM).
- **Dependencies:** Boss's Polar approval (M-46); Gate 0 test (Boss's step).
- **Test evidence:** `check_gate` 24/24; `check_engines` 44/44 (includes this division's wrapper). **F9 (2026-11-28):** `scripts/check_digital.py` 10/10 (direct + both after-loops; negative test: a broken kit dir fails checks 6+7, exit 1 — the checker is proven, not just passing); `tests/test_f9.py` 24 tests pass (pytest 408/0/0); `check_phase7` check 5b strengthened in place (kit_qa now asserts the REAL-worker contract — mock_brain False, no `[MOCK DRAFT]`, digital + workers carried, count stays 18); two identical after-loops 983/989 full-count (956/962 F10-method, +10 = the new check). File-count correction: M-22 said 37 files (audit-time); F7 added 9 (gate0.py + kit/ 8) and F9 added 1 (digital_qa.py) — 47 now.
- **Security:** launch blocked in code until Gate 0 passes.
- **Next action:** production-readiness plan DONE 2026-11-29 (decision #15, plan only). Next: sandbox extension to Digital/Content (unblocked by F9) — needs Boss's 'go'. F9 done 2026-11-28 (Digital workers REAL). Gate 0 still needs Boss's Polar approval + test. Locked gates: Amazon gated until 5 live clients + $5K MRR; Etsy CLOSED to Bangladesh.

### M-23 · Content Factory division — [PARTIALLY COMPLETE] · Layer 07 · P7
- **Files:** `03-Content-Creation-Department/` (67 files): engine, sections, scripts, tools, ToolPilot status, YouTube upload gate, reel-factory skill
- **Implemented:** engine + sections; scripts/tools present; reel-factory skill (real footage + TTS + karaoke captions + logo end card); upload gate is manual. **F8 (2026-11-28):** the publish gate is now defined in code — NEW `03-Content-Creation-Department/content.py` (publish MANUAL, never automatic; upload stage 9 OFF, triple-gated on Boss's "upload it" + `YOUTUBE_UPLOAD_ENABLED=1` + his own YouTube credential; gate words for all 10 task types; caption rules IG 5–8 / LI 3 / FB 0–2; pipeline 13 stages REAL 0 / MOCK 10 / BLOCKED 3; channel ToolPilot @ToolPilotai69, 0 videos, Week 1 READY TO RECORD, Track 3 question undecided) + NEW `03-Content-Creation-Department/pack/` (6 standing DRAFT templates + README — weekly-plan, script, caption-pack, publish-prep checklist, performance-report, visual-plan); NEW `03-Content-Creation-Department/content_qa.py` (mechanical QA for the pack, 6/6 PASS); the Chief loads `content.py` and answers a new `content_state` type (draft-ready with the gate table + pack inventory + QA + ToolPilot status), and every draft-ready result now carries `content` (gate table) + `pack` (inventory). Publish/upload stay manual/blocked — nothing publishes, schedules, uploads, sends, spends, or deletes.
- **Missing:** no live publishing path; no analytics loop; all workers mock/draft (F8 defined the gate + pack — no worker is live).
- **Dependencies:** live brain; Boss's "post it" / "upload it" per asset (standing rule, not a build dependency).
- **Test evidence:** `check_engines` 44/44 (includes this division's wrapper). **F8 (2026-11-28):** `scripts/check_content.py` 10/10 (direct + both after-loops; negative test: a broken pack dir fails checks 6+7, exit 1 — the checker is proven, not just passing); `tests/test_f8.py` 24 tests pass (pytest 384/0/0); `check_phase7` check 5c strengthened in place (plan_weekly now also asserts the gate table + pack 6/6, count stays 18); two identical after-loops 973/979 full-count (946/952 F10-method, +10 = the new check). Counting note (Mira's re-verification): the F7-reported 963/969 was correct — the F8 builder's draft re-parse wrongly dropped `check_phase5_local` (9/9) + `check_phase6_local` (10/10) (their `PASS N/N decided checks.` format); F8 is 973/979 (946/952), +10 = `check_content`. Protected hashes byte-identical.
- **Security:** "never posts, schedules, or sends" is enforced by the display-only design + approval gates.
- **Next action:** F9 (Digital workers) after Boss's word; publishing stays manual until Boss approves otherwise.

### M-24 · Agency division — [PARTIALLY COMPLETE] · Layer 05 · P5
- **Files:** `01-Agency-Department/` (213 files): 8 departments, agent registry, engine, sections, governance, workflows, sub-agents
- **Implemented:** full structure; 8 dept managers exist; engine wrappers forward context; `check_departments` 21/21; `check_specialists` 41/41. **F5 (2026-11-28):** all 8 managers wired into the F4 runtime — shared helper `01-Agency-Department/departments/manager_wiring.py` (policy evaluation, event emission, QA review, report compilation); each manager's `run()` is now a wrapper (policy-evaluate → emit `task.received` → delegate to the unchanged `_run_draft` → attach `result["policy"]` → emit `policy.blocked`/`policy.escalated` / `approval.requested` / `task.completed` / `task.failed` by status) that never overrides the ApprovalGateway; each manager has `manager_key` (the `AGENT_TOOLS` key, `dept_sales` etc.), `review_qa_notifications()` (read-only QA-failure review routed via `qa_recovery.route_for`), and `compile_report()` (delegates to the department report).
- **Missing:** all agents mock/draft; no live execution; no client delivery path proven end-to-end; 0 clients.
- **Dependencies:** F3 (permission map), F4 (event bus/policy engine), live brain, email restart (M-45) for outreach.
- **Test evidence:** `check_engines` 44/44; `check_departments` 21/21; `check_specialists` 41/41; `check_managers` 10/10 (F5, two identical full loops 943/949); `tests/test_f5.py` 20 tests pass (pytest 318/0/0). **F6 (2026-11-28):** the sandbox runs manager tasks in isolation (`Sandbox.run_manager_task` — internal task draft-ready + policy allow, gated send pending-approval + policy block, all events in the temp log); the F5 `_wiring()` lazy-load path bug is fixed (1 line per manager: `".."` → `"..", ".."` — the computation pointed at the department folder, not `departments/`, and only worked because callers pre-loaded `sys.path`).
- **Security:** deny-by-absence; gate-request only for `gmail_send`/`n8n_trigger`.
- **Next action:** production-readiness plan (decision #15, plan only) after Boss's word; F9 done 2026-11-28 (Digital workers REAL, check_digital 10/10). M-24 stays [PARTIALLY COMPLETE] — the managers are wired and sandboxed, but the division's agents are still mock/draft and 0 clients, so the division is not complete.

### M-25 · n8n MCP integration — [PARTIALLY COMPLETE] · Layer 11 · P3
- **Files:** `~/workspace/custom-connectors/custom.n8n-mcp/` (`CONNECTOR.md`, `connector.yaml`, `bin/client.py`)
- **Implemented:** endpoint `https://talvenorai.app.n8n.cloud/mcp-server/http` (Bearer token via surrogate, no key in any file); ALLOWED_TOOLS 41 read-only; `call-tool` refuses any name outside the set; 34 write ops blocked until a task needs one + Boss approves.
- **Missing:** live connectivity [UNKNOWN] (last live verification 2026-11-25: 75 tools, 0 workflows); 0 workflows; REST API blocked on trial.
- **Dependencies:** Boss's approval for the first write op; self-hosted n8n CE for the REST path (Boss-PC step).
- **Test evidence:** file evidence only in this audit (no live calls by design).
- **Security:** read-only by construction; trial ≈1,000 executions.
- **Next action:** live re-probe when a task needs it; first workflow only with approval.

### M-26 · Vapi integration — [PARTIALLY COMPLETE] · Layer 11 · P3
- **Files:** `~/workspace/vapi-migration/` (assistant/number records), `~/workspace/talvenor-callback/`
- **Implemented:** Sophia Front Desk `9ef454a6-c815-4054-9303-7245de349f36` (GPT-4o-mini, Emma v2, nova-2 en); Sophia Callback Outbound `1587fd30-57e1-4aaf-9c93-39a0c39e450e`; phone `+19472230244` (org `1861a735`, status `activating`, 2026-11-11).
- **Missing:** live state [UNKNOWN] (file evidence only); outbound needs an imported Twilio/Vonage/Telnyx number (`phoneNumberId: FILL_AFTER_TWILIO_IMPORT`); free Vapi number cannot dial out.
- **Dependencies:** Twilio import (M-48).
- **Test evidence:** file evidence only; no live API calls in this audit.
- **Security:** no Vapi key in the repo (connector-managed).
- **Next action:** Twilio import (Boss's step), then n8n import + webhook URL.

### M-27 · MCP server — [PARTIALLY COMPLETE] · Layer 11 · P3
- **Files:** `00-CEO-Core/mcp/mcp_server.py`, `00-CEO-Core/mcp/mcp_client.py`, `00-CEO-Core/mcp/check_mcp.py`
- **Implemented:** stdio-only server, 7 mock tools, no network in MCP files; sole production `call_tool` caller (`mcp_server.py:113`).
- **Missing:** nothing (F3 Part B done: the client identifies the agent; the bad-args `isError=False` gap was the missing identification, not a server defect — the server was never changed).
- **Dependencies:** none remaining for the MCP check.
- **Test evidence:** `check_mcp` 10/10 (F3, 2026-11-28): 3 identified calls + new unidentified-denial check.
- **Security:** denials are the intended H4a behaviour; the check is stale, not the gate.
- **Next action:** none for the check; live MCP use stays per Boss's word.

### M-28 · Voice loop — [PARTIALLY COMPLETE] · Layer 03 · P2
- **Files:** `00-CEO-Core/voice/` (`loop.py`, `listen.py`, `speak.py`, `models/` 361 MB, `output/`), `00-CEO-Core/jarvis_voice.py`, `scripts/check_voice.py`
- **Implemented:** code + models present (Piper bn/en, sherpa-bn, Vosk en); Bengali Piper voice documented; gate phrase `পাঠাও` routed; $0 offline loop built + verified 2026-11-17 (per record).
- **Missing:** still Jarvis-branded end to end (`loop.py` 14 "Jarvis" / 0 "Mira"; `jarvis_voice.py`; `config.json` hierarchy[1]; 3D dashboard 21 lines); `_BN` spoken prompts are English text; `check_voice` 8/14 (piper-tts/vosk/sherpa-onnx/sounddevice not installed in this VM); loop PARKED in this VM; mic test still remaining on Boss's PC.
- **Dependencies:** Boss's voice-identity decision (F10 H9 flagged it as "the voice/loop.py decision, not F10"); PC runtimes (M-56).
- **Test evidence:** `check_voice` 8/14 (same 6 known VM-environment failures as F10).
- **Security:** voice 'send' is gated (PENDING, never executes).
- **Next action:** Boss's decision on the Jarvis→Mira rename + Bengali prompts; PC runtime check.

### M-29 · Governance & security (overall) — [PARTIALLY COMPLETE] · Layer 12 · P0
- **Files:** `00-CEO-Core/permissions.py`, `00-CEO-Core/tool_calling.py`, `00-CEO-Core/trust_gate.py`, `00-CEO-Core/human_approval_gateway.py`, `TALVENOR_PERMISSION_MATRIX.md`
- **Implemented:** default-deny (core tools), ApprovalGateway, trust gate, taskboard token, `.gitignore` + push gate, atomic writers at 5 sites + status.json.
- **Missing:** non-core tools ungoverned; Gap 5 data-classification check (M-41); no policy engine (M-36).
- **Dependencies:** F4 (policy engine + Gap 5).
- **Test evidence:** `check_live_brain` 13/13; `check_gate` 24/24; `check_push_manifest` 5/5; `check_mcp` 10/10 (F3).
- **Security:** 3 of 5 original gaps closed, 1 partial, 1 open.
- **Next action:** F4.

### M-30 · Data storage — [PARTIALLY COMPLETE] · Layer 13 · P0
- **Files:** `store/` (12 files), `00-CEO-Core/store_io.py`, `00-CEO-Core/owner_memory.py`
- **Implemented:** JSON stores work; atomic writes at the 5 sites; leads 524; ledger $0.00; tasks 1 done.
- **Missing:** no database (modular monolith by design — directive §14 forbids Redis/Postgres/Docker unless justified); division isolation is contract-only (`division_id` in 13 `.py` files; `workspace_id`/`client_id`/`store_id`/`brand_id`/`agent_id` in 0 — prior audit, not re-derived here); no `audit.log`, no `control.json` in `store/`; residual non-atomic writers (`status.html`, `skill_finder.py`, `vault.py`, `audit.py`, `honest_status.py`).
- **Dependencies:** F4 (isolation enforcement, if the policy engine is to enforce it).
- **Test evidence:** `check_memory_ledger` 19/19; hashes match F10.
- **Security:** leads protection verified (M-01); no keys in stores.
- **Next action:** F4 isolation work; hygiene for the residual writers.

### M-31 · Observability — [PARTIALLY COMPLETE] · Layer 14 · P2
- **Files:** `scripts/sync_status.py`, `dashboards/status.json`, `dashboards/status.html`, `dashboards/ceo-report.json`, `dashboards/health-record.json`, `logs/dev_brain_calls.jsonl`, `logs/skill_executions.jsonl`
- **Implemented:** sync regenerates status.json/status.html/ceo-report.json; health record published; logs append-only.
- **Missing:** health record stale (pre-F10); ceo-report.json content 4 days old; status.json has no `generated_at` key; no single canonical suite counting method (901/881/907/875 denominators); render tally differs from the prior audit's 46/46.
- **Dependencies:** none (buildable now).
- **Test evidence:** status.json mtime 2026-11-28 04:13:45 UTC (fresh); embedded health `generated_at` 2026-11-27T11:22:14Z (stale).
- **Security:** n/a.
- **Next action:** refresh health after each suite run; add `generated_at`; pin the counting method + render tally (roadmap item 8).

### M-32 · Documentation (repo docs) — [PARTIALLY COMPLETE] · Layer 18 · P2
- **Files:** `README.md`, `TALVENOR_MASTER_ARCHITECTURE.md`, `TALVENOR_CHANGELOG.md`, `BUILD-LOG.md`, `TALVENOR_PERMISSION_MATRIX.md`, `docs/` (1 file before this audit)
- **Implemented:** root architecture/changelog/build-log maintained; this audit creates the 7 master docs in `docs/`.
- **Missing:** several stale docstrings (`permissions.py:22–26`, `skill_finder.py` "114", `check_workflow_engine.py` "27"); the 19-layer architecture comparison existed only in the audit report before this audit (now `FOUNDER-OS-ARCHITECTURE.md`).
- **Dependencies:** F3 (docstring fixes).
- **Test evidence:** direct reads.
- **Security:** the stale `permissions.py` docstring contradicts the implemented default-deny — a future reader could "fix" the code to match it.
- **Next action:** F3 Part C; keep the 7 master docs updated after every build (§15 of the directive).

### M-33 · Personality system — [PARTIALLY COMPLETE] · Layer 03 · P2
- **Files:** `00-CEO-Core/personas.json`, `dashboards/command-center.html` (m4)
- **Implemented:** personas file exists; m4 Personality Switcher renders.
- **Missing:** switcher is DISPLAY ONLY ("the underlying brain does not switch"); Mira rename not applied in voice code/config (see M-28).
- **Dependencies:** live brain (switching means nothing while the brain is mock); Boss's voice-identity decision.
- **Test evidence:** code-read; m4 label in the HTML.
- **Security:** n/a.
- **Next action:** wire switching only when a live brain exists; rename with M-28.

### M-34 · Operations / backups — [PARTIALLY COMPLETE] · Layer 17 · P0
- **Files:** `run_local.bat`, `run_agency_tasks.bat`, `check_pc_env.bat`, `~/workspace/backups/f10-before-2026-11-27/` (872 files), `backups/store-20261121-204257/` (in-repo, 10 files)
- **Implemented:** F10 backup verified (hashes match; 5-file name-diff fully explained); localhost-only startup; one-click agency runner (draft-only); PC env checker.
- **Missing:** F10 report text inaccurate about the backup ("caches removed" — 236 `__pycache__` files still present); 3 zero-byte probe files left in `dashboards/`; `/tmp` hygiene (11,084 stale dirs); no automated backup schedule verified.
- **Dependencies:** none.
- **Test evidence:** backup `find` counts + hash comparisons, 2026-11-28.
- **Security:** rollback available for F10 (backup) — take a fresh backup before F3.
- **Next action:** hygiene (roadmap item 14); fresh backup before every build (directive §13).

---

## C. NOT STARTED — [NOT STARTED]

### M-38 · Gate 0 re-definition for Polar — [VERIFIED COMPLETE] · Layer 06 · P6
- **Files:** `02-Digital-Product-Department/gate0.py` (NEW, F7 — rail table + `GATE0_RULE` + fail-closed readers), `02-Digital-Product-Department/gate0-status.md` (rewritten, F7), `02-Digital-Product-Department/chief_of_staff_products.py` (loads `gate0.py`, delegates `read_gate0_status`), `scripts/check_gate0.py` (NEW, F7 — 10 checks), `tests/test_f7.py` (NEW, F7 — 22 tests)
- **Implemented:** Gate 0 re-defined in code (F7, 2026-11-28): the rail is a DECISION-GATED configuration — Polar is the verified candidate (`status: candidate`, `approved: False`, activation BLOCKED, $49 sale nets $46.05); Lemon Squeezy is DEAD (never test, never list); Gumroad is the backup; `APPROVED_RAIL = None`. Gate 0 passes only when Boss approves a rail by name AND the signup/payout test for that rail passes. No live Lemon Squeezy rail remains in the 36 scoped live files (`lemonsqueezy.com` absent; every "Lemon Squeezy" line carries DEAD) — `check_gate0` check 9 greps them.
- **Missing:** the Polar signup test itself (Boss's step, after his approval) — that is M-46, not this module.
- **Dependencies:** Boss's Polar approval (pending since 2026-11-26) for the test itself; the re-definition does not need it (Boss's "go" for F7 given 2026-11-28 ~17:49).
- **Test evidence:** `scripts/check_gate0.py` 10/10 (direct + both after-loops; negative test: a broken kit dir fails checks 6+7, exit 1 — the checker is proven, not just passing); `tests/test_f7.py` 22 tests pass (pytest 360/0/0); two identical after-loops 963/969 full-count (936/942 F10-method, +10 = the new check); protected hashes byte-identical.
- **Security:** launch/sale stay fail-closed (`blocked-gate0`) — safe as-is; no sign-up, no account created, no rail hard-coded as approved.
- **Next action:** none (complete). The test itself is M-46.

### M-39 · Vet No-Show Recovery Kit build — [VERIFIED COMPLETE] · Layer 06 · P6
- **Files:** `02-Digital-Product-Department/kit/` (NEW, F7 — 6 part files + tracker CSV + README), `02-Digital-Product-Department/kit-outline.md` (updated, F7 — delivery = approved rail, kit 6/6 DRAFT), `02-Digital-Product-Department/sections/product/agents/kit_builder.py` (reports the DRAFT kit, 6/6) + `kit_qa.py` (runs the mechanical QA items, per-part PASS/FAIL)
- **Implemented:** 6/6 parts built as DRAFT (F7, 2026-11-28): (1) Reminder Cadence Pack (T-72h/T-24h/T-2h + [NAME]/[PET]/[TIME]), (2) Same-Day Rebooking Scripts (phone + in-person), (3) Waitlist-Fill SOP (one page), (4) No-Show Log + $ Tracker (CSV sample: 10 missed, $2,000 lost, 40% recovery — recomputed), (5) Deposit / No-Show Policy Template (attorney-review note top AND bottom, "not legal advice"), (6) Front-Desk Quick Card (exactly 5 lines). KitBuilderAgent returns draft-ready 6/6; KitQAAgent runs the mechanical items — 6/6 PASS, agreeing with the check's independent re-run. No invented client/testimonial/statistic/sale; no PIMS-replacement claim; no clinical wording.
- **Missing:** Gate 1 vet-accuracy review (AAHA/PetDesk — OPEN, a human/Boss step, not code); the listing + sale/launch (need Gate 0 — M-46). The kit is DRAFT only, not for sale.
- **Dependencies:** Gate 0 passing (M-46) for listing/sale; Gate 1 review before listing.
- **Test evidence:** `scripts/check_gate0.py` checks 5–7 (Chief kit_build draft-ready 6/6 real files; kit content rules; builder + QA agree); `tests/test_f7.py` kit-content tests (tracker math, attorney note ×2, 5 lines, "Talvenor" spelling); `check_gate0` 10/10.
- **Security:** no sales path exists (sale/launch fail-closed `blocked-gate0`); the policy template is not legal advice.
- **Next action:** Gate 1 review (Boss/human) + M-46 (Polar decision + test) before any listing.

### M-42 · Live production brain — [NOT STARTED] · Layer 09 · P9
- **Files:** `00-CEO-Core/config.json` (`production_brain.mode: "mock"`, `.unlocked: false`), `00-CEO-Core/live_brain.py`
- **Implemented:** the adapter + locking mechanism exist; the brain is mock by design.
- **Missing:** production use. Locked until Boss separately authorizes.
- **Dependencies:** Boss's explicit authorization; Gap 5 (M-41) is CLOSED in F4 — free-tier live use on non-test data still needs a separate Boss decision + a classification regime beyond the check.
- **Test evidence:** `check_live_brain` 13/13 (mock mode — no live call made).
- **Security:** locked is the safe state.
- **Next action:** none until Boss authorizes; F9 plan only.

### M-43 · Division commerce rails (Shopify/Amazon/Etsy/eBay, dropshipping, POD, affiliate) — [NOT STARTED] · Layer 06 · P6
- **Files:** none in the repo for these rails.
- **Implemented:** nothing.
- **Missing:** all of it. Locked gates: Amazon gated until 5 live clients + $5K MRR; Etsy CLOSED to Bangladesh.
- **Dependencies:** 5 live clients + $5K MRR (Amazon); Gate 0 + kit (digital products).
- **Test evidence:** n/a.
- **Security:** n/a.
- **Next action:** after the agency has clients; not on the near-term roadmap.

### M-44 · 3D-dashboard render harness — [NOT STARTED] · Layer 16 · P2
- **Files:** `scripts/render_check_command_center.js` (command-center only)
- **Implemented:** nothing for the 3D page. The harness crashes on it (`TypeError: document.querySelectorAll is not a function`).
- **Missing:** a separate 3D harness, or a decision to mark the 3D page unverified.
- **Dependencies:** none.
- **Test evidence:** crash reproduced in the audit (2026-11-28).
- **Security:** n/a.
- **Next action:** build the harness or record the page as unverified (roadmap item 8).

---

## D. BLOCKED — [BLOCKED]

### M-45 · Email sending (all outreach) — [BLOCKED] · Layer 05 · P5
- **Files:** n/a (DNS + policy, not repo code)
- **Implemented:** sending code exists (mock/draft); sending itself is PAUSED since 2026-11-14.
- **Missing:** SPF lacks Gmail include, DMARC missing, DKIM unaligned; bounce 6/186 ≈ 3.2%; fix not applied on rechecks 2026-11-16/20/21.
- **Dependencies:** **Boss's DNS-panel action** (SPF `v=spf1 include:_spf.google.com include:zohomail.com ~all` on host `@`; `_dmarc` TXT `v=DMARC1; p=none; rua=mailto:contact@talvenorai.agency`; do not touch MX or the Zoho DKIM key) + his word ("check koro") to restart.
- **Test evidence:** live check (2026-11-14): From shows hello@talvenorai.agency but SPF has no Gmail include, DMARC missing, DKIM not aligned.
- **Security:** sending with broken authentication harms domain reputation; the pause is correct.
- **Next action:** Boss applies the DNS fix; then a deliverability re-check before any send. The 100-mail follow-up rule still applies per state (no state at 100; PA at 39).

### M-46 · Gate 0 test / kit launch (Polar decision) — [BLOCKED] · Layer 06 · P6
- **Files:** `02-Digital-Product-Department/gate0-status.md` ("**Status: NOT PASSED (2026-11-16; no rail approved; Lemon Squeezy DEAD; Polar candidate awaiting Boss's approval)**"), `02-Digital-Product-Department/gate0.py` (F7 — decision-gated rail table)
- **Implemented:** status file + fail-closed code + F7 re-definition (M-38) + kit 6/6 DRAFT (M-39). Launch/sale stay `blocked-gate0`.
- **Missing:** the Gate 0 test itself: Boss's Polar approval FIRST (decision pending since 2026-11-26), then the signup/payout test on the approved rail (Boss's step, ~15 min, $0). F7 did NOT presuppose the approval — it built only what does not depend on the rail.
- **Dependencies:** Boss's Polar approval, then the signup test (Boss's step).
- **Test evidence:** gate0-status.md; chief code `blocked-gate0`; `check_gate0` 10/10 (rail table: Polar candidate/BLOCKED, no rail approved).
- **Security:** n/a — the block is the safe state.
- **Next action:** Boss's Polar decision (one line); then his signup test; then Gate 1 + listing.

### M-47 · F1 PC re-verification (H7 on Boss's PC) — [BLOCKED] · Layers 09/17 · P1
- **Files:** `scripts/check_live_brain.py`, `check_pc_env.bat`, `pc-env-check.txt` (VM, 2026-11-27 18:23 — do not quote as PC state)
- **Implemented:** the local-class fix is verified here (13/13).
- **Missing:** the PC run (was 12/13 there); the checker ZIP expired 2026-11-28 18:19 Dhaka; no `pc-env-check.txt` from his PC has been received since 2026-11-26.
- **Dependencies:** Boss's PC run with the next ZIP (re-issue needed).
- **Test evidence:** VM 13/13; PC [UNKNOWN].
- **Security:** n/a.
- **Next action:** re-issue the checker ZIP; Boss runs it; record the result.

### M-48 · Twilio number import — [BLOCKED] · Layer 11 · P5
- **Files:** `~/workspace/talvenor-callback/outbound-call-payload.json` (`phoneNumberId: FILL_AFTER_TWILIO_IMPORT`)
- **Implemented:** nothing in the repo (0 hits for `TWILIO_ACCOUNT_SID`/`TWILIO_AUTH_TOKEN`/`AccountSid` in code).
- **Missing:** the imported number; then n8n import + webhook URL.
- **Dependencies:** **Boss's step** (import the number; deployment checklist: "Phone number assigned — BLOCKED (Twilio import is Boss's step)").
- **Test evidence:** grep 0 hits; callback payload placeholder.
- **Security:** no credentials in the repo (correct).
- **Next action:** Boss imports the number.

### M-49 · GitHub push of F10 + wrapper fix (28 files) — [BLOCKED] · Layer 17 · P0
- **Files:** 28 files (2 never pushed by path; 26 in older versions); sync record 132 entries, head `e0e7c382`
- **Implemented:** the push gate works (`check_push_manifest` 5/5); the snapshot is ready.
- **Missing:** the push itself.
- **Dependencies:** **Boss's separate "push koro"**; the gate must run first; generated dashboard files in the push set are a coordinator decision (they are generated runtime state).
- **Test evidence:** sync-record analysis (2026-11-28).
- **Security:** `store/leads.json` must never be in the push set (0/132 today).
- **Next action:** Boss's word; then push + verify the new head.

### M-50 · n8n REST API — [BLOCKED] · Layer 11 · P3
- **Files:** `~/workspace/custom-connectors/custom.n8n-mcp/CONNECTOR.md`
- **Implemented:** MCP server path works (verified 2026-11-25).
- **Missing:** the REST API (`/api/v1` → 404 on the Cloud free trial).
- **Dependencies:** self-hosted n8n Community Edition (Boss-PC step, F9/M12) for the permanent no-cost path.
- **Test evidence:** connector doc records the 404.
- **Security:** n/a.
- **Next action:** self-host decision; not urgent (MCP covers read-only needs).

### M-51 · Taskboard queue runner / bridge adoption — [BLOCKED] · Layer 08 · P3
- **Files:** `store/schedules.json` (`taskboard-queue-watch`, paused, 0 runs), `00-CEO-Core/workflow_engine/scheduler.py`
- **Implemented:** schedule definition exists; drain works manually (`run_office.py --drain-queue --max 2`).
- **Missing:** any runner; the bridge cron (every 10 min, max 2/run) is not attached.
- **Dependencies:** **Boss/parent word** ("no runner attached yet — bridge adoption needs Boss/parent word, not automatic").
- **Test evidence:** `store/schedules.json` + `status.json` agree (paused, runs 0, `last_run_at` null).
- **Security:** manual drain is the safe default; an attached runner must respect the approval gates.
- **Next action:** Boss's word; then attach and watch the first runs.

### M-52 · Production deployment — [BLOCKED] · Layer 17 · P9
- **Files:** n/a.
- **Implemented:** nothing is deployed; the repo is a local snapshot + a public GitHub repo (code only, no leads).
- **Missing:** everything production (by design — local-first strategy, 2026-11-24).
- **Dependencies:** all of F3/F4/F7 + Boss's per-action approval for any production step; $0 cap; production brain locked.
- **Test evidence:** n/a.
- **Security:** the block is the protection.
- **Next action:** F9 plan only, until Boss approves a production step.

---

## E. NEEDS VERIFICATION — [NEEDS VERIFICATION]

### M-53 · n8n live connectivity — [NEEDS VERIFICATION] · Layer 11 · P3
- **Files:** `~/workspace/custom-connectors/custom.n8n-mcp/`
- **Implemented:** connector + client exist; last live verification 2026-11-25 (75 tools, 0 workflows).
- **Missing:** a current live probe (no live call was made in this audit, by design).
- **Dependencies:** a task that needs n8n, or a scheduled re-probe.
- **Test evidence:** 2026-11-25 record only (3 days old at audit time).
- **Security:** read-only by construction.
- **Next action:** re-probe when a task needs it; record the date.

### M-54 · Vapi live state — [NEEDS VERIFICATION] · Layer 11 · P3
- **Files:** `~/workspace/vapi-migration/`, `~/workspace/talvenor-callback/`
- **Implemented:** assistant + number records exist (Sophia 9ef454a6 / 1587fd30, +19472230244).
- **Missing:** any live confirmation that the assistants/number still exist and are reachable.
- **Dependencies:** a live API check (needs Boss's word for the call, or a task that requires it).
- **Test evidence:** file evidence only in this audit.
- **Security:** no Vapi key in the repo.
- **Next action:** live check when a task needs it.

### M-55 · Live brain on Boss's PC (current state) — [NEEDS VERIFICATION] · Layer 09 · P2
- **Files:** `00-CEO-Core/config.json` (`development_brain.note` records the 2026-11-26 proof)
- **Implemented:** dev chain verified on his PC 2026-11-26 (probes 1.7 s, 1.9 s, 2.7 s).
- **Missing:** any probe since 2026-11-26; no `--live` run in this audit (out of scope).
- **Dependencies:** Boss's PC run.
- **Test evidence:** 2026-11-26 record only.
- **Security:** dev brain is test-data-only + free-only guard.
- **Next action:** re-probe with the next ZIP (with M-47).

### M-56 · Voice runtimes on Boss's PC — [NEEDS VERIFICATION] · Layer 03 · P2
- **Files:** `00-CEO-Core/voice/models/` (present in this VM)
- **Implemented:** model files present here; the $0 offline loop was verified 2026-11-17 (per record).
- **Missing:** whether piper-tts/vosk/sherpa-onnx/sounddevice are installed on his PC; the mic test is still remaining there.
- **Dependencies:** Boss's PC run.
- **Test evidence:** this VM `check_voice` 8/14 (packages absent here — a VM gap, not a repo defect).
- **Security:** voice 'send' is gated.
- **Next action:** PC runtime check with the next ZIP.

### M-57 · Taskboard live bind — [NEEDS VERIFICATION] · Layer 08 · P0
- **Files:** `scripts/taskboard_server.py:449–461`
- **Implemented:** host guard in code (127.0.0.1/localhost only).
- **Missing:** a live re-run (server listening on 127.0.0.1:8766 only, curl 200) — F10's prior record, not re-run in this audit (server not started).
- **Dependencies:** a live run (any session that starts the server).
- **Test evidence:** code-verified only in this audit.
- **Security:** the guard code is fail-closed (`return 2` for other hosts).
- **Next action:** re-prove on the next live run; record it.

### M-58 · Command Center live browser behaviour — [NEEDS VERIFICATION] · Layer 01 · P2
- **Files:** `dashboards/command-center.html`
- **Implemented:** 21/21 modules in the file; data contract verified by grep; render harness ALL PASS (live page, via Node stub).
- **Missing:** a live browser check (no browser was opened in this audit); the 3D page has no verdict at all (M-44).
- **Dependencies:** a live-browser session.
- **Test evidence:** file + harness evidence only. Snapshot server smoke test 2026-11-29 (repo copy, port 8767): `POST /api/chat` → draft-ready + pending-approval with a real approval id; `GET /api/events` → real events + pending approval; error cases 400/404, preflight 204. That proves the endpoints, not the browser render — the browser check is still open. One-click app (2026-11-30): live smoke on test ports 18765/18766 from a slim repo copy — dashboard `/` + taskboard `/api/health` both answer, `POST /api/chat` → draft-ready; the check's exit codes were probed live (both up 0, taskboard down 1, dashboard down 2).
- **Security:** n/a.
- **Next action:** live-browser check when a session runs `run_command_center.bat` (the one-click entry — it starts both servers and opens the Command Center; `run_local.bat` is dashboard-only).

### M-59 · "0/8 production gates" figure — [NEEDS VERIFICATION] · Layer 16 · P9
- **Files:** n/a (prior audit's figure).
- **Implemented:** carried from the 2026-11-27 audit; consistent with gate0 NOT PASSED, 0 clients, email PAUSED in status.json.
- **Missing:** re-derivation by this audit's sections (the 8 gates were not re-enumerated from files).
- **Dependencies:** a gate-by-gate enumeration in the next audit.
- **Test evidence:** prior audit only.
- **Security:** n/a.
- **Next action:** Done in part by the production-readiness plan (2026-11-29): the 8 gates are enumerated from the 2026-11-25 report §5 / 11-26 audit §16.3 with per-gate evidence. Next: the gate re-verdict (recorded 0/8 stands until it is written).

### M-60 · Full-repo secret scan — [NEEDS VERIFICATION] · Layer 12 · P0
- **Files:** whole repo.
- **Implemented:** providers config verified clean (keys only from Windows env vars); no key material found there.
- **Missing:** a full-repo scan for secrets (`.env`, `*.pem`, `*.key`, tokens) was not run in this audit.
- **Dependencies:** none — runnable now, read-only.
- **Test evidence:** partial (providers section only).
- **Security:** the public repo must never contain a secret; the scan is cheap insurance.
- **Next action:** run the scan with F3 (or any next batch) and record the result.

---

*Last updated: 2026-11-28 (full fresh audit). Next update: after F3, or at the next audit. Locked gates preserved in this matrix: Amazon gated until 5 live clients + $5K MRR; Etsy CLOSED to Bangladesh; email PAUSED; Gate 0 NOT PASSED; no repo/folder rename to FOUNDER OS yet.*
