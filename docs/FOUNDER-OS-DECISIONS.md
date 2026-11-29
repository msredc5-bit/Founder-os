# FOUNDER OS — Decisions

**Decision log for the master docs set. Created 2026-11-28 by the full fresh audit. Only decisions with a recorded source are listed; nothing here is inferred as a decision without evidence. New decisions are appended at the top with a date. "Boss" = Md Mainuddin, Founder.**

---

## 2026-11-28 (this audit)

- **D-2026-11-28-01 — Full audit again (not delta).** Boss chose "Full audit again" (2026-11-28 10:13 Dhaka) over the recommended delta audit. Result: this audit + the 7 master docs. No build, no code edits, no push.
- **D-2026-11-28-02 — H4b gap is 46 entries, not 36.** The audit re-counted `AGENT_TOOLS` (33 keys, only 23 registry workers) and corrected the F10 report's arithmetic (69 − 33 = 36 was wrong). The F3 scope is 46 registry entries. Recorded as a correction, not a new decision — the F10 D2 deferral (map in F3) stands, with the corrected scope.
- **D-2026-11-28-03 — `check_live_tools` / `check_mcp` are stale checks, not broken gates.** Root cause proven: H4a default-deny writes no approvals file / denies the unidentified MCP client, so the checks fail. The gate behaves as intended. Fix direction: update the checks (F3 Part B), do not roll back the gate.
- **D-2026-11-28-04 — POST `/api/tasks` ungated is a recorded design decision.** Only `/api/approvals/decide` requires the per-run token; queueing is localhost-only by the host guard. Recorded here so it is a conscious decision, not an oversight. Revisit if the taskboard ever leaves localhost.
- **D-2026-11-28-05 — Recommended next build: F3** (AGENT_TOOLS map, 46 entries + H4a check repair + docstring fixes). Medium complexity; $0; local-only. Needs Boss's "go" — this audit recommends, it does not authorise.
- **D-2026-11-28-06 — Generated dashboard files in the push set are undecided.** `status.json` / `status.html` / `ceo-report.json` are generated runtime state and are unpushed in current form (last sync entry #130, `b46eb144`). Whether they belong in the push set at all is a coordinator decision for the push session — not decided by this audit.

## 2026-11-27 (F10 + wrapper fix)

- **D-F10-01 (Boss, ~23:28) — "ok, build F10".** Builder ran the hardening plan (baseline → backup → H1–H10). No push, no ZIP, no other phase.
- **D-F10-D1 — Typed token.** The per-run taskboard token is a typed value (not a bare string).
- **D-F10-D2 — Default-deny only in F10; the 36-agent map deferred to F3.** (Scope corrected 2026-11-28 to 46 entries — D-2026-11-28-02.) The 36-agent map in the F10 plan was deferred, not dropped.
- **D-F10-D3 — Fallback refresh included** in the F10 build.
- **D-F10-D4 — Phase label unchanged if reader-grep clean.** `config.json` phase stays the integer 11 because readers depend on the int.
- **D-F10-D5 — `run_local.bat` opens the Command Center** (not the 3D dashboard).
- **D-2026-11-27-WF (Boss, ~09:42 2026-11-28) — "Fix the 2 wrappers now".** Products + content engine wrappers take/forward `context` (mirroring agency). Verified clean the same morning (engines 44/44).
- **D-2026-11-27-NR — No repo/folder rename to FOUNDER OS yet** (Boss's F10 order), and no Agency Phase 1 change unless explicitly required and separately approved. Still in force.

## 2026-11-24 – 2026-11-26 (standing — restated for the record)

- **Approval model — bounded policy-based autonomous execution (Boss, 2026-11-24).** Internal work (research, discovery, verification, CRM, QA, monitoring, delegation, reporting) autonomous; repetitive external actions (email campaigns, scheduled publishing) ONLY inside a pre-approved campaign policy (audience, templates, volume, frequency, restrictions); outside policy = BLOCKED + escalated to Main CEO; money/contracts/refunds/deletion/credentials/security = per-action Founder approval; NOT bypass mode; email stays PAUSED during audit. LIMITED AMENDMENT to the old per-action gate rule.
- **Budget — $0 hard cap stays (Boss, 2026-11-24).** $0-works vs paid-required must be distinguished; never claim production-live without paid services.
- **Skills — verify before rebuilding (Boss, 2026-11-24).** 114 skills + loader must be functionally tested (counts, format, progressive disclosure, finder locates, runtime loads/executes correct skill, duplicates/broken refs); not complete on file counts.
- **Development strategy — LOCAL-FIRST (Boss, 2026-11-24).** Supersedes the earlier Phase 0 roadmap. Goal is NOT a production/public web app: Master OS works on Boss's local Windows PC with free LLM API + free automation; desktop/web app only later. Phases 0–9 in order, review gate after every phase, no repo change until Boss approves the plan. Dev Brain vs Production Live Brain SEPARATED.
- **Free LLM order (verified 2026-11-24):** FIRST Gemini gemini-3.5-flash-lite (free, AI Studio key, no card/billing; NEVER private client data to free models); SECOND Groq (free, needs new adapter); THIRD OpenRouter `:free` (pin `:free`, no fallback). NOT free: Mistral, Hugging Face Inference, DeepSeek.
- **NO MORE HAND-TYPED COMMANDS (Boss, 2026-11-26 ~06:30).** Boss does not run PowerShell commands by hand; the office must be operable without typed commands — talk/type → brain understands → Chief/worker drafts → gate asks ok → only then anything goes out. Step 1 built + verified the same morning (one-click runner).
- **OpenJarvis decision #1 (Boss, 2026-11-27 ~04:51) — "Install koro na".** OpenJarvis is NOT installed; only the pattern is taken. Nothing merged into Master OS; adapted pieces merge only on his per-piece ok.
- **Phase gate is literal (Boss, 2026-11-24).** Phase 1 authorised as limited dev only, stop after Phase 1 until review + explicit approval of Phase 2; an audit-ok approves the audit only, never the next phase.

## Locked facts (Boss decisions with standing force)

- **Pricing LOCKED 2026-11-12:** $547/$1,109/$1,672/mo + build $597/$1,297/$1,997; included minutes 250/600/1,000; overage $2.19/$1.85/$1.67. Never quote without Boss confirming which variant is current. All variants kept on record; new pricing is added as a dated variant, never replacing.
- **Email PAUSED since 2026-11-14** (SPF/DMARC/DKIM). Overrides the 2026-10-24 hunting blanket permission for email.
- **100-mail follow-up rule (2026-11-10):** no follow-up in a state until 100 first mails complete there (no state at 100; FL ceiling 99, PA at 39).
- **Gate 0 NOT passed.** Lemon Squeezy signup DEAD; Polar VERIFIED as the replacement but **not approved** (decision pending since 2026-11-26).
- **Amazon gated until 5 live clients + $5K MRR. Etsy CLOSED to Bangladesh.** Dental/medical PERMANENTLY EXCLUDED as targets.
- **Cold calling FULLY stopped** until a calling path is live (2026-10-16).
- **API keys in Windows environment variables only** — no `.env`, no key in any file or folder. Never put Boss's API key in a public GitHub repo.
- **`store/leads.json` LOCAL ONLY** — never to GitHub unless Boss says "push with leads".
- **Attorney review of the service agreement DEFERRED** until the first prospect is ready to pay (2026-10-05).
- **Assistant name: Mira** (renamed from Elora 2026-11-21 ~08:38, permanent). **Language: Bengali** with Boss (2026-11-21 ~08:36); client-facing copy stays polished US English; read-aloud scripts get Bengali transliteration under each English line.
- **Gate words:** `ok` = plan/asset approval; `go` = advance build phase; `post it`/`post all` = publish; `upload it` = video upload; `send`/`পাঠাও` = send; `push koro`/`push` = GitHub push. Each build phase/batch needs its own separate Founder "ok".
- **Content Production Standard LOCKED 2026-10-05** (SOP-Content-Creation.md). Brand is Talvenor only. No invented clients/testimonials/case studies/statistics. No prices, discounts, or guarantees in public content or replies.
- **Master OS end state (Boss, 2026-11-20):** his own personal AI tool — a running dashboard with the Master OS system connected, for his own use — not a public app for others to install.

*Last updated: 2026-11-28 (full fresh audit).*
