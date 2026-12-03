# Founder OS — v5 Baseline Audit

**Status:** COMPLETE — read-only audit, no repo file changed except this report
**Date:** 2026-12-02 (audit run 16:22–17:05 UTC; environment: Linux VM, see §0.1)
**Source brief:** `~/workspace/unified-business-os/brief-2026-12-02-founder-os-baseline-audit-v5.md` (saved as-is)
**Auditor:** Principal Software Architect / Senior Repository Auditor (read-only mode)
**Repo audited:** `~/workspace/talvenor-master-os/` (snapshot; GitHub `msredc5-bit/Founder-os`, public, remote head `1dc7bd9eec46` per the push sync record, 148 entries — no `.git` in this snapshot, so the head could not be re-verified from here)
**Cost:** $0. Nothing installed, sent, published, spent, or deleted. No service started. No external account connected. No batch file run.

> ## 0. Corrections to the brief itself (read first)
>
> The brief contains three factual errors. They are corrected here, not silently adopted:
>
> 1. **"You have direct access to the actual local Windows project folder opened in this IDE" — WRONG.** This audit ran in a Linux VM (Ubuntu, Python 3.12.3, Node v24.22.1, npm 10.9.4, git 2.43.0) against a snapshot copy of the repo. There is no `.git` directory here, no live Windows folder, and no access to Boss's PC. Every VM value in this report is labelled as VM-only; PC facts are labelled with their verification date (2026-11-25/26) and never presented as current.
> 2. **"All 118 skill files" — WRONG as stated.** There are 118 `.md` files under `skills/` directories, but only **112 real skills** per the repo's own index/finder/doctor (`scripts/check_skills.py` — index == local registry == doctor == 112; re-verified in this audit, 17/17). The 6-file gap: 5 pointer files excluded from the index + `skills/SKILL_INDEX.md` (the index itself, not a skill). 17 skill names are duplicated across engine/section copies (same skill mirrored, e.g. `caption-writer.md` ×3, `content-planner.md` ×3); unique basenames = 98. The brief's 118 counts files, not skills.
> 3. **"v5" is stale versioning.** The repo is at Founder OS F10 + ZIP v13 (2026-12-02). The "v5" in this report's filename is the brief's label, kept only because the brief names the file.
>
> The brief's PHASE 1–5 structure was followed. The brief's READ-ONLY rules were followed, with the one exception the brief itself authorizes: this report file.

## 1. What the repo is (verified)

