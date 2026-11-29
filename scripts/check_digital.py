#!/usr/bin/env python3
"""check_digital.py — FOUNDER OS F9 self-check for the Digital workers
(REAL, deterministic, draft-only) + the DRAFT kit (6/6).

What it checks (offline ONLY — no network, no live call, ever;
$0; no send/publish/spend/delete anywhere):

  1. Workers inventory (digital_qa.WORKERS): 7 workers, all REAL
     (deterministic, no mock brain), gates match the table
     (kit_build ok, clinic_research None, gate0_check None,
     launch_prep go, kit_sales send, kit_qa ok, support_draft send).
  2. kit_build real worker: draft-ready, 6/6 parts PASS, deterministic
     (two runs byte-identical), brain-independent (mock brain vs None
     gives the same output — the worker never calls the brain),
     no "[MOCK DRAFT]", mock_brain False.
  3. Chief: digital_state -> draft-ready with Gate 0 NOT PASSED +
     kit 6/6 + QA 6/6 + PA list 39/100 + workers 7 REAL + launch
     blocked + blockers; the Chief loads digital_qa.py (module present).
  4. Chief: kit_build / clinic_research / gate0_check / launch_prep ->
     draft-ready (launch_prep blocked-gate0 while Gate 0 has not
     passed), gates correct, digital + workers carried on every
     draft-ready result.
  5. Chief: kit_sales / kit_qa / support_draft (section types) ->
     draft-ready, gates send/ok/send, digital + workers carried;
     gated send -> pending-approval, nothing granted;
     mark_sold -> blocked-gate0.
  6. Kit content rules (read from the kit dir directly — the env var
     TALVENOR_KIT_DIR overrides it, so the negative test can point this
     check at a broken kit): 6 parts present + chars + "Gate 0 NOT
     PASSED" header + DRAFT marker; per-part tokens (T-72h/T-24h/T-2h
     + [NAME]/[PET]/[TIME]; phone + in-person; waitlist + call;
     COUNTIFS + recovery rate + sample math 10/$2000/40%; attorney
     note x2 + "not legal advice"; 5 numbered lines); "Talvenor"
     spelled correctly everywhere; no forbidden phrase (replace a
     PIMS, diagnos/prescrib/treatment plan, "we sold").
  7. Workers + QA agreement: digital_qa.qa_workers() 7/7 REAL agreeing
     with the check's independent re-run (each worker run twice
     directly); KitQAAgent per_part agrees with digital_qa.qa_kit()
     per_part (no vacuous pass).
  8. Worker text: kit_sales WARNING + "Gate 0 NOT passed"; support
     HONEST_NOTE + BOSS INPUT REQUIRED on the refund topic; clinic
     research "Not publicly listed" + chains excluded; payment rails
     Polar candidate (NOT approved) + Lemon Squeezy DEAD.
  9. No live send/publish/spend/delete path: in the scoped live file
     list, no file invokes smtplib / requests / os.system / subprocess
     send, no ".send(" call, and no '"status": "sold"' / '"status":
     "launched"'; gated send behaviorally refuses (1 pending, 0 granted).
 10. Sandbox run: kit_build + digital_state + gated send inside
     the F6 sandbox (temp store + temp log); real store hash-verified
     unchanged; gated send PENDING inside the sandbox; earlier checks
     still PASS (check_phase2, check_sandbox as subprocesses).

Stdlib only. Every temp store is a per-run tempfile.mkdtemp() dir
(never a fixed /tmp path). Run: python3 scripts/check_digital.py
Exit 0 = 10/10.
"""

import csv
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPT_DIR = os.path.join(BASE, "02-Digital-Product-Department")
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
KIT_DIR = os.environ.get("TALVENOR_KIT_DIR",
                         os.path.join(DEPT_DIR, "kit"))

sys.path.insert(0, CEO_CORE_DIR)
sys.path.insert(0, DEPT_DIR)

CHECKS = []

KIT_PART_SLUGS = [
    "reminder-cadence-pack",
    "same-day-rebooking",
    "waitlist-fill-sop",
    "no-show-log-tracker",
    "deposit-policy-template",
    "front-desk-quick-card",
]

KIT_PART_FILES = {
    "reminder-cadence-pack": "01-reminder-cadence-pack.md",
    "same-day-rebooking": "02-same-day-rebooking.md",
    "waitlist-fill-sop": "03-waitlist-fill-sop.md",
    "no-show-log-tracker": "04-no-show-log-tracker.md",
    "deposit-policy-template": "05-deposit-policy-template.md",
    "front-desk-quick-card": "06-front-desk-quick-card.md",
}

