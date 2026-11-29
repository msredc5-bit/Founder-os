# FOUNDER OS — Master Roadmap

**Created by the full fresh audit of 2026-11-28. Audit report:** `~/workspace/unified-business-os/founder-os-master-audit-2026-11-28.md`
**Status matrix:** `FOUNDER-OS-MASTER-PROGRESS.md` (module IDs M-01…M-60 referenced below).
**Rule:** map historical work to these phases BY IMPLEMENTATION, not by name. Three numbering schemes collide in the records — FOUNDER OS F0–F10, local-first P0–P9 (Nov 24–25), unified-OS Phases 1–9 (Nov 24–25) plus FOUNDER OS Phases 1–3 (Nov 27) — and this roadmap's Phase 0–9 is the directive's own scheme. Do not conflate them. Do not restart completed work unnecessarily. Every phase needs Boss's separate "go" before it starts; an audit-ok approves the audit only, never the next phase.

**Current position (2026-11-30):** F10 hardening done + verified; Command Center wiring done + verified (Phase 6 item 3, 2026-11-29); one-click Command Center app done + verified (Phase 6 follow-up to the wiring, 2026-11-30); wrapper fix done + verified; snapshot 28 files ahead of GitHub (head `e0e7c382`, pre-F10) + 5 new wiring files + 5 new app files (push set 187–189); 0 clients; 0/8 production gates recorded (plan re-derived the evidence 2026-11-29 — see the plan; re-verdict pending); email PAUSED; Gate 0 NOT PASSED; $0 spent.

---

## Phase 0 — Repository Audit and Architecture Baseline — [PARTIALLY COMPLETE]

- **Historical work mapped here:** 2026-11-24 Phase 0 audit · 2026-11-26 full FOUNDER OS audit · 2026-11-27 delta audit · 2026-11-27 14-section audit (APPROVED 18:08) · **2026-11-28 this master audit + the 7 master docs**.
- **Done:** all audits executed; this audit's report + master docs; the 19-layer architecture comparison (ARCHITECTURE.md); the numbering-collision map (audit report §7).
- **Remaining:** keep the matrix/docs current after every build (directive §15); enumerate the 8 production gates from code in the next audit (M-59 — DONE by the 2026-11-29 readiness plan; the re-verdict is next); run the full-repo secret scan (M-60).
- **Dependencies:** none.
- **Next:** sandbox extension to Digital/Content (unblocked by F9) — needs Boss's "go".

## Phase 1 — Agency Core and Brain Preservation — [PARTIALLY COMPLETE]

- **Historical work mapped here:** unified-OS Phases 1–4 (Nov 24–25) · F1 env/runtime (2026-11-26) · local-first P1 (local foundation + dev brain).
- **Done:** CEO Core + Central HQ; brain mock by default; dev chain (ollama → gemini-3.5-flash-lite → openrouter/free); production brain locked; free-only guard; 8 provider adapters; `check_live_brain` 13/13, `check_dev_brain` 13/13, `check_providers` 56/56.
- **Remaining:** F1 PC re-verification — H7 on Boss's PC was 12/13; the checker ZIP expired 2026-11-28 18:19 Dhaka; no PC env-check received since 2026-11-26 (M-47, [BLOCKED] on his PC run). Live-brain state on his PC [UNKNOWN] since 2026-11-26 (M-55).
- **Dependencies:** Boss's PC run (re-issued ZIP).
- **Next:** re-issue the checker ZIP; record the PC result. This does not block F3.

## Phase 2 — Founder Command Center — [PARTIALLY COMPLETE]

