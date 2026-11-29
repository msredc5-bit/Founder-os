# FOUNDER OS — Architecture

**Created by the full fresh audit of 2026-11-28. Audit report:** `~/workspace/unified-business-os/founder-os-master-audit-2026-11-28.md`
**Status matrix:** `FOUNDER-OS-MASTER-PROGRESS.md` · **Roadmap:** `FOUNDER-OS-MASTER-ROADMAP.md`
**Note:** this describes the repository as it actually is (verified 2026-11-28), against the directive's 19-layer target. Where the target and the repo differ, the difference is stated. No duplicate modules were created to match folder names.

---

## 1. Target hierarchy (directive §5) vs reality

```
FOUNDER (Md Mainuddin)
→ MIRA (Founder-facing interface — Bengali with Boss; client copy in US English)
→ MAIN CEO (Main CEO Bot — central planning and coordination)
→ CHIEF OF STAFF (task delegation and execution coordination)
→ DIVISION MANAGERS (Agency / Digital Business / Content Factory)
→ DEPARTMENT MANAGERS (8 in the Agency division)
→ SPECIALIST AGENTS (69 registry entries)
→ WORKER AGENTS (worker code under the specialists)
```

**Reality [VERIFIED]:** the hierarchy exists as a file tree and a registry, not as a live delegation chain. `scripts/run_office.py` routes tasks CEO→Chief in code, and `lead_chain` tasks bypass to `ChainRunner` (draft-only). Every worker at the end of the chain returns a draft or mock text: 53 registry entries emit literal `[MOCK DRAFT]`, 16 emit mock-LLM `MOCK-PLAN:` text through 4 shared `WorkerBase` files. The 8 department managers exist but are NOT in the registry. Mira is the Founder-facing name (renamed 2026-11-21), but the voice code and config still say "Jarvis" (see §5).

## 2. The 19 layers — current state

| Layer | Repo location | State |
|---|---|---|
| 00 FOUNDER CORE | `00-CEO-Core/` (185 files) | Brain mock; gates; runtime; workflow engine; MCP; voice; reporting. [PARTIALLY COMPLETE] |
| 01 COMMAND CENTER | `dashboards/command-center.html` (21/21) + `dashboard-3d.html` | Display-only + shells; data contract holds. [PARTIALLY COMPLETE] |
| 02 CENTRAL INTELLIGENCE | `00-CEO-Core/main_ceo_bot.py`, chiefs, 8 dept managers | Files exist; no live chain. [PARTIALLY COMPLETE] |
| 03 AI PERSONALITY SYSTEM | `00-CEO-Core/personas.json`, m4 switcher | Switcher DISPLAY ONLY; Mira rename not applied in voice. [PARTIALLY COMPLETE] |
| 04 AGENT WORKFORCE | `01-Agency-Department/agents/agent-registry/` (69 entries) | 53 mock-draft + 16 mock-LLM; 0 live. [PARTIALLY COMPLETE] |
| 05 AGENCY DIVISION | `01-Agency-Department/` (213 files) | 8 departments; structure complete, agents mock. [PARTIALLY COMPLETE] |
| 06 DIGITAL BUSINESS DIVISION | `02-Digital-Product-Department/` (37 files) | Kit blueprint; Gate 0 NOT PASSED; kit 0/6. [PARTIALLY COMPLETE] |
| 07 CONTENT FACTORY DIVISION | `03-Content-Creation-Department/` (58 files) | Engine + tools + reel-factory skill; no live publishing. [PARTIALLY COMPLETE] |
| 08 SHARED EXECUTION ENGINE | `00-CEO-Core/workflow_engine/` + `run_office.py` + taskboard | Queue exists; no runner; no event bus. [PARTIALLY COMPLETE] |
| 09 INTELLIGENCE PROVIDERS | `01-Agency-Department/engine/workers/src/live/` (8 adapters) | Mock brain; dev chain verified on Boss's PC 2026-11-26. [PARTIALLY COMPLETE] |
| 10 MEMORY & KNOWLEDGE SYSTEM | `store/memory.json` (13 boxes / 3 entries), skill finder | 112 skills; no RAG. [PARTIALLY COMPLETE] |
| 11 INTEGRATION GATEWAY | `00-CEO-Core/mcp/`, `~/workspace/custom-connectors/custom.n8n-mcp/` | n8n MCP read-only (live [UNKNOWN]); Vapi file evidence; Twilio none. [PARTIALLY COMPLETE] |
| 12 GOVERNANCE & SECURITY | `00-CEO-Core/permissions.py`, `trust_gate.py`, `human_approval_gateway.py` | Default-deny (core); H4b 46-entry gap; Gap 5 open; no policy engine. [PARTIALLY COMPLETE] |
| 13 DATA STORAGE | `store/` (12 JSON files) | JSON stores; atomic writers at 5 sites; isolation contract-only; no DB. [PARTIALLY COMPLETE] |
| 14 OBSERVABILITY & ANALYTICS | `scripts/sync_status.py`, `dashboards/status.json`, logs | Health record stale (pre-F10); no `generated_at` in status.json. [PARTIALLY COMPLETE] |
| 15 SKILL ECOSYSTEM | `skills/`, `00-CEO-Core/skill_finder.py` | 112 real skills; finder + doctor verified; 0 `SKILL.md`. Most complete layer. [PARTIALLY COMPLETE] |
| 16 TESTING & QUALITY | `tests/` (14 files), `scripts/check_*.py` (32 scripts) | pytest 274/2/1; loop 900/907; `check_live_tools` 6/7 (stale check); `check_mcp` 6/9. [PARTIALLY COMPLETE] |
| 17 OPERATIONS | `run_local.bat`, `run_agency_tasks.bat`, `check_pc_env.bat`, backups | Localhost-only; F10 backup verified; queue watch paused. [PARTIALLY COMPLETE] |
| 18 DOCUMENTATION | `README.md`, `TALVENOR_MASTER_ARCHITECTURE.md`, `TALVENOR_CHANGELOG.md`, `BUILD-LOG.md`, `docs/` | Root docs maintained; this 7-doc set created 2026-11-28. [PARTIALLY COMPLETE] |