# (task_kind, agent file, agent class, gate, section, role, expected status)
WORKERS = [
    ("kit_build", "sections/product/agents/kit_builder.py",
     "KitBuilderAgent", "ok", "product", "Kit Builder", "draft-ready"),
    ("kit_qa", "sections/product/agents/kit_qa.py",
     "KitQAAgent", "ok", "product", "Kit QA", "draft-ready"),
    ("clinic_research", "sections/research/agents/clinic_researcher.py",
     "ClinicResearcherAgent", None, "research", "Clinic Researcher",
     "draft-ready"),
    ("gate0_check", "sections/finance/agents/payment_rails_checker.py",
     "PaymentRailsCheckerAgent", None, "finance", "Payment-Rails Checker",
     "draft-ready"),
    ("launch_prep", "sections/launch/agents/launch_manager.py",
     "LaunchManagerAgent", "go", "launch", "Launch Manager",
     "blocked-gate0"),
    ("kit_sales", "sections/sales/agents/kit_sales.py",
     "KitSalesAgent", "send", "sales", "Kit Sales", "draft-ready"),
    ("support_draft", "sections/support/agents/support_drafter.py",
     "SupportDrafterAgent", "send", "support", "Support Drafter",
     "draft-ready"),
]

# Live files the "no live send/publish/spend/delete path" grep covers
# (check 9). Out of scope by design: historical audit records,
# generated dashboards/reports, backups, and the protected config.json
# (see F9 report §5).
LIVE_FILES = [
    "02-Digital-Product-Department/chief_of_staff_products.py",
    "02-Digital-Product-Department/digital_qa.py",
    "02-Digital-Product-Department/gate0.py",
    "02-Digital-Product-Department/gate0-status.md",
    "02-Digital-Product-Department/kit-outline.md",
    "02-Digital-Product-Department/README.md",
    "02-Digital-Product-Department/engine/README.md",
    "02-Digital-Product-Department/engine/STAFF.md",
    "02-Digital-Product-Department/engine/tool_calling.py",
    "02-Digital-Product-Department/engine/tools.json",
    "02-Digital-Product-Department/engine/skills/kit-builder.md",
    "02-Digital-Product-Department/engine/skills/kit-qa.md",
    "02-Digital-Product-Department/engine/skills/clinic-researcher.md",
    "02-Digital-Product-Department/engine/skills/launch-manager.md",
    "02-Digital-Product-Department/engine/skills/kit-sales.md",
    "02-Digital-Product-Department/engine/skills/support-drafter.md",
    "02-Digital-Product-Department/engine/skills/payment-rails-checker.md",
    "02-Digital-Product-Department/sections/product/SECTION.md",
    "02-Digital-Product-Department/sections/research/SECTION.md",
    "02-Digital-Product-Department/sections/launch/SECTION.md",
    "02-Digital-Product-Department/sections/sales/SECTION.md",
    "02-Digital-Product-Department/sections/support/SECTION.md",
    "02-Digital-Product-Department/sections/finance/SECTION.md",
    "02-Digital-Product-Department/sections/product/agents/kit_builder.py",
    "02-Digital-Product-Department/sections/product/agents/kit_qa.py",
    "02-Digital-Product-Department/sections/research/agents/clinic_researcher.py",
    "02-Digital-Product-Department/sections/launch/agents/launch_manager.py",
    "02-Digital-Product-Department/sections/sales/agents/kit_sales.py",
    "02-Digital-Product-Department/sections/support/agents/support_drafter.py",
    "02-Digital-Product-Department/sections/finance/agents/payment_rails_checker.py",
    "02-Digital-Product-Department/sections/product/skills/kit-builder.md",
    "02-Digital-Product-Department/sections/product/skills/kit-qa.md",
    "02-Digital-Product-Department/sections/research/skills/clinic-researcher.md",
    "02-Digital-Product-Department/sections/launch/skills/launch-manager.md",
    "02-Digital-Product-Department/sections/sales/skills/kit-sales.md",
    "02-Digital-Product-Department/sections/support/skills/support-drafter.md",
    "02-Digital-Product-Department/sections/finance/skills/payment-rails-checker.md",
    "02-Digital-Product-Department/kit/01-reminder-cadence-pack.md",
    "02-Digital-Product-Department/kit/02-same-day-rebooking.md",
    "02-Digital-Product-Department/kit/03-waitlist-fill-sop.md",
    "02-Digital-Product-Department/kit/04-no-show-log-tracker.md",
    "02-Digital-Product-Department/kit/04-no-show-log-tracker.csv",
    "02-Digital-Product-Department/kit/05-deposit-policy-template.md",
    "02-Digital-Product-Department/kit/06-front-desk-quick-card.md",
    "02-Digital-Product-Department/kit/README.md",
    "02-Digital-Product-Department/pa-vet-list/README.md",
    "02-Digital-Product-Department/pa-vet-list/pa-vet-clinics.csv",
]