- **Founder OS** (formerly Talvenor Master OS), Boss Md Mainuddin's personal AI office for 3 businesses: (1) Agency — Talvenor AI Receptionist, MAIN; (2) Digital Product — Vet No-Show Recovery Kit, $49 one-time; (3) Content Creation Engine — ToolPilot @ToolPilotai69. The 136-business scope was DROPPED 2026-11-15; only these 3.
- **Snapshot size:** 730 files excluding `__pycache__`, 997 files including it (266 `__pycache__` files — both counts verified in this audit). No `.git` — this is a snapshot copy, not a checkout; `git status` cannot run here.
- **Stack:** stdlib-only Python (no `requirements.txt`, no `pyproject.toml`, no `setup.py`, no `package.json`; the single `import requests` hit in the repo is a planted test string in `tests/test_phase8_worker_b.py:974`, not a real import). JavaScript: one vendored file, `dashboards/vendor/three.min.js`. No build step, no bundler, no database.
- **Data:** JSON files in `store/` only. `store/leads.json` = 524 prospect records (list under key `leads`), sha256 `ba837980f820c4c8d38b6e32031c3fcd9e1372b28b06bbd47eca74e06c4b165d` (verified byte-identical in this audit). `store/memory.json` = 13 boxes. `store/tasks.json` = 1 done record (booking-link verification, 2026-11-20). `store/approvals.json` = 0 records. `store/schedules.json` = 1 schedule (taskboard-queue-watch, paused, 0 runs, no runner attached). `store/usage_ledger.json` = caps + records (monthly_cap_usd 0.0).
- **Logs:** `logs/` = 166 MB total. `logs/skill_executions.jsonl` = 158 MB and growing unbounded (no rotation — see §7, S-7). `logs/events.jsonl` = 62,189 lines. `logs/dev_brain_calls.jsonl` = 60 lines (was 27 on 2026-11-30; check runs themselves append to it — the check scripts' offline stubs write records there; the file is a record of real runs, not a fixture).

## 2. Architecture (as built, not as briefed)

```
Boss (gate words: ok / go / post it / send / upload it)
  |
  v
00-CEO-Core — Main CEO Bot + Brain (mock) + Approval Gateway + Memory + Policy Engine + Event Bus + Sandbox
  |
  v
CENTRAL-HQ — 7 doc files (architecture layer only, no code): unified-os, shared-services, data-isolation, cross-business, 3 business wrappers
  |
  +-- 01-Agency-Department — 8 departments (Sales & Growth, Marketing, AI Engineering, Client Ops, Research & Strategy, Finance & Admin, Quality & Security, Product & Innovation), each SECTION.md + manager .py + skills + specialists + workflows; engine/ (15 workers) + sections/ (5 sections, 6 agents)
  +-- 02-Digital-Product-Department — 6 sections (research, product, sales, finance, launch, support), 7 section agents (REAL deterministic workers, F9), kit/ (6 DRAFT parts), Gate 0
  +-- 03-Content-Creation-Department — 5 sections (plan, produce, publish, analyze, growth), 10 section agents, pack/ (6 DRAFT templates), upload OFF
  |
  v
Dashboards — HUD (dashboards/index.html) + Command Center (command-center.html, 21 modules) + panels.html + dashboard-3d.html + taskboard.html
Taskboard server (scripts/taskboard_server.py, port 8766, localhost-only) + dashboard server (python -m http.server, port 8765)
```

- **Registry:** 69 agents, all status EXISTING, 0 ROLE-ONLY, 0 GAP (`01-Agency-Department/agents/agent-registry/registry.json`, generated 2026-11-22; re-verified 69 in this audit). "EXISTING" means the worker file exists — it does NOT mean live: 75 `.py` files across the repo contain the literal string `[MOCK DRAFT]` (47 department specialists + 8 department managers + 12 section agents + 10 scripts + 2 tests + rest). The 7 Digital section agents are the only REAL deterministic workers (`mock_brain: False`, verified by `check_digital.py` 10/10 in this audit). **0 agents are live** — the brain is mock in this VM and no agent has ever executed a real business action from this repo.
- **Skills:** 112 real skills (see §0.2). `00-CEO-Core/skill_finder.py` (index/finder/doctor) verified by `check_skills.py` 17/17 in this audit.
- **Brain:** `00-CEO-Core/brain.py` — `BrainFactory`, modes mock (default, $0) / development / live. Config `00-CEO-Core/config.json`: `"brain": "mock"`, `"brain_provider": "meta"`, `"brain_model": null`. Development brain (disabled in this snapshot): fallback chain `[ollama:qwen2.5-coder:1.5b, gemini:gemini-3.5-flash-lite, openrouter:openrouter/free]`. Production brain: `mode: mock`, `unlocked: false`. 8 provider slots (meta, openai, anthropic, gemini, kimi, grok, openrouter, ollama). **Policy conflict (VERIFIED in config):** OpenRouter is still in the dev fallback chain although Boss ordered "do not use" — needs his one decision (confirm the key is unset on his PC, or approve removing it from the chain). **OOM trap (VERIFIED):** `providers.ollama.models` lists `gemma4:12b` FIRST — it cannot run on an 8 GB PC (llama-server OOM crash, verified twice 2026-11-26); only `qwen2.5-coder:1.5b` is safe. Never pull or select gemma4:12b.
- **Voice:** `00-CEO-Core/voice/` — Piper TTS (bn `bn_BD-google-medium`, en `en_US-lessac-medium`) + Vosk en + sherpa-onnx bn. Models ARE in this snapshot: `voice/models/` = 361 MB total (piper 134M, sherpa-bn 120M, vosk 107M), 49 files — present here although `.gitignore` excludes them (they travel by separate ZIP, never GitHub). Voice loop (`voice/loop.py`) is standalone, not wired to chat or `run_office.py`; Command Center m3 is a SHELL; the HUD mic button is display-only. Bengali voice-prompts decision pending since 2026-11-21 (one `"পাঠাও": "send"` mapping remains). Voice check on Boss's PC (Fix 4) still awaiting his paste-back.

## 3. Entrypoints and runtime (verified by reading, not by running — no batch file was run in this audit)

| Entrypoint | What it does | State |
|---|---|---|
| `run_local.bat` | sync_status.py → `python -m http.server 8765 --bind 127.0.0.1 --directory dashboards` → opens `http://localhost:8765/` (HUD). Dashboard only; does NOT start the taskboard. | WORKING (read) — **quirk VERIFIED in the file:** line 63 opens the browser BEFORE line 66 starts the server, so the first load can be blank until one refresh. |
| `run_command_center.bat` | Ollama start-if-installed → sync_status.py → taskboard server 8766 (own window, prints per-run approval token) → dashboard server 8765 (minimized) → `app_health.py --wait 30` → opens `http://localhost:8765/`. | WORKING (read) — header comments stale: say "simple Founder Dashboard" and `http://127.0.0.1:8765/`; the actual `start` opens `localhost:8765/` (the CORS fix, browser-proven 2026-12-02). Boss ran v12's bat on 2026-12-02 21:41 (screenshot: 8765 served `GET / 200`, 8766 running); the HUD globe rendering in his browser is NOT yet confirmed by him. |
| `run_agency_tasks.bat` | Runs 3 agency tasks via `run_office.py` (content_plan, caption_write, report_compile), draft-only, output to `agency-tasks-output.txt`. | WORKING (read) — draft-only; each task ~1 min on the 1.5B model. Known limits: `WorkerBase.execute` truncates drafts to `notes[:280]`; result JSON hardcodes `"mock_brain": true`. |
| `check_pc_env.bat` | Runs `scripts/check_pc_env.py` (C1–C5), writes `pc-env-check.txt`, opens Notepad. Checks only. | WORKING (read). NOTE: the `pc-env-check.txt` in this snapshot (2026-11-29) records VM values (Python 3.12.3, `/home/hatch/...`) — it is a VM check in a PC-named file; do not quote it as PC state. |
| `scripts/run_office.py` | `--business agency\|content\|products --task <type> --input '<json>'`; `--drain-queue --max 2`. Routes CEO → Chief → worker; gated work → PENDING. | PARTIALLY WORKING — draft path real (check_engines 44/44, check_workflow_engine 29/29); queue drain is manual CLI only. The bridge cron that drains the queue lives in Muse (this VM) and does NOT reach Boss's PC, so on his PC queued tasks sit until he runs `--drain-queue` by hand. Taskboard console text is misleading for the PC on this point. |
| `scripts/taskboard_server.py` | stdlib `http.server`, `--host` default `127.0.0.1`. Endpoints: `GET /api/status`, `GET /api/health`, `GET /api/system` (CPU/RAM/disk, stdlib only), `GET /api/tasks`, `POST /api/tasks`, `DELETE /api/tasks/<id>` (QUEUED only), `GET /api/approvals`, `POST /api/approvals/decide` (per-run token, never written to a file), `POST /api/chat`, `GET /api/events` (polling JSON). CORS: exactly one origin, `http://localhost:8765`. | WORKING — check_taskboard 7/7 in this audit; real-browser render PASS (parent verification 2026-12-02, localhost → LIVE, zero JS errors). `POST /api/tasks` is NOT token-gated (localhost-only by host guard; recorded as an accepted design decision in DECISIONS.md). |
| `scripts/run_mcp_server.py` | MCP stdio server, 7 mock tools only. | PARTIALLY WORKING — code exists, tools are mock; no live MCP connection from this repo. The n8n Cloud MCP connection lives in Muse (verified 2026-11-25: 75 tools, 0 workflows, 41 read-only allowed, 34 write ops BLOCKED) — not in this repo. |
| `scripts/sync_status.py` | Reads real files (tasks, approvals, leads, memory, logs, gate0, PA list, voice) → writes `dashboards/status.json` + `dashboards/ceo-report.json`. | WORKING — with the Fix 3 guard (2026-11-30, verified present in this audit): when no CEO report is available the existing `dashboards/ceo-report.json` is KEPT, never deleted, with a loud WARNING. **Staleness:** `dashboards/ceo-report.json` was generated 2026-11-24 (8 days old); `status.json` has NO `generated_at` key (the Nov 28 audit's R-10 recommendation was never implemented). |

## 4. Check-suite results (fresh, this VM, sequential, 2026-12-02 16:22–17:05 UTC)

Driver: `~/workspace/audit-v5-driver.py` (outside the repo), 45 check scripts (43 in `scripts/` + `00-CEO-Core/check_drawer_memory.py` + `00-CEO-Core/mcp/check_mcp.py`), each run once, sequentially, with a 900 s timeout. No check timed out. Raw log: `~/workspace/audit-v5-checks.log` (outside the repo).

| Check script | Result | Note |
|---|---|---|
| check_agent_runtime.py | 29/29 | offline, no live call |
| check_command_center.py | 79/79 | |
| check_command_center_app.py | 10/10 | |
| check_command_wiring.py | 10/10 | |
| check_content.py | 10/10 | 255 s (nested sub-checks) |
| check_data_classification.py | 7/7 | |
| check_departments.py | 21/21 | 280 s |
| check_dev_brain.py | 13/13 | mock fallback; live probes fail in VM as expected (no key, no route) |
| check_digital.py | 10/10 | 254 s |
| check_engines.py | 44/44 | |
| check_event_bus.py | 8/8 | |
| check_gate.py | 24/24 | |
| check_gate0.py | 10/10 | 247 s |
| check_live_brain.py | 13/13 | mock fallback; live probes fail in VM as expected |
| check_live_tools.py | 8/8 | no keys/tokens/URLs in live files |
| check_managers.py | 10/10 | 251 s |
| check_memory_ledger.py | 19/19 | |
| check_pc_env.py | exit 0 (no N/M) | C5: ALL voice models present (VM) |
| check_phase0.py | 8/8 | |
| check_phase1.py | 21/21 | UserWarning: ambiguous bare skill names (`caption-writer` ×3) — see §7 |
| check_phase2.py | 14/14 | |
| check_phase3.py | 19/19 | |
| check_phase4.py | 9/9 | |
| check_phase5.py | 44/44 | |
| check_phase5_local.py | 9/9 | UserWarning: ambiguous `payment-rails-checker` ×2 |
| check_phase6.py | 14/14 | |
| check_phase6_local.py | 10/10 | real store files unchanged (hashes match) |
| check_phase7.py | 18/18 | 138 s |
| check_phase7_local.py | 11/11 | |
| check_policy_engine.py | 8/8 | engine never approves execution |
| check_providers.py | 56/56 | mock mode, no live call |
| check_push_manifest.py | 5/5 | leads.json stays out of the public repo |
| check_qa_recovery.py | 8/8 | |
| check_quiet_schedules.py | 16/16 | |
| check_sandbox.py | 10/10 | 247 s |
| check_skills.py | 17/17 | index == local == doctor == 112 |
| check_specialists.py | 41/41 | 566 s |
| check_taskboard.py | 7/7 | |
| check_unified_phase2.py | 177/177 | real store unchanged by the run |
| check_unified_phase3.py | 49/49 | real store unchanged; lead store 524 / 163 intact |
| check_unified_phase4.py | 70/70 | lead store still 524 leads / 163 first mails |
| check_voice.py | **8/14 — EXIT 1** | VM-environment only (see below) |
| check_workflow_engine.py | 29/29 | offline; real n8n [NOT TESTED] |
| 00-CEO-Core/check_drawer_memory.py | 26/26 | |
| 00-CEO-Core/mcp/check_mcp.py | 10/10 | real store untouched |

**Totals (pinned F-series counting method — sum of last N/M per `scripts/check_*.py`, each once, excluding check_mcp, pytest, check_pc_env): 1003/1009.** The 6 failures are all in `check_voice.py` (see below). The two `00-CEO-Core` checks add 26/26 + 10/10 on top of that figure.

**pytest (venv, `~/workspace/phase8-pytest-venv/bin/python -m pytest tests/ -q`, 41.8 s): 454 passed, 2 failed.** Both failures are stale tests, not product bugs:
- `test_bat_starts_both_servers` asserts `run_command_center.bat` opens `http://127.0.0.1:8765/` — the CORS fix (correct, browser-proven 2026-12-02) changed it to `http://localhost:8765/`; the test was never updated (the check script `check_command_center_app.py` WAS updated; the pytest file was not — the two now disagree).
- `test_run_local_bat_untouched` asserts `run_local.bat` is byte-identical to its backup — Boss ordered the change on 2026-12-02 (run_local now opens the HUD). The test encodes "untouched" as an invariant that his order deliberately broke.
- Both need a test update, not a product fix. This audit did not edit them (read-only).

**check_voice 8/14 (the only failing suite):** FAILED: `piper-tts importable`, `vosk importable`, `sherpa-onnx importable`, `sounddevice importable (mic path)`, `gate test (TEMP): voice 'send' -> PENDING, never executes`, `scripts/voice_test.py PASS (real synth + transcribe)`. All 6 are VM-environment failures — the voice packages are not installed in this VM (they are installed on Boss's PC per VOICE-SETUP.md step 2). The identical 8/14 was recorded in the 2026-11-30 audit VM. Voice on Boss's PC is Fix 4, still awaiting his paste-back.

**Comparison with the 2026-11-30 audit (921 raw PASS lines / 49 raw FAIL lines):** the two numbers are NOT directly comparable — that audit counted raw PASS/FAIL output lines across all scripts, while this audit sums each script's final N/M once (the pinned F-series method). Per-script, every check that existed on Nov 30 still passes with the same N/M, except `check_voice` (8/14 then and now — same environment cause). No regression was found. The README's **390/391** claim is still NOT reproduced by any audit and must not be quoted as a current fact.

## 5. Classification (brief's six labels)

Rule applied: a feature is [WORKING] only if a check or a real run proves it. A file or registry entry alone never earns [WORKING]. Counts below are the items listed in §6.

| Label | Count | Items |
|---|---|---|
| [WORKING] | 20 | Approval gateway + Centre + taskboard decide; task queue; unified chat (text path); dashboard servers + HUD + Command Center display; sync_status; skill index/finder/doctor; registry 69; permission table + default-deny (core tools); event bus; policy engine; QA recovery; sandbox; memory + ledger; quiet schedules; workflow engine + queue (offline); push manifest gate; data classification; providers config (mock); brain mock + free-only guard; lead-store verification |
| [PARTIALLY WORKING] | 15 | Agent workforce; division dashboards; chat (streaming/voice/tool-activity missing); personality switcher; memory & knowledge; integration center; system health; voice loop; Digital division; Content division; n8n integration; Vapi integration; Task Center; run_office drain; repo documentation |
| [DOCUMENTATION ONLY] | 5 | CENTRAL-HQ layer; production-readiness plan; architecture docs (FOUNDER-OS-*); deployment checklist / tenant acceptance; n8n workflow docs |
| [PLANNED] | 5 | Live production brain; real personality switching; streaming chat; division-dashboard completion; Gate 6 hardening |
| [BLOCKED] | 8 | Email sending; Gate 0 / kit launch; Twilio import; n8n REST API; GitHub push of unpushed work; production deployment; commerce rails; F1 PC re-verification |
| [UNKNOWN] | 5 | Current PC state; n8n live connectivity now; Vapi live state now; "156 commits" claim; README 390/391 provenance |
| **Total classified** | **58** | |

## 6. Feature-by-feature verdicts

### [WORKING] (20)

1. **Approval gateway + Approval Centre + taskboard decide** — `ApprovalGateway` (request/approve/reject/is_approved/pending/sweep_expired, 20-min TTL) + `ApprovalCentre.decide()` + taskboard `POST /api/approvals/decide` with per-run token. Proven by check_command_center 79/79, check_command_wiring 10/10, check_taskboard 7/7, and the Nov 30 smoke test (gated send → pending-approval, worker did not run, nothing sent). The gate works; never weaken it.
2. **Task queue** — `store/tasks.json` (schema tasks-v1) + taskboard `GET/POST/DELETE /api/tasks`; 1 done record; check_taskboard 7/7.
3. **Unified chat, text path** — `command_center/chat_gateway.py` (598 lines, routing tables AST-verified against the real Chief files; gate word `ok` deliberately absent) + taskboard `POST /api/chat` + HUD TALK TO MIRA + Command Center m2. Check_wiring 10/10. Brain answers via `scripts/brain_interpret.py --answer` (mock short-circuit in this VM; live dev brain on Boss's PC only).
4. **Dashboard servers + HUD + Command Center display** — check_command_center 79/79, check_command_center_app 10/10; real-browser render PASS (parent verification 2026-12-02: localhost → LIVE, zero JS errors, globe mounts). PC frame rate unproven.
5. **sync_status** — reads real files, writes `dashboards/status.json`; Fix 3 guard verified present (§3).
6. **Skill index / finder / doctor** — 112 real skills; check_skills 17/17.
7. **Registry 69** — check_phase1 21/21; check_specialists 41/41.
8. **Permission table + default-deny (core tools)** — `AGENT_TOOLS` 78 keys, `GATED_TOOLS = {gmail_send, n8n_trigger}`; check_live_tools 8/8; check_policy_engine 8/8; check_gate 24/24. Caveat: default-deny covers the 9 core tools only (see §7, S-2).
9. **Event bus** — check_event_bus 8/8 (`run_office run_one()` emits task.received + task.completed).
10. **Policy engine** — check_policy_engine 8/8; engine never approves execution; policy sits BEHIND the gate.
11. **QA recovery** — check_qa_recovery 8/8.
12. **Sandbox** — check_sandbox 10/10 (temp-dir isolation, hash-verified).
13. **Memory + ledger** — check_memory_ledger 19/19; check_drawer_memory 26/26; 13 boxes; usage ledger $0 cap as measurement.
14. **Quiet schedules** — check_quiet_schedules 16/16; 1 schedule seeded (paused, 0 runs).
15. **Workflow engine + queue (offline)** — check_workflow_engine 29/29; n8n adapter refuses non-localhost URLs; webhook secret → 401; draft workflows only. Real n8n [NOT TESTED].
16. **Push manifest gate** — check_push_manifest 5/5; refuses any manifest containing `store/leads.json`.
17. **Data classification** — check_data_classification 7/7; `brain.py` dev construction declares `data_class='test'` and refuses `test_data_only != true`. Construction-time declaration only, not a runtime content scan (see §7, S-4).
18. **Providers config** — check_providers 56/56 (mock mode, no live call); 8 provider slots, env-var names, free-only notes.
19. **Brain mock + free-only guard** — check_dev_brain 13/13; check_live_brain 13/13 (both pass by asserting graceful mock fallback — they do NOT prove live brain works; live proof exists only on Boss's PC, 2026-11-26).
20. **Lead-store verification** — check_unified_phase3 49/49; check_unified_phase4 70/70; 524 leads / 163 first mails intact; real store unchanged by the runs.

### [PARTIALLY WORKING] (15)

1. **Agent workforce** — 69 registry entries exist; 46+ return `[MOCK DRAFT]`, 16 are mock-LLM, 7 Digital workers are REAL deterministic; 0 live. Workers produce drafts; nothing executes a real business action.
2. **Division dashboards** — Command Center m7/m8/m9 exist with real state; per-division performance metrics, workspace, and reports are missing; nothing on the HUD (UI plan Stage 1–2).
3. **Chat** — text live; streaming (no SSE/WebSocket anywhere; `/api/events` is polling JSON), voice, tool activity, and task progress in chat all missing (UI plan Stage 3, 11).
4. **Personality switcher** — display-only (m4); 3 repo profiles (`mira`, `main_ceo_bot`, `chief_of_staff_agency`); HUD has zero persona UI; brief's 6 personas ≠ repo's 3 (UI plan Stage 4).
5. **Memory & knowledge** — memory, library list, activity feed real; search missing (only `roster-search` exists); no document viewer; division memory not separately viewable (UI plan Stage 5).
6. **Integration center** — honest inventory (m16/m18, 8 providers); no live probing, 0 n8n workflows, no MCP UI (UI plan Stage 9).
7. **System health** — live CPU/RAM/disk via `GET /api/system` + check totals with run dates; runtime/uptime, store health, model latency, log viewer, security panel all missing (UI plan Stage 10).
8. **Voice loop** — built 2026-11-17 (Piper + Vosk + sherpa-onnx, offline, $0), models present (361 MB); standalone, not wired to chat or `run_office.py`; mic test on Boss's PC pending (Fix 4); check_voice 8/14 in this VM (packages missing here).
9. **Digital division** — kit 6 DRAFT parts, blueprint + PA list 39/100; launch/sale BLOCKED on Gate 0 (Polar decision pending); check_digital 10/10 (sandbox only).
10. **Content division** — 13 stages: REAL 0 / MOCK 10 / BLOCKED 3; upload OFF (triple-gated: Boss's "upload it" + 2 more); publish MANUAL; check_content 10/10 (sandbox only).
11. **n8n integration** — MCP read-only verified 2026-11-25 (75 tools, 0 workflows; 41 read-only allowed, 34 write BLOCKED); REST API blocked on trial; self-hosted CE is the $0 path, not installed; adapter code exists, never connected to a live instance.
12. **Vapi integration** — Sophia live receptionist (+19472230244, org 1861a735, GPT-4o-mini, Emma voice, Deepgram nova-3) is LIVE as a service, but the repo holds only file evidence (no live probe from here); outbound needs an imported Twilio/Vonage/Telnyx number (~$1.15/mo, not imported); callback form v6 built, share blocked.
13. **Task Center** — queue + done + cancel work; running/failed never observed live (only 1 done record exists); "waiting for approval" is not a task status (needs a task↔approval join).
14. **run_office drain** — manual CLI only; bridge cron does not reach Boss's PC (§3).
15. **Repo documentation** — extensive and mostly accurate, but stale numbers persist (see §8).

### [DOCUMENTATION ONLY] (5)

1. **CENTRAL-HQ layer** — 7 doc files; architecture layer only, no code.
2. **Production-readiness plan** — 8 gates, recorded verdict 0 of 8; plan only, no code changed (2026-11-29).
3. **Architecture docs** — `TALVENOR_MASTER_ARCHITECTURE.md` (v1.0, 2026-11-22), `docs/FOUNDER-OS-ARCHITECTURE.md` + PROGRESS / ROADMAP / CHANGELOG / RISK-REGISTER / DECISIONS / NEXT-SESSION (2026-11-28 audit set).
4. **Deployment checklist / tenant acceptance** — synthetic tenants only; deploy ALWAYS BLOCKED.
5. **n8n workflow docs** — `dashboards/n8n-wiring.md` + example workflow JSON (no send/publish node); READY NOT LIVE.

### [PLANNED] (5)

1. **Live production brain** — locked (`production_brain.unlocked: false`); needs Boss's separate authorization; Phase 4 team factory waits on it.
2. **Real personality switching** — UI plan Stage 4; needs Boss to map the brief's 6 personas onto real repo roles (no invented personas).
3. **Streaming chat** — UI plan Stage 3 (`GET /api/events/stream`, SSE, stdlib only).
4. **Division-dashboard completion** — UI plan Stages 1–2.
5. **Gate 6 hardening** — UI plan Stage 8b (unknown-tool → deny + payload sanitisation); needs its own "go".

### [BLOCKED] (8)

1. **Email sending (all outreach)** — PAUSED since 2026-11-14 (SPF lacks Gmail include, DMARC missing, DKIM unaligned; bounce 6/186 ≈ 3.2%). Restart needs Boss's DNS fix + "check koro" + campaign policy + restart word. `gmail_send` exists as CODE ONLY, gated, never executed.
2. **Gate 0 / kit launch** — Lemon Squeezy sign-ups CLOSED (dead); Polar VERIFIED as the candidate rail (Starter $0/mo, 5% + $0.50/sale; Bangladesh payout via Stripe Connect to Boss's own bank) but Boss has not approved it; account review can take up to 14 days.
3. **Twilio number import** — needed for Vapi outbound; ~$1.15/mo; not imported.
4. **n8n REST API** — blocked on free trial (404); $0 path is self-hosted CE on Boss's PC, not installed.
5. **GitHub push of unpushed work** — Fixes 1–3 edits, HUD, wiring, app, run_local change, F10 hardening: snapshot ahead of remote head `1dc7bd9eec46`; push only on Boss's "push koro", gate first.
6. **Production deployment** — 0/8 production gates; production brain locked; $0 cap; no live deployment without approval.
7. **Commerce rails** — Amazon GATED (until 5 clients + $5K MRR), Etsy CLOSED (Bangladesh), Shopify PARKED (Boss-direct), dropshipping RESEARCH-ONLY.
8. **F1 PC re-verification** — H7 was 12/13 on Boss's PC (2026-11-26); 13/13 re-verification still pending; Fix 4 + Fix 5 paste-backs outstanding.

### [UNKNOWN] (5)

1. **Current PC state** — no PC env-check since 2026-11-26; HUD render in Boss's browser unconfirmed (he ran the bat 2026-12-02 21:41; taskboard opened; globe not yet confirmed); voice runtimes + live brain current state on PC unproven; Windows/Node/npm/Git versions + disk unknown (one run of `check_pc_env.bat` on his PC closes this).
2. **n8n live connectivity now** — last verified 2026-11-25; not re-probed.
3. **Vapi live state now** — file evidence only; no live probe from this VM.
4. **"156 commits" claim** — appears in the handoff prompt, nowhere in the repo docs (grep of README.md, BUILD-LOG.md, CLAUDE.md: 0 hits); cannot verify without `.git`.
5. **README 390/391 provenance** — claimed "verified 2026-11-22", not reproduced by the 2026-11-30 audit (921/49 raw) or this audit (1003/1009 N/M); the count it came from (audit 380/381 + 10 new checks) does not match any current suite total.

## 7. Security findings

- **S-1 (HIGH) — leads.json PII in transit.** 524 prospects' emails/phones live in a snapshot that travels by ZIP download link. Mitigations in place and verified: `.gitignore` excludes it, pre-push gate 5/5 refuses it, sync record shows 0 leads pushed, hash verified byte-identical. Residual risk is procedural (the gate must run before every push) plus ZIP links are bearer links — anyone with the link can download (v13 expires 2026-12-04 22:00 Dhaka; do not forward).
- **S-2 (MEDIUM) — Gate 6 gaps (open since the Nov 28 audit).** (a) Unknown non-core tool → allow: `00-CEO-Core/permissions.py:222-235` — "A tool that is not one of the 9 [core tools] … is not governed here — it is allowed through to its own registry and gate." F10 H4a default-deny covers unidentified callers for the 9 core tools only. (b) Payload sanitisation: **zero evidence** — `grep -i sanit` over the repo returns one hit, the word "Sanity" in a docstring (`03-Content-Creation-Department/tools/hookscore.py`). Fix is UI plan Stage 8b.
- **S-3 (CLOSED by this audit) — full-repo secret scan.** Risk register R-03 ("no full-repo secret scan was run") was OPEN since Nov 28. This audit ran pattern greps over `*.py` / `*.json` / `*.md` / `*.bat` for key assignments and known token formats: **no real secrets found** (only `<redacted>` placeholders in docs and a planted test string). No `.env` files, no `.pem`, no `credentials*`, no `*.key` files anywhere in the snapshot. Keys live in Windows env vars only, by rule and by evidence. R-03 can be marked VERIFIED-clean for this snapshot; re-scan after every build.
- **S-4 (MEDIUM) — free-tier data risk.** The Gap 5 data-classification check (7/7) is a construction-time declaration (`data_class='test'`), not a runtime content scan of what is sent to a free-tier model; free-tier models may train on inputs. Live-brain use is test-data-only by policy. No private client data has ever been sent (0 clients), but the control is policy + a flag, not enforcement.
- **S-5 (LOW) — taskboard `POST /api/tasks` not token-gated.** Any local process can queue a task. Bounded by the localhost-only host guard; recorded as an accepted design decision (DECISIONS.md). Revisit if the taskboard ever leaves localhost.
- **S-6 (LOW) — approval token in screenshots.** The per-run token is printed to the taskboard console window; it was visible in Boss's 2026-12-02 screenshot. The token changes every server start, so the exposure window is one run — but screenshots of that window should not be forwarded.
- **S-7 (LOW) — unbounded logs.** `logs/` = 166 MB (`skill_executions.jsonl` 158 MB, no rotation). On an 8 GB PC with ~1.4 GB free, this grows; add rotation or a cap.
- **S-8 (LOW) — two old-named files on GitHub.** `LOCAL-RUN-BANGLA.md` and `00-CEO-Core/PROVIDERS-SETUP-BANGLA.md` still exist remotely (not in this snapshot); harmless, deletion needs Boss's separate approval.
- **S-9 (INFO) — snapshot drift.** No `.git` here, so the remote head cannot be verified from this audit; head `1dc7bd9eec46` is from the push sync record (148 entries, last push 2026-11-30). The snapshot is ahead of GitHub (Fixes 1–3, HUD, wiring, app, run_local change unpushed).
- **Positive controls verified in this audit:** localhost-only binds (`--bind 127.0.0.1`, taskboard `--host` default `127.0.0.1`); single CORS origin (`http://localhost:8765`, never broadened); per-run approval token never written to a file; atomic store writers (`store_io.py`, temp + `os.replace`) + file locking; sandbox temp-dir isolation with `shutil.rmtree` cleanup; deletion surface limited to temp-file cleanup + the Fix-3-guarded ceo-report publish (no production-path `os.remove`); `gmail_send`/`n8n_trigger` code-only with DRAFT fallback and no `subprocess.run`/`urlopen` call in `live_tools.py`; n8n adapter refuses non-localhost base URLs; email PAUSED (the pause itself is the mitigation for the broken SPF/DMARC/DKIM).

## 8. Documentation staleness (verified)

- **README.md:** still claims **390/391** (lines 160, 178, 260) — not reproduced by any audit; "First mail: 162" (line 165) — correct total is **163** (LOCAL-RUN.md already says 163); hierarchy still says "Conversation starts: Jarvis" — conflicts with Boss's 2026-11-21 order (Mira is the voice; Jarvis voice loop PARKED). README also says "Phase 0's skeleton + CEO Core + approval gateway really works" — true for the gate, but the surrounding "not a picture or a mock" overstates the system (69 agents, 0 live).
- **CLAUDE.md:** "pytest expect 230 passed" — this audit ran **454 passed / 2 failed**; "run_local.bat # 3D dashboard" — now HUD; "156 commits" does not appear (see §6, UNKNOWN-4).
- **run_command_center.bat header comments:** stale (see §3).
- **LOCAL-RUN.md:** Step 1 current (HUD), but the line ~152 diagram still says "3D Dashboard … shows the numbers".
- **docs/FOUNDER-OS-MASTER-PROGRESS.md (61 modules, Nov 28):** 22 VERIFIED COMPLETE / 20 PARTIALLY / 3 NOT STARTED / 8 BLOCKED / 8 NEEDS VERIFICATION — superseded in part by the Dec 2 builds (HUD, wiring, app, Fix 2/3); this audit re-classifies in §5–§6.
- **docs/FOUNDER-OS-NEXT-SESSION.md:** current-state block dated 2026-11-28 (pre-F10 push, pre-HUD).
- **ceo-report.json:** generated 2026-11-24, 8 days stale; regeneration undecided.
- **config.json hierarchy:** still lists "Jarvis (voice interface — call name of Main CEO Bot)" — conflicts with Boss's 2026-11-21 order; the Jarvis-vs-Mira question is open and unanswered since 2026-11-21.

## 9. Dashboard status

- **HUD `dashboards/index.html` (1,088 lines):** sidebar + top bar + AI Core Overview + Three.js globe "TALVENOR AI CORE" (vendored `three.min.js`) + Live Intelligence Feed + Approval Gate + Active Agents 6 cards + Mission Timeline + Quick Commands + System Monitor rings (live via `GET /api/system`) + Memory Insights (3 entries / 13 boxes / 3 verbatim quotes) + LLM Status 8 providers + TALK TO MIRA bar. Zero "JARVIS" (grep-verified). Some cards are hardcoded honest-state arrays (agents, LLM grid), not live reads; running tasks, division performance, budget/usage have NO HUD surface (data exists in `status.json`, no UI). Real-browser render PASS (parent verification 2026-12-02, localhost → LIVE, zero JS errors, globe mounts); PC frame rate on Ryzen 3 5300U unproven; Boss has not yet confirmed the HUD renders in his browser.
- **Command Center `dashboards/command-center.html` (1,976 lines, 21 modules m1–m21):** m2 chat LIVE via the real gateway; m12 live feed; m11 approvals live; m4 personas DISPLAY ONLY; m3 voice SHELL; m8/m9 DISPLAY ONLY; m1 claims "every number comes from the live status file".
- **panels.html (441 lines):** simple 6-panel dashboard, kept byte-identical as fallback.
- **dashboard-3d.html (727 lines):** 3D campus view, optional page.
- **taskboard.html (195 lines):** queue table + add form.
- **status.html (146 lines) + status.json (127 KB):** generated by `sync_status.py` from real files; `status.json` has no `generated_at` key.
- **Dashboards folder hygiene:** ~25 zero-byte probe/test files (`.bridge-*`, `.probe-*`, `.eperm-probe`, `t1.txt`, etc.) left from the F6/F7 sandbox and EPERM diagnostics — harmless, but clutter; a cleanup pass is due.

## 10. Recommended next development phases

1. **Stage 1 (Command Center UI plan, already drafted 2026-12-02):** HUD Founder Overview completion — Running Tasks / Division Performance / Budget & Usage panels from existing `status.json` data. One stage, one "go". (Plan: `~/workspace/unified-business-os/founder-command-center-ui-plan-DRAFT-2026-12-02.md` — awaiting Boss's approval.)
2. **Fix the two stale pytest tests** (`test_bat_starts_both_servers`, `test_run_local_bat_untouched`) — both fail only because the bats changed on Boss's verified orders (CORS fix + run_local → HUD). Test update, not a product fix; needs a "go" (this read-only audit must not edit them).
3. **Gate 6 hardening** (unknown-tool → deny + payload sanitisation) — the last open security gap in the approval path; UI plan Stage 8b; needs its own "go".
4. **Fix 4 + Fix 5 paste-backs** (voice check + lead-store check on Boss's PC) — still awaiting; they gate Stage 11 (voice hand-off) and the PC verification of the whole system.
5. **Docs refresh:** README 390/391 → fresh audit numbers with date + environment; "First mail: 162" → 163; Jarvis hierarchy lines → Mira; CLAUDE.md pytest 230 → 454; add a `generated_at` key to `status.json` (R-10); regenerate the CEO report or record the decision not to.
6. **Log rotation** for `logs/skill_executions.jsonl` (158 MB, unbounded) + a dashboards-folder cleanup of the ~25 zero-byte probe files.
7. **Push decision:** Fixes 1–3 + HUD + wiring + app + run_local change are uncommitted/unpushed (snapshot ahead of GitHub head `1dc7bd9eec46`); push only on Boss's "push koro", with the push gate first.
8. **Blocked items needing Boss (no code can close them):** email restart (DNS fix + campaign policy), Polar Gate 0 decision, Twilio number import, n8n first workflow, Bengali voice decision, Jarvis-vs-Mira naming, "push with leads" (never said).

## 11. What this audit could NOT verify (honest gaps)

- **Live brain reply in this VM:** brain is `mock` here (`config.json`). `check_dev_brain`, `check_live_brain`, and `check_providers` all PASS by asserting graceful mock fallback; their output tails show the live probes failing in this VM (invalid_api_key / URLError timed out) exactly as designed. Live-brain behavior is proven only on Boss's PC (2026-11-26: Ollama qwen2.5-coder:1.5b, 1.9 s).
- **PC behavior:** no batch file was run in this audit (read-only); `run_local.bat` / `run_command_center.bat` have never been run on Windows from here. Boss ran v12's `run_command_center.bat` on 2026-12-02 21:41 (screenshot: 8765 served `GET / 200`, 8766 running) — the HUD page itself loading in his browser is NOT yet confirmed by him, and the Three.js globe frame rate on his Ryzen 3 5300U / 8 GB PC is unproven.
- **n8n / Vapi live state now:** last verified 2026-11-25 (n8n MCP) and file evidence only (Vapi); not re-probed for this audit.
- **GitHub remote state:** no `.git` in this snapshot; remote head `1dc7bd9eec46` and the "156 commits" claim could not be verified from here.
- **Fix 4 + Fix 5:** still awaiting Boss's paste-backs (voice check + lead-store check from his PC).
- **The duplicate-skill UserWarnings** (`caption-writer` ×3, `payment-rails-checker` ×2, and 15 other duplicated names) are warnings, not failures — the finder resolves them by a documented rule (engine copy wins; 5 pointer files excluded). The duplication itself is tech debt, not a defect, but it is the reason "118 files" and "112 skills" differ.

---

*End of report. No repo file was changed to write this audit except this report file itself. $0 spent.*