No layer is [VERIFIED COMPLETE] end-to-end; no layer is [NOT STARTED] outright.

## 3. Data flow (as built)

```
Boss (Bengali / taps "ok" / "post it" / "push koro")
  → Mira (this VM / main agent)
  → run_office.py --business <agency|products|content> --task <type>
      → main_ceo_bot.route_task() → Chief of Staff → dept manager → specialist worker
          → worker returns DRAFT or mock text (brain is mock in this VM)
          → gated tools (gmail_send / n8n_trigger) become ApprovalCentre records (PENDING)
          → Boss approves in the Command Center (m11) via the taskboard server (port 8766, per-run token)
  → sync_status.py regenerates dashboards/status.json + status.html + ceo-report.json
  → Command Center (port 8765, localhost-only) renders status.json / ceo-report.json
```

**What does NOT flow:** there is no event bus (m12 shows records, not a stream); no policy engine (per-action gates only); no queue runner (drain is manual CLI); no live brain in this VM (mock); no outbound send/publish/spend path that executes without Boss's word; no production deployment.

## 4. Permission model (as implemented)

- **9 core tools** (`draft_email`, `research_notes`, `draft_caption`, `draft_script`, `kit_outline_read`, `status_read`, `booking_reply`, `gmail_send`, `n8n_trigger`), governed by `AGENT_TOOLS` in `00-CEO-Core/permissions.py`.
- **33 keys** in the table: `main_ceo_bot` + `chief_of_staff_agency` + 8 `dept_*` managers + **23 registry workers**. **46 of 69 registry entries have no entry** (H4b, corrected from the F10 report's 36).
- **Default-deny (F10 H4a):** an unidentified caller gets `denied-permission` for any core tool. No legacy bypass path remains (but the module docstring at `permissions.py:22–26` still describes the old path — fix in F3).
- **Non-core tools are ungoverned** by the table (returns allow). Known, documented limitation.
- **Gated tools:** `gmail_send` / `n8n_trigger` — the Chief may only REQUEST via ApprovalGateway, never execute. Email sending is additionally PAUSED (SPF/DMARC/DKIM) and gated by the 100-mail rule.
- **Taskboard:** decide requires the per-run token (401 otherwise) + a gate word for approve; POST `/api/tasks` is NOT token-gated (localhost-only by host guard — a recorded design decision, see DECISIONS.md).
- **Sole production `call_tool` caller:** `00-CEO-Core/mcp/mcp_server.py:113` (may pass `context=None` → denied under H4a).

## 5. Known naming / numbering inconsistencies (do not "fix" by renaming files)

- **Jarvis vs Mira:** Boss renamed the assistant Elora → Mira on 2026-11-21 and ordered Bengali. The code was not renamed: `voice/loop.py` (14 "Jarvis" / 0 "Mira"), `jarvis_voice.py`, `config.json` hierarchy[1] ("Jarvis (voice interface…)"), `dashboard-3d.html` (21 lines), `voice/output/` filenames. The `_BN` spoken prompts are English text; only the gate phrase `পাঠাও` is Bengali. Fix needs Boss's decision (F10 H9 flagged it as "the voice/loop.py decision, not F10").
- **Phase numbering:** repo `config.json` phase **11** · Command Center label **"F2 batch 5"** · 3D fallback chip default **"Phase 9"** (pre-JS) · directive Phase 0–9 · local-first P0–P9 · unified-OS Phases 1–9 · FOUNDER OS Phases 1–3. F10 decision D4 kept the phase integer at 11 because readers depend on the int.
- **Suite counting:** denominators 901 (published health record, pre-F10) / 881 (F10 method) / 907 (fresh full-count) / 875 (F10 baseline) are all in circulation. Pin one method (see ROADMAP.md item 8).
- **Render tally:** prior audit 46/46 vs fresh harness 14 PASS lines (command-center.html only). Pin the tally.
- **`check_workflow_engine.py`:** docstring enumerates 27 checks; the run reports 29/29.
- **`skill_finder.py`:** docstring says "114 skill files"; the repo has 118 raw / 112 real.

## 6. What "complete" means here

Per directive §17: Implemented ≠ Tested ≠ Integrated ≠ Operational ≠ Production Ready. In this repo, most components are **Implemented + Tested** (checks pass) but **not Integrated** (no event bus, no runner, no live brain in this VM) and **not Operational** (0 clients, 0 live integrations, email PAUSED, Gate 0 NOT PASSED). Nothing is Production Ready. The status matrix (PROGRESS.md) uses the same distinction per module.

## 7. Repository layout (verified 2026-11-28)

| Path | Contents |
|---|---|
| `00-CEO-Core/` | Main CEO Bot: brain, gates, runtime, workflow engine, lead chain, MCP, voice, reporting, control, `config.json` / `pricing.json` / `personas.json` (185 files excl. cache) |
| `01-Agency-Department/` | Agency division: 8 departments, agent registry, engine, sections, governance, workflows, sub-agents (213 files) |
| `02-Digital-Product-Department/` | Digital-product division: engine, sections, PA vet list, kit outline, Gate 0 status (37 files) |
| `03-Content-Creation-Department/` | Content division: engine, sections, scripts, tools, ToolPilot status, YouTube upload gate (58 files) |
| `CENTRAL-HQ/` | Architecture-layer docs only — 7 `.md`, no code |
| `dashboards/` | Command Center + 3D dashboard + generated `status.json` / `status.html` / `ceo-report.json` / `health-record.json`, taskboard page, n8n-wiring doc, 3 zero-byte F10 probe files (junk) |
| `docs/` | This 7-doc master set + `live-brain-proof-2026-11-26.md` |
| `logs/` | `dev_brain_calls.jsonl`, `skill_executions.jsonl` (append-only) |
| `office-tasks/` | Input JSONs for the one-click runner (content-plan, caption-pack, weekly-report) |
| `reports/` | `reports/ceo/` daily + weekly + monthly, all dated 2026-11-24 |
| `scripts/` | 32 `check_*.py` + runners/servers (`run_office.py`, `taskboard_server.py`, `control.py`, `sync_status.py`, `setup_brain.py`, generators, `render_check_command_center.js`) |
| `skills/` | Top-level skill files + `SKILL_INDEX.md` |
| `store/` | JSON stores: leads (524), memory, tasks (1 done), schedules (1 paused), usage_ledger ($0.00), approvals, confirmations, goals, vault README |
| `tests/` | Pytest: 13 test files + `conftest.py` |
| Root | `README.md`, `TALVENOR_CHANGELOG.md`, `TALVENOR_MASTER_ARCHITECTURE.md`, `TALVENOR_PERMISSION_MATRIX.md`, `BUILD-LOG.md`, `LOCAL-RUN.md`, `CLAUDE.md`, 2 push plans, 3 `.bat`, `pc-env-check.txt` (VM, not Boss's PC), `.gitignore` |

*Last updated: 2026-11-28 (full fresh audit).*