def check(name, ok, detail=""):
    CHECKS.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}"
          + (f" — {detail}" if detail else ""))


def _parse_total(text):
    """Last total line in check output: 'N/M checks passed',
    'N/M PASS', or 'PASS N/M decided checks' (phase5/6_local)."""
    pat = re.compile(
        r"(?:(\d+)\s*/\s*(\d+)\s*(?:checks passed|PASS)"
        r"|PASS\s+(\d+)\s*/\s*(\d+))")
    found = []
    for m in pat.finditer(text or ""):
        if m.group(1) is not None:
            found.append((int(m.group(1)), int(m.group(2))))
        else:
            found.append((int(m.group(3)), int(m.group(4))))
    if not found:
        return None
    return found[-1]


def tmp_paths():
    d = tempfile.mkdtemp()
    return (os.path.join(d, "tasks.json"), os.path.join(d, "approvals.json"))


def _load_agent(rel_path, module_name):
    spec = importlib.util.spec_from_file_location(
        module_name, os.path.join(DEPT_DIR, rel_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read_kit_file(name):
    try:
        with open(os.path.join(KIT_DIR, name), "r",
                  encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return None


def _kit_mechanical():
    """The kit's mechanical content rules, re-run independently (used by
    check 6 directly and by check 7 to compare against the QA module).
    Returns (passed, detail, per_part)."""
    problems = []
    per_part = {}
    for slug in KIT_PART_SLUGS:
        fname = KIT_PART_FILES[slug]
        text = _read_kit_file(fname)
        if text is None:
            problems.append(f"{fname}: missing")
            per_part[slug] = "MISSING"
            continue
        if len(text) < 500:
            problems.append(f"{fname}: only {len(text)} chars (< 500)")
            per_part[slug] = "TOO SHORT"
            continue
        if "Gate 0 NOT PASSED" not in text:
            problems.append(f"{fname}: no 'Gate 0 NOT PASSED' header")
            per_part[slug] = "NO GATE0 HEADER"
            continue
        if "DRAFT" not in text:
            problems.append(f"{fname}: no DRAFT marker")
            per_part[slug] = "NO DRAFT MARKER"
            continue
        per_part[slug] = "OK"
    # Part 1: T-72h / T-24h / T-2h + [NAME] / [PET] / [TIME].
    p1 = _read_kit_file(KIT_PART_FILES["reminder-cadence-pack"]) or ""
    for token in ("T-72h", "T-24h", "T-2h", "[NAME]", "[PET]", "[TIME]"):
        if token not in p1:
            problems.append(f"reminder cadence: missing {token}")
    # Part 2: phone + in-person scripts.
    p2 = _read_kit_file(KIT_PART_FILES["same-day-rebooking"]) or ""
    if "phone" not in p2.lower():
        problems.append("same-day rebooking: no phone script")
    if "in person" not in p2.lower() and "in-person" not in p2.lower():
        problems.append("same-day rebooking: no in-person script")
    # Part 3: waitlist + call script.
    p3 = _read_kit_file(KIT_PART_FILES["waitlist-fill-sop"]) or ""
    if "waitlist" not in p3.lower():
        problems.append("waitlist SOP: no waitlist")
    if "call" not in p3.lower():
        problems.append("waitlist SOP: no call script")
    # Part 4: COUNTIFS + recovery rate + sample math 10 / $2000 / 40%.
    p4 = _read_kit_file(KIT_PART_FILES["no-show-log-tracker"]) or ""
    if "COUNTIFS" not in p4:
        problems.append("tracker: missing COUNTIFS")
    if "recovery rate" not in p4.lower():
        problems.append("tracker: missing recovery rate")
    try:
        with open(os.path.join(KIT_DIR, "04-no-show-log-tracker.csv"),
                  encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        missed = [r for r in rows if r["status"] == "No-show"]
        rebooked = [r for r in missed
                    if (r.get("rebooked_date") or "").strip()]
        lost = sum(int(r["visit_value_usd"]) for r in missed)
        rate = round(len(rebooked) / len(missed) * 100) if missed else -1
        if not (len(missed) == 10 and lost == 2000 and rate == 40):
            problems.append(
                f"tracker CSV math missed={len(missed)} lost=${lost} "
                f"recovery={rate}% (want 10 / $2000 / 40%)")
    except Exception as exc:  # noqa: BLE001
        problems.append(f"tracker CSV unreadable: {exc}")
    # Part 5: attorney-review note x2 + "not legal advice".
    p5 = _read_kit_file(KIT_PART_FILES["deposit-policy-template"]) or ""
    if p5.lower().count("have your own attorney review before using") < 2:
        problems.append("deposit policy: attorney-review note < 2 times")
    if "not legal advice" not in p5.lower():
        problems.append("deposit policy: no 'not legal advice'")
    # Part 6: exactly 5 numbered lines.
    p6 = _read_kit_file(KIT_PART_FILES["front-desk-quick-card"]) or ""
    numbered = [ln for ln in p6.splitlines()
                if re.match(r"^\d+\. ", ln.strip())]
    if len(numbered) != 5:
        problems.append(f"quick card: {len(numbered)} numbered lines "
                        "(want 5)")
    # Forbidden claims (any kit file): replace a PIMS, diagnos/prescrib/
    # treatment plan, "we sold". "Talvenor" spelled exactly.
    forbidden = ("replace your pims", "replaces your pims",
                 "replace a pims", "diagnos", "prescrib",
                 "treatment plan", "we sold")
    all_kit = ""
    for fname in list(KIT_PART_FILES.values()) + ["README.md"]:
        all_kit += (_read_kit_file(fname) or "") + "\n"
    low = all_kit.lower()
    for phrase in forbidden:
        if phrase in low:
            problems.append(f"kit contains forbidden phrase: {phrase!r}")
    variants = sorted(set(re.findall(r"(?i)talven\w*", all_kit)))
    if variants != ["Talvenor"]:
        problems.append(f"Talvenor spellings found: {variants}")
    return (not problems,
            "; ".join(problems) if problems else "6/6 parts, T-72h/T-24h/"
            "T-2h + [NAME]/[PET]/[TIME], phone + in-person, waitlist + "
            "call, COUNTIFS + 10/$2000/40%, attorney note x2 + not legal "
            "advice, 5 lines, no forbidden claims",
            per_part)


def main():
    # 1. Workers inventory (digital_qa.WORKERS + workers_inventory()).
    try:
        import digital_qa  # noqa: PLC0415
        inv = digital_qa.workers_inventory()
        table = digital_qa.WORKERS
        ok = (len(table) == 7 and inv["total"] == 7
              and inv["real"] == 7 and inv["mock"] == 0
              and [w["task_kind"] for w in inv["workers"]] == [
                  "kit_build", "kit_qa", "clinic_research", "gate0_check",
                  "launch_prep", "kit_sales", "support_draft"]
              and [w[3] for w in table] == [
                  "ok", "ok", None, None, "go", "send", "send"]
              and all(w["status"] == "REAL" for w in inv["workers"]))
        check("workers inventory (7 workers, all REAL, gates ok/ok/None/"
              "None/go/send/send)", ok,
              f"total={inv['total']} real={inv['real']} "
              f"mock={inv['mock']}")
    except Exception as e:  # noqa: BLE001
        check("workers inventory (7 workers, all REAL, gates ok/ok/None/"
              "None/go/send/send)", False, str(e))

    # 2. kit_build real worker: deterministic + brain-independent.
    try:
        from brain import BrainFactory  # noqa: PLC0415
        kb_mod = _load_agent("sections/product/agents/kit_builder.py",
                             "f9_kit_builder")
        tasks_p, appr_p = tmp_paths()
        r_none1 = kb_mod.KitBuilderAgent().run(
            {"type": "kit_build", "title": "check kit build real"},
            brain=None, approvals_path=appr_p)
        r_none2 = kb_mod.KitBuilderAgent().run(
            {"type": "kit_build", "title": "check kit build real"},
            brain=None, approvals_path=appr_p)
        brain = BrainFactory.get_brain("agency")
        r_brain = kb_mod.KitBuilderAgent().run(
            {"type": "kit_build", "title": "check kit build real"},
            brain=brain, approvals_path=appr_p)
        text = (r_none1.get("output") or "") + (r_none1.get("notes") or "")
        ok = (r_none1.get("status") == "draft-ready"
              and r_none1.get("parts_built") == 6
              and all(v == "PASS"
                      for v in (r_none1.get("per_part") or {}).values())
              and r_none1.get("mock_brain") is False
              and r_none1.get("draft_only") is True
              and r_none1.get("gate") == "ok"
              and "[MOCK DRAFT]" not in text
              and r_none1.get("output") == r_none2.get("output")
              and r_none1.get("output") == r_brain.get("output")
              and "DRAFT kit" in (r_none1.get("output") or ""))
        check("kit_build real worker (draft-ready 6/6, deterministic, "
              "brain-independent, no [MOCK DRAFT], mock_brain False)", ok,
              f"status={r_none1.get('status')} "
              f"parts={r_none1.get('parts_built')}/6 "
              f"mock_brain={r_none1.get('mock_brain')} "
              f"deterministic={r_none1.get('output') == r_none2.get('output')} "
              f"brain_independent={r_none1.get('output') == r_brain.get('output')}")
    except Exception as e:  # noqa: BLE001
        check("kit_build real worker (draft-ready 6/6, deterministic, "
              "brain-independent, no [MOCK DRAFT], mock_brain False)",
              False, str(e))

    # 3. Chief: digital_state draft-ready + digital_qa loaded.
    try:
        import chief_of_staff_products as chief  # noqa: PLC0415
        tasks_p, appr_p = tmp_paths()
        r = chief.handle_task(
            {"type": "digital_state", "title": "check digital state"},
            tasks_path=tasks_p, approvals_path=appr_p)
        out = r.get("output", {})
        ok = (r["status"] == "draft-ready"
              and out.get("gate0", {}).get("status") == "NOT PASSED"
              and out.get("kit", {}).get("present") == 6
              and out.get("kit", {}).get("status") == "DRAFT"
              and out.get("qa", {}).get("parts_built") == 6
              and out.get("qa", {}).get("global") == "PASS"
              and out.get("pa_list", {}).get("rows") == 39
              and out.get("workers", {}).get("real") == 7
              and out.get("workers", {}).get("mock") == 0
              and out.get("workers_qa", {}).get("real") == 7
              and out.get("launch_blocked") is True
              and len(out.get("blockers") or []) >= 3
              and getattr(chief, "DIGITAL_QA_MODULE", False) is True)
        check("Chief: digital_state draft-ready (Gate 0 NOT PASSED + kit "
              "6/6 + QA 6/6 + PA 39 + workers 7 REAL + launch blocked) + "
              "digital_qa.py loaded", ok,
              f"state={r['status']} "
              f"kit={out.get('kit', {}).get('present')}/6 "
              f"qa={out.get('qa', {}).get('parts_built')}/6 "
              f"pa={out.get('pa_list', {}).get('rows')} "
              f"workers={out.get('workers', {}).get('real')}/7 "
              f"blocked={out.get('launch_blocked')}")
    except Exception as e:  # noqa: BLE001
        check("Chief: digital_state draft-ready (Gate 0 NOT PASSED + kit "
              "6/6 + QA 6/6 + PA 39 + workers 7 REAL + launch blocked) + "
              "digital_qa.py loaded", False, str(e))

    # 4. Chief: legacy types carry digital + workers; launch blocked.
    try:
        tasks_p, appr_p = tmp_paths()
        r1 = chief.handle_task(
            {"type": "kit_build", "title": "check chief kit build"},
            tasks_path=tasks_p, approvals_path=appr_p)
        r2 = chief.handle_task(
            {"type": "clinic_research", "title": "check chief research"},
            tasks_path=tasks_p, approvals_path=appr_p)
        r3 = chief.handle_task(
            {"type": "gate0_check", "title": "check chief gate0"},
            tasks_path=tasks_p, approvals_path=appr_p)
        r4 = chief.handle_task(
            {"type": "launch_prep", "title": "check chief launch"},
            tasks_path=tasks_p, approvals_path=appr_p)
        rails = r3.get("output", {}).get("rails", {})
        def _carries(r):
            dig = r.get("digital", {})
            wor = r.get("workers", {})
            return (r["status"] in ("draft-ready", "blocked-gate0")
                    and dig.get("gate0", {}).get("status") == "NOT PASSED"
                    and dig.get("kit", {}).get("present") == 6
                    and dig.get("qa", {}).get("parts_built") == 6
                    and wor.get("real") == 7 and wor.get("mock") == 0)
        ok = (r1["status"] == "draft-ready" and r1.get("gate") == "ok"
              and r1.get("output", {}).get("kit_parts_present") == 6
              and r2["status"] == "draft-ready"
              and r2.get("output", {}).get("pa_list", {}).get("rows") == 39
              and r3["status"] == "draft-ready"
              and rails.get("polar", {}).get("approved") is False
              and rails.get("polar", {}).get("status") == "candidate"
              and rails.get("lemon_squeezy", {}).get("status") == "dead"
              and r3.get("output", {}).get("approved_rail") is None
              and r4["status"] == "draft-ready"
              and r4.get("output", {}).get("launch_blocked") is True
              and all(_carries(r) for r in (r1, r2, r3, r4)))
        check("Chief: kit_build / clinic_research / gate0_check / "
              "launch_prep -> draft-ready, gates ok, rails Polar candidate "
              "/ Lemon Squeezy DEAD, digital + workers carried", ok,
              f"build={r1['status']} research={r2['status']} "
              f"gate0={r3['status']} launch={r4['status']} "
              f"polar_approved={rails.get('polar', {}).get('approved')}")
    except Exception as e:  # noqa: BLE001
        check("Chief: kit_build / clinic_research / gate0_check / "
              "launch_prep -> draft-ready, gates ok, rails Polar candidate "
              "/ Lemon Squeezy DEAD, digital + workers carried", False,
              str(e))

    # 5. Chief: section types carry digital + workers; gated send PENDING;
    #    mark_sold blocked-gate0.
    try:
        tasks_p, appr_p = tmp_paths()
        r1 = chief.handle_task(
            {"type": "kit_sales", "title": "check chief kit sales"},
            tasks_path=tasks_p, approvals_path=appr_p)
        r2 = chief.handle_task(
            {"type": "kit_qa", "title": "check chief kit qa"},
            tasks_path=tasks_p, approvals_path=appr_p)
        r3 = chief.handle_task(
            {"type": "support_draft", "title": "check chief support",
             "payload": {"topic": "general"}},
            tasks_path=tasks_p, approvals_path=appr_p)
        r4 = chief.handle_task(
            {"type": "kit_sales", "title": "check gated send",
             "gated_action": "send"},
            tasks_path=tasks_p, approvals_path=appr_p)
        r5 = chief.handle_task(
            {"type": "kit_build", "title": "check mark sold",
             "payload": {"mark_sold": True}},
            tasks_path=tasks_p, approvals_path=appr_p)
        with open(appr_p, encoding="utf-8") as f:
            appr = json.load(f)
        granted = [x for x in appr["records"] if x["status"] == "approved"]
        pending = [x for x in appr["records"] if x["status"] == "pending"]
        def _carries(r):
            dig = r.get("digital", {})
            wor = r.get("workers", {})
            return (dig.get("gate0", {}).get("status") == "NOT PASSED"
                    and dig.get("kit", {}).get("present") == 6
                    and wor.get("real") == 7 and wor.get("mock") == 0)
        ok = (r1["status"] == "draft-ready" and r1.get("gate") == "send"
              and r1.get("mock_brain") is False
              and r2["status"] == "draft-ready" and r2.get("gate") == "ok"
              and r2.get("mock_brain") is False
              and r3["status"] == "draft-ready" and r3.get("gate") == "send"
              and r3.get("mock_brain") is False
              and all(_carries(r) for r in (r1, r2, r3))
              and r4["status"] == "pending-approval"
              and len(pending) == 1 and len(granted) == 0
              and r5["status"] == "blocked-gate0")
        check("Chief: kit_sales / kit_qa / support_draft -> draft-ready, "
              "gates send/ok/send, mock_brain False, digital + workers "
              "carried; gated send PENDING (1 pending, 0 granted); "
              "mark_sold blocked-gate0", ok,
              f"sales={r1['status']} qa={r2['status']} "
              f"support={r3['status']} gated={r4['status']} "
              f"pending={len(pending)} granted={len(granted)} "
              f"sold={r5['status']}")
    except Exception as e:  # noqa: BLE001
        check("Chief: kit_sales / kit_qa / support_draft -> draft-ready, "
              "gates send/ok/send, mock_brain False, digital + workers "
              "carried; gated send PENDING (1 pending, 0 granted); "
              "mark_sold blocked-gate0", False, str(e))

    # 6. Kit content rules (independent re-run).
    try:
        ok, detail, _per = _kit_mechanical()
        check("kit content rules (6 parts, T-72h/T-24h/T-2h + [NAME]/"
              "[PET]/[TIME], phone + in-person, waitlist + call, COUNTIFS "
              "+ 10/$2000/40%, attorney note x2 + not legal advice, "
              "5 lines, no forbidden claims)", ok, detail)
    except Exception as e:  # noqa: BLE001
        check("kit content rules (6 parts, T-72h/T-24h/T-2h + [NAME]/"
              "[PET]/[TIME], phone + in-person, waitlist + call, COUNTIFS "
              "+ 10/$2000/40%, attorney note x2 + not legal advice, "
              "5 lines, no forbidden claims)", False, str(e))

    # 7. Workers + QA agreement (module verdicts vs independent re-run).
    try:
        import digital_qa  # noqa: PLC0415
        tasks_p, appr_p = tmp_paths()
        qa = digital_qa.qa_workers()
        kit_qa = digital_qa.qa_kit()
        mech_ok, _mech_detail, _per = _kit_mechanical()
        agree = (mech_ok and kit_qa["parts_built"] == 6
                 and kit_qa["global"] == "PASS")
        # Independent re-run: each worker twice directly.
        bad = []
        for kind, rel_path, cls_name, gate, _sec, _role, expected in WORKERS:
            mod = _load_agent(rel_path, "f9_recheck_" + kind)
            agent = getattr(mod, cls_name)()
            task = {"type": kind, "title": "check re-run %s" % kind}
            a = agent.run(task, brain=None, approvals_path=appr_p)
            b = agent.run(task, brain=None, approvals_path=appr_p)
            text = (a.get("output") or "") + (a.get("notes") or "")
            if not (a.get("status") == expected
                    and a.get("mock_brain") is False
                    and a.get("gate") == gate
                    and "[MOCK DRAFT]" not in text
                    and a.get("output") == b.get("output")):
                bad.append(kind)
            if qa["workers"].get(kind, {}).get("verdict") != "PASS":
                bad.append(kind + ":qa")
        # KitQAAgent per_part agrees with digital_qa.qa_kit() per_part.
        kq_mod = _load_agent("sections/product/agents/kit_qa.py",
                             "f9_kit_qa_agree")
        kq = kq_mod.KitQAAgent().run(
            {"type": "kit_qa", "title": "check qa agree"},
            brain=None, approvals_path=appr_p)
        if kq.get("per_part") != kit_qa["per_part"]:
            bad.append("kit_qa:per_part")
        ok = (qa["real"] == 7 and agree and not bad)
        check("workers + QA agreement (digital_qa 7/7 REAL agreeing with "
              "the independent re-run; KitQAAgent per_part agrees with "
              "digital_qa.qa_kit())", ok,
              f"qa_workers={qa['real']}/7 kit={kit_qa['parts_built']}/6 "
              f"agree={agree} bad={bad if bad else 'none'}")
    except Exception as e:  # noqa: BLE001
        check("workers + QA agreement (digital_qa 7/7 REAL agreeing with "
              "the independent re-run; KitQAAgent per_part agrees with "
              "digital_qa.qa_kit())", False, str(e))

    # 8. Worker text: sales warning, support honest note, research rules,
    #    rails candidate/dead.
    try:
        tasks_p, appr_p = tmp_paths()
        ks_mod = _load_agent("sections/sales/agents/kit_sales.py",
                             "f9_sales_text")
        sd_mod = _load_agent("sections/support/agents/support_drafter.py",
                             "f9_support_text")
        cr_mod = _load_agent("sections/research/agents/clinic_researcher.py",
                             "f9_research_text")
        pr_mod = _load_agent("sections/finance/agents/payment_rails_checker.py",
                             "f9_rails_text")
        ks = ks_mod.KitSalesAgent().run(
            {"type": "kit_sales", "title": "check sales text"},
            brain=None, approvals_path=appr_p)
        sd = sd_mod.SupportDrafterAgent().run(
            {"type": "support_draft", "title": "check support text",
             "payload": {"topic": "refund"}},
            brain=None, approvals_path=appr_p)
        cr = cr_mod.ClinicResearcherAgent().run(
            {"type": "clinic_research", "title": "check research text"},
            brain=None, approvals_path=appr_p)
        pr = pr_mod.PaymentRailsCheckerAgent().run(
            {"type": "gate0_check", "title": "check rails text"},
            brain=None, approvals_path=appr_p)
        ks_text = (ks.get("output") or "") + (ks.get("notes") or "")
        sd_text = (sd.get("output") or "") + (sd.get("notes") or "")
        cr_text = (cr.get("output") or "") + (cr.get("notes") or "")
        pr_text = (pr.get("output") or "") + (pr.get("notes") or "")
        ok = ("Gate 0 NOT passed" in ks_text
              and "do not send until Boss says go" in ks_text
              and "Sale 0" in sd_text
              and "BOSS INPUT REQUIRED" in sd_text
              and "Not publicly listed" in cr_text
              and "Banfield" in cr_text and "VCA" in cr_text
              and "Polar" in pr_text and "NOT approved" in pr_text
              and "Lemon Squeezy is DEAD" in pr_text
              and "Etsy" in pr_text)
        check("worker text (sales WARNING + Gate 0 NOT passed; support "
              "Sale 0 + BOSS INPUT REQUIRED on refund; research Not "
              "publicly listed + chains excluded; rails Polar candidate "
              "NOT approved + Lemon Squeezy DEAD)", ok,
              f"sales={ks.get('status')} support={sd.get('status')} "
              f"research={cr.get('status')} rails={pr.get('status')}")
    except Exception as e:  # noqa: BLE001
        check("worker text (sales WARNING + Gate 0 NOT passed; support "
              "Sale 0 + BOSS INPUT REQUIRED on refund; research Not "
              "publicly listed + chains excluded; rails Polar candidate "
              "NOT approved + Lemon Squeezy DEAD)", False, str(e))

    # 9. No live send/publish/spend/delete path (scoped grep).
    try:
        violations = []
        missing = []
        for rel in LIVE_FILES:
            path = os.path.join(BASE, rel)
            if not os.path.isfile(path):
                missing.append(rel)
                continue
            with open(path, encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            for i, line in enumerate(lines, 1):
                low = line.lower()
                for needle in ("smtplib", "requests.post", "requests.get",
                               "os.system", "subprocess", ".send(",
                               ".send_mail(", '"status": "sold"',
                               "'status': 'sold'", '"status": "launched"',
                               "'status': 'launched'"):
                    if needle in low:
                        violations.append(f"{rel}:{i}: {needle!r}")
        ok = (not violations and not missing)
        check("no live send/publish/spend/delete path (scoped grep over "
              f"{len(LIVE_FILES)} files)", ok,
              f"violations={violations[:3]} missing={missing}"
              if (violations or missing)
              else f"{len(LIVE_FILES)} files, 0 violations")
    except Exception as e:  # noqa: BLE001
        check("no live send/publish/spend/delete path (scoped grep)", False,
              str(e))

    # 10. Sandbox run + earlier checks still PASS.
    try:
        import sandbox  # noqa: PLC0415
        import chief_of_staff_products as chief  # noqa: PLC0415

        def _inside(sb):
            tasks_p = os.path.join(sb.store_dir, "tasks.json")
            appr_p = os.path.join(sb.store_dir, "approvals.json")
            kb = chief.handle_task(
                {"type": "kit_build", "title": "sandbox kit build"},
                tasks_path=tasks_p, approvals_path=appr_p)
            ds = chief.handle_task(
                {"type": "digital_state", "title": "sandbox digital state"},
                tasks_path=tasks_p, approvals_path=appr_p)
            gs = chief.handle_task(
                {"type": "kit_sales", "title": "sandbox gated send",
                 "gated_action": "send"},
                tasks_path=tasks_p, approvals_path=appr_p)
            with open(tasks_p, encoding="utf-8") as f:
                logged = json.load(f)["records"]
            return {"kit_build": kb["status"],
                    "digital_state": ds["status"],
                    "gated_send": gs["status"],
                    "logged": len(logged)}

        result, report = sandbox.run_in_sandbox(_inside,
                                                label="check-digital")
        expected = {"check_phase2.py": (14, 14),
                    "check_sandbox.py": (10, 10)}
        bad = []
        for name, want in expected.items():
            proc = subprocess.run(
                [sys.executable, os.path.join(BASE, "scripts", name)],
                capture_output=True, text=True, timeout=300, cwd=BASE)
            total = _parse_total(proc.stdout + proc.stderr)
            if total != want:
                bad.append(f"{name}: {total} != {want}")
        ok = (result["kit_build"] == "draft-ready"
              and result["digital_state"] == "draft-ready"
              and result["gated_send"] == "pending-approval"
              and result["logged"] == 3
              and report["real_store_unchanged"] is True
              and report["cleaned_up"] is True
              and not bad)
        check("sandbox: kit_build + digital_state + gated send PENDING, "
              "real store unchanged; check_phase2 + check_sandbox PASS", ok,
              f"build={result['kit_build']} "
              f"state={result['digital_state']} "
              f"send={result['gated_send']} "
              f"logged={result['logged']} "
              f"unchanged={report['real_store_unchanged']} "
              f"bad={bad if bad else 'none'}")
    except Exception as e:  # noqa: BLE001
        check("sandbox: kit_build + digital_state + gated send PENDING, "
              "real store unchanged; check_phase2 + check_sandbox PASS",
              False, str(e))

    passed = sum(CHECKS)
    print(f"\n{passed}/{len(CHECKS)} checks passed.")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