- **Historical work mapped here:** F2 batches 1–3 (2026-11-26/27) · FOUNDER OS Phase 3 batches 1–2 (Command Center, 2026-11-27) · F10 H2/H3/H6/H8a/H9/D5 · local-first P2 (skill loader/finder).
- **Done:** 21/21 modules; data contract holds; `check_command_center` 79/79; render ALL PASS (command-center.html); localhost-only bind; Command Center as the default page.
- **Done (Command Center wiring, 2026-11-29, Phase 6 item 3 — no F-number):** m2 live chat (typed input → `POST /api/chat` → `chat_gateway.run_chat` → `run_office.py` subprocess; draft-only, gated actions PENDING to module 11) + m12 live event feed (`GET /api/events`, polls every 10 s); NEW `command_center/` (gateway + event stream + README), `scripts/check_command_wiring.py` 10/10, `tests/test_command_wiring.py` 24/24; two identical after-loops 993/999 (966/972 F10-method), pytest 432/0/0. Report: `~/workspace/unified-business-os/command-center-wiring-completion-report-2026-11-29.md`.
- **Done (One-click Command Center app, 2026-11-30, Phase 6 follow-up to the wiring — no F-number):** NEW `run_command_center.bat` — one double-click starts the dashboard server (8765) + the taskboard server (8766) + health check, then opens the Command Center; `run_local.bat` untouched (dashboard-only). NEW `scripts/app_health.py` (exit 0/1/2) + NEW `scripts/brain_interpret.py` (live-brain classification, subprocess; mock short-circuits); gateway brain-first with keyword fallback; taskboard `GET /api/health`; dashboard server-down notes now name `run_command_center.bat`; `scripts/check_command_center_app.py` 10/10, `tests/test_command_center_app.py` 24/24; two identical after-loops 1003/1009 (976/982 F10-method), pytest 456/0/0. Report: `~/workspace/unified-business-os/command-center-app-completion-report-2026-11-30.md`.
- **Remaining:** m3 is a SHELL (disabled mic); m4/m8/m9/m20/m21 DISPLAY ONLY; m12's snapshot cards are records (the live feed table below them is the stream); published health record is pre-F10 (stale numbers — refresh after each suite run; add a `generated_at` key to status.json); ceo-report.json content 4 days old; 3D page still Jarvis-branded on 21 lines and has no render harness; no single canonical suite counting method.
- **Dependencies:** live brain (m2/m3 drafts are mock-brain in this VM; live only on Boss's PC), event bus (m12 — done in F4, now wired), Boss's voice-identity decision (3D + voice rename).
- **Next:** health-freshness fixes (roadmap item 8 in the audit report — buildable now, bundle with F3 or any batch); personality switcher (build-plan item 4 — needs Boss's separate "go").

## Phase 3 — Agentic Execution Engine — [PARTIALLY COMPLETE] — **NEXT BUILD LIVES HERE**

- **Historical work mapped here:** workflow engine package + `run_office.py` + taskboard queue + scheduler (4 jobs, paused) · F10 H3/H4a/H5 · unified-OS Phase 4 buildable part · local-first P3 (bounded runtime + subagents).
- **Done:** queue, scheduler, n8n adapter (test double), example workflow; taskboard host guard + token + id validation; default-deny (H4a); atomic writers; `check_workflow_engine` 29/29; `check_taskboard` 7/7.
- **Done (F3, 2026-11-28):** AGENT_TOOLS map complete — 78 keys, 69/69 registry entries listed (46 entries → 45 new keys; QAEngineer is registered twice and shares one key); `check_live_tools` 8/8; `check_mcp` 10/10; docstrings fixed. Report: `~/workspace/unified-business-os/f3-completion-report-2026-11-28.md`.
- **Done (F4, 2026-11-28):** event bus (`00-CEO-Core/event_bus.py`, 16 canonical types, JSONL log; `run_office.py` emits task.received/completed/failed/transition/control_halt); policy engine (`00-CEO-Core/policy_engine.py` — internal ALLOW, external BLOCK without a campaign policy, founder-only REQUIRE_FOUNDER_APPROVAL, behind the gate); QA-failure recovery (`00-CEO-Core/qa_recovery.py` — quarantine / retry_once / escalate; recovery task + manager notification as recorded event + taskboard entry, never email); Gap 5 data-classification check (`scripts/check_data_classification.py` 7/7 — free-tier calls carry test data only, enforced in `live_brain.py`/`brain.py`). New checks: `check_event_bus` 8/8, `check_policy_engine` 8/8, `check_qa_recovery` 8/8, `check_data_classification` 7/7; pytest 298/0/0 (was 277/2/1 — +18 F4 tests, 2 un-skipped, 1 un-xfailed). Report: `~/workspace/unified-business-os/f4-completion-report-2026-11-28.md`.
- **Done (F5, 2026-11-28):** department managers' live execution wiring (audit §12 sequence) — shared `manager_wiring.py` helper; each manager's `run()` policy-evaluates + emits bus events + delegates to the unchanged draft; `review_qa_notifications()` + `compile_report()` on all 8 managers; `check_managers` 10/10; pytest 318/0/0 (was 298 — +20 F5 tests). Report: `~/workspace/unified-business-os/f5-completion-report-2026-11-28.md`.
- **Done (F6, 2026-11-28):** sandbox on the F4/F5 bounded runtime (audit §12 sequence) — NEW `00-CEO-Core/sandbox.py` (temp-store + temp event log via `TALVENOR_EVENT_LOG` + `reset_bus()`; `run_manager_task` / `run_callable` / `evaluate` / `notify_qa` / `review_qa`; real-store hash verification before/after, env + bus restore, temp-dir deletion on exit; workflow exceptions recorded + re-raised after cleanup; nesting refused fail-closed; stdlib only, no execution path); NEW `scripts/check_sandbox.py` 10/10; NEW `tests/test_f6.py` (+20 tests, pytest 338/0/0). Two fixes found by building the sandbox: `run_office.py` now routes `--store-dir` runs' events to `<store-dir>/events.jsonl` (the F5 D7 leak — Chief subprocess events went to the real log); the F5 `_wiring()` lazy-load pointed at the wrong directory (`".."` → `"..", ".."`, 1 line per manager). Scope calls: no Digital/Content extension yet (their workers are still mock drafts); the Phase 6 lead chain keeps its own sandbox. Verification: fresh baseline loop reproduced F5 exactly (943/949); two identical after-loops 953/959 full-count (926/932 F10-method, +10 = the new check), pytest 338/0/0, only failures 6 voice-environment; `check_managers` 10/10; `check_mcp` 10/10; `check_specialists` 41/41 standalone; protected hashes byte-identical. EPERM recurred a second time during the build (~15:05–15:39 Dhaka) and killed the first after-loop attempt (discarded, not counted). Report: `~/workspace/unified-business-os/f6-completion-report-2026-11-28.md`.
- **Done (F7, 2026-11-28):** Gate 0 re-defined in code + Vet No-Show Recovery Kit 6/6 DRAFT — NEW `02-Digital-Product-Department/gate0.py` (decision-gated rail table: Polar verified candidate, NOT approved, activation BLOCKED; Lemon Squeezy DEAD; Gumroad backup; `APPROVED_RAIL = None`); NEW `02-Digital-Product-Department/kit/` (6 parts + tracker CSV + README, all DRAFT); NEW `scripts/check_gate0.py` 10/10; NEW `tests/test_f7.py` (+22 tests, pytest 360/0/0). Chief loads `gate0.py`; `kit_build` → draft-ready 6/6; launch/sale stay `blocked-gate0`. Two bugs found by building: the Chief's `gate0` name shadow (fixed with the `GATE0` alias) and the `gate0-status.md` Status line losing its `**` bold markers (broke `sync_status.py`'s Gate 0 read → `check_phase4` 8/9 — fixed by restoring the bold format). One stale check updated to the F7 contract (`check_phase7` check 7: kit_build is draft-ready now, sale/launch still blocked). Verification: fresh baseline loop reproduced F6 exactly (953/959); two identical after-loops 963/969 full-count (936/942 F10-method, +10 = the new check), pytest 360/0/0, only failures 6 voice-environment; `check_specialists` 41/41 standalone; protected hashes byte-identical. Report: `~/workspace/unified-business-os/f7-completion-report-2026-11-28.md`.
- **Done (F8, 2026-11-28):** Content workers (audit §12 sequence) — NEW `03-Content-Creation-Department/content.py` (publish MANUAL, never automatic; upload stage 9 OFF, triple-gated; gate words for all 10 task types; caption rules IG 5–8 / LI 3 / FB 0–2; pipeline 13 stages REAL 0 / MOCK 10 / BLOCKED 3; channel ToolPilot @ToolPilotai69, 0 videos, Week 1 READY TO RECORD, Track 3 undecided); NEW `03-Content-Creation-Department/pack/` (6 standing DRAFT templates + README); NEW `03-Content-Creation-Department/content_qa.py` (mechanical QA, 6/6 PASS); NEW `scripts/check_content.py` 10/10; NEW `tests/test_f8.py` (+24 tests, pytest 384/0/0). Chief loads `content.py`; new `content_state` type; every draft-ready result carries `content` + `pack`; gated publish PENDING, gated upload `blocked-upload-off`. Three bugs found by building: the `toolpilot-status.md` reader missed the `- ` bullet prefix (UNKNOWN instead of NOTHING PUBLISHED); check 2 asserted "OPEN" for Track 3 where the file says "Until the answer comes"; check 9 flagged gated `upload_youtube` mentions split across lines (fixed with a ±1-line context window). One real test-order bug found by verification: the `src` package collision (Content `src.creator_workers` vs Agency `src.contracts`) broke `test_scenarios` TestScenarioC in the full suite — fixed in `tests/test_f8.py` only (module-scoped fixture evicts `src*` + removes the Content-only `sys.path` entries after this module's tests); full suite re-run 384/0/0. One stale check updated to the F8 contract (`check_phase7` check 5c now also asserts the gate table + pack 6/6, count stays 18). Counting note (Mira's re-verification): the F7-reported 963/969 was correct — the F8 draft's re-parse wrongly dropped `check_phase5_local` + `check_phase6_local` (19 checks, `PASS N/N decided checks.` format). Verification: fresh baseline loop reproduced F7 exactly (963/969); two identical after-loops 973/979 full-count (946/952 F10-method, +10 = the new check), pytest 384/0/0 post-fix (loops had 383 passed + 1 failed — the `src` collision, fixed test-only), only failures 6 voice-environment; `check_specialists` 41/41 standalone; protected hashes byte-identical. Report: `~/workspace/unified-business-os/f8-completion-report-2026-11-28.md`.
- **Done (F9, 2026-11-28):** Digital workers (audit §10 item 12, "digital-business completion") — the 7 section agents are now REAL deterministic workers (output computed from repo files, no brain call, `mock_brain: False`); NEW `02-Digital-Product-Department/digital_qa.py` (mechanical QA: `qa_kit()` 6/6 PASS agreeing with KitQAAgent, `qa_workers()` 7/7 REAL, `workers_inventory()` 7 REAL / 0 mock); NEW `scripts/check_digital.py` 10/10; NEW `tests/test_f9.py` (+24 tests, pytest 408/0/0). Chief loads `digital_qa.py`; new `digital_state` type; every draft-ready result carries `digital` + `workers`. One stale check updated to the F9 contract (`check_phase7` check 5b now asserts the REAL-worker contract, count stays 18). Verification: fresh baseline loop reproduced F8 exactly (973/979); two identical after-loops 983/989 full-count (956/962 F10-method, +10 = the new check), only failures 6 voice-environment; `check_specialists` 41/41 standalone; protected hashes byte-identical. Report: `~/workspace/unified-business-os/f9-completion-report-2026-11-28.md`.
- **Remaining:** sandbox extension to Digital/Content (unblocked by F9) — needs Boss's "go"; Polar decision; Gate 0 test.
- **Dependencies:** F3 + F4 + F5 + F6 + F7 + F8 + F9 done 2026-11-28; production-readiness plan done 2026-11-29 (decision #15). Queue runner needs Boss's word (bridge adoption).
- **Next:** **sandbox extension to Digital/Content** (needs Boss's "go"); then the gate re-verdict + F1 PC re-verification (blocked on his checker run).

## Phase 4 — Memory and Intelligence — [PARTIALLY COMPLETE]

- **Historical work mapped here:** Phase 2 memory (26/26 checks) · drawer-memory-box skill · skill finder + 112 skills · local-first P4 (task queue/scheduler/workflow engine + n8n adapter — overlaps Phase 3 by implementation).
- **Done:** `memory.json` 13 boxes / 3 entries; skill finder works (`check_skills` 17/17, `doctor()` 0 problems); `check_memory_ledger` 19/19.
- **Remaining:** only 3 memory entries; no RAG/vector store; memory depth for the Main CEO Bot.
- **Dependencies:** Gap 5 closed in F4; live use to grow entries.
- **Next:** after F4.

## Phase 5 — Agency OS Completion — [PARTIALLY COMPLETE]

- **Historical work mapped here:** unified-OS Phase 5 engines (106/106 then, 44/44 now) · 8 departments · 69-agent registry · local-first P5 (eight dept managers).
- **Done:** structure complete; engines 44/44; departments 21/21; specialists 41/41.
- **Remaining:** all agents mock/draft; no live execution; no client delivery path proven end-to-end; email restart (SPF/DMARC/DKIM — Boss's DNS fix + his word).
- **Dependencies:** F3, F4, live brain, email restart (M-45).
- **Next:** after F4; email restart is Boss's DNS step, not a build.

## Phase 6 — Digital Business OS — [NOT STARTED] (blueprint only)

- **Historical work mapped here:** kit blueprint + Gate 0 status + chief code · local-first P6 (internal workflows in sandbox).
- **Done:** kit outline (6 parts named); Gate 0 status file; chief fail-closes with `blocked-gate0`. **F7 (2026-11-28):** Gate 0 re-defined in code (decision-gated rail table, `gate0.py`); kit 6/6 built as DRAFT (`kit/`); `check_gate0` 10/10; `tests/test_f7.py` +22 tests. **F9 (2026-11-28):** the 7 section agents are REAL deterministic workers (`digital_qa.py`); `check_digital` 10/10; `tests/test_f9.py` +24 tests.
- **Remaining:** Gate 1 vet-accuracy review (OPEN, human/Boss step); listing + sale/launch (need Gate 0 — Boss's Polar approval + test); commerce rails not built.
- **Dependencies:** **Boss's Polar approval** (pending since 2026-11-26) → Gate 0 test (Boss's step) → listing.
- **Locked gates:** Amazon gated until 5 live clients + $5K MRR; Etsy CLOSED to Bangladesh.
- **Next:** Boss's Polar decision; then the signup test + Gate 1 + listing. F7 + F8 + F9 done; production-readiness plan done 2026-11-29 (decision #15); the next build is the sandbox extension.

## Phase 7 — Content Factory — [PARTIALLY COMPLETE]

- **Historical work mapped here:** content engine + sections + scripts + tools + ToolPilot status + YouTube upload gate + reel-factory skill · local-first P7 (dashboard + CEO reporting).
- **Done:** production tooling exists; reel-factory skill (real footage + TTS + karaoke + logo end card). **F8 (2026-11-28):** publish gate defined in code (`content.py` — MANUAL / upload OFF); pack 6/6 DRAFT (`pack/`); `content_qa.py` 6/6 PASS; `check_content` 10/10; `tests/test_f8.py` +24 tests.
- **Remaining:** no live publishing path; no analytics loop; all workers mock/draft (F8 defined the gate + pack — no worker is live).
- **Dependencies:** live brain; publishing stays manual ("post it" / "upload it") until Boss approves otherwise.
- **Next:** after F3/F4; content work continues in parallel via the weekly plan (Sunday 6 PM Dhaka).

## Phase 8 — Unified Ecosystem — [PARTIALLY COMPLETE] (docs only)

- **Historical work mapped here:** CENTRAL-HQ (7 docs, no code) · cross-division registry · local-first P8 (local end-to-end tests).
- **Done:** architecture-layer docs; registry covers the agency division.
- **Remaining:** no cross-division code wiring; no unified reporting beyond the weekly CEO report (content 4 days old at audit time).
- **Dependencies:** F3, F4, F7.
- **Next:** after the division phases.

## Phase 9 — Security, Evaluation and Production Readiness — [PARTIALLY COMPLETE]

- **Historical work mapped here:** F10 hardening (9/10 H-items) · test suite 933/939 · pytest 298/0/0 · local-first P9 (future migration plan only).
- **Done:** 3 of 5 gaps fully closed (1, 4, 5); gap 3 mostly closed (unknown-tool deny open); gap 2 partial (payload sanitisation unverified); H-items 9/10; backup verified; suite green.
- **Remaining:** 0/8 production gates recorded (re-verdict pending — see the 2026-11-29 readiness plan); no production deployment (by design — local-first).
- **Dependencies:** everything above; Boss's per-action approval for any production step; $0 cap.
- **Next:** gate re-verdict + F1 PC re-verification (blocked on his checker run); then the sandbox extension.

---

## Order of work (summary)

1. **F3** — AGENT_TOOLS map (46 entries) + H4a check repair + docstrings. Boss's "go" given 2026-11-28 11:12. [DONE 2026-11-28]
2. **F1 PC re-verification** — needs Boss's PC run (parallel, not a build).
3. **Push F10 + wrapper fix (28 files)** — needs Boss's "push koro".
4. **F7 — Gate 0 Polar + kit** — Boss's "go" given 2026-11-28 ~17:49. [DONE 2026-11-28]
5. **F4** — event bus + policy engine + QA recovery + Gap 5. F3 done first. Boss's "go" given 2026-11-28 12:09. [DONE 2026-11-28]
6. **F5 / F6 / F8** — agency completion, digital-business completion, unified wiring. [F5 DONE 2026-11-28; F6 DONE 2026-11-28; F7 DONE 2026-11-28; F8 DONE 2026-11-28; F9 DONE 2026-11-28; production-readiness plan DONE 2026-11-29; NEXT: sandbox extension]
7. **Production-readiness plan** (audit §10 item 13's "F9" — the F9 label now means Digital workers, done 2026-11-28; this plan is decision #15) — plan only. [DONE 2026-11-29]
8. **Hygiene (any batch):** delete 3 zero-byte `dashboards/` probe files; delete the 31 MB `.incomplete` sherpa file; fix `check_workflow_engine.py` "27 checks" docstring; reconcile the render tally; clean `/tmp`; refresh the Command Center health record after each suite run; add `generated_at` to status.json; pin one canonical suite counting method.

*Last updated: 2026-11-29 (production-readiness plan, decision #15).*
