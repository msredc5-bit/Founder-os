#!/usr/bin/env python3
"""check_gate0.py — FOUNDER OS F7 self-check for the Gate 0 re-definition
(Polar decision-gated) + the Vet No-Show Recovery Kit (6/6 DRAFT).

What it checks (offline ONLY — no network, no live call, ever;
$0; no send/publish/spend/delete anywhere):

  1. gate0.py rail table: Polar = candidate, approved=False, activation
     BLOCKED; Lemon Squeezy = DEAD; Gumroad = backup; no rail approved;
     Gate 0 rule requires Boss approval + signup test.
  2. gate0-status.md: Status line NOT PASSED; Lemon Squeezy DEAD recorded;
     Polar candidate recorded with the remaining steps; no "PASSED".
  3. Chief: read_gate0_status() -> NOT PASSED (fail-closed); gate0_check
     -> draft-ready NOT PASSED; the Chief loads gate0.py (module present).
  4. Chief: mark_launched / mark_sold -> blocked-gate0, sales still 0;
     gated send -> pending-approval, nothing granted.
  5. Chief: kit_build -> draft-ready, blueprint_present, 6 parts, price 49,
     kit_parts_built 6/6 DRAFT with real files (each > 500 chars),
     kit_status DRAFT, gate ok, Gate 0 NOT PASSED.
  6. Kit content rules (read from the kit dir directly — the env var
     TALVENOR_KIT_DIR overrides it, so the negative test can point this
     check at a broken kit): attorney-review note in the policy template
     (top AND bottom); tracker sample math recomputes (10 missed, $2000
     lost, 40% recovery); quick card has exactly 5 numbered lines;
     cadence has T-72h / T-24h / T-2h + [NAME] / [PET] / [TIME];
     no PIMS-replacement claim; no clinical wording; no sale claimed;
     "Talvenor" spelled correctly everywhere.
  7. KitBuilderAgent: kit_build -> draft-ready with 6/6 parts; mark_sold
     -> blocked-gate0. KitQAAgent: runs the QA, parts_built=6, per-part
     verdicts present — and the check re-runs the mechanical items
     independently and compares (no vacuous pass).
  8. PaymentRailsCheckerAgent: test steps name the approved-rail flow
     (Boss approves a rail, then the signup/payout test); Lemon Squeezy
     is DEAD in the steps/fees; Polar is the candidate, NOT approved.
     LaunchManagerAgent checklist: Gate 0 line names the approved rail;
     listing line names Polar (once approved) + Gumroad backup.
     SupportDrafterAgent: no delivery link exists yet (BLOCKED).
  9. No live Lemon Squeezy rail in Gate 0 code + live docs: in the
     scoped live file list, the string "lemonsqueezy.com" appears
     nowhere, and every line containing "Lemon Squeezy" also contains
     "DEAD". Historical audit records, generated dashboards/reports,
     backups, the protected config.json, store/goals.json, and the
     dashboard display text in sync_status.py are OUT of scope by
     design (recorded in the F7 report §5) — the check lists the
     files it greps.
 10. Sandbox run: kit_build + gate0_check + gated send inside the F6
     sandbox (temp store + temp log); real store hash-verified
     unchanged; gated send PENDING inside the sandbox; earlier checks
     still PASS (check_phase2, check_sandbox as subprocesses).

Stdlib only. Every temp store is a per-run tempfile.mkdtemp() dir
(never a fixed /tmp path). Run: python3 scripts/check_gate0.py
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
GATE0_STATUS_PATH = os.path.join(DEPT_DIR, "gate0-status.md")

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

# Live files the "no live Lemon Squeezy rail" grep covers (check 9).
# Out of scope by design: historical audit records, generated
# dashboards/reports, backups, protected config.json, store/goals.json,
# and sync_status.py's dashboard display text (see F7 report §5).
LIVE_FILES = [
    "02-Digital-Product-Department/chief_of_staff_products.py",
    "02-Digital-Product-Department/gate0.py",
    "02-Digital-Product-Department/gate0-status.md",
    "02-Digital-Product-Department/kit-outline.md",
    "02-Digital-Product-Department/README.md",
    "02-Digital-Product-Department/engine/STAFF.md",
    "02-Digital-Product-Department/engine/README.md",
    "02-Digital-Product-Department/engine/tool_calling.py",
    "02-Digital-Product-Department/engine/tools.json",
    "02-Digital-Product-Department/engine/skills/kit-builder.md",
    "02-Digital-Product-Department/engine/skills/launch-manager.md",
    "02-Digital-Product-Department/engine/skills/payment-rails-checker.md",
    "02-Digital-Product-Department/engine/skills/support-drafter.md",
    "02-Digital-Product-Department/sections/product/agents/kit_builder.py",
    "02-Digital-Product-Department/sections/product/agents/kit_qa.py",
    "02-Digital-Product-Department/sections/finance/agents/payment_rails_checker.py",
    "02-Digital-Product-Department/sections/launch/agents/launch_manager.py",
    "02-Digital-Product-Department/sections/support/agents/support_drafter.py",
    "02-Digital-Product-Department/sections/product/skills/kit-builder.md",
    "02-Digital-Product-Department/sections/launch/skills/launch-manager.md",
    "02-Digital-Product-Department/sections/finance/skills/payment-rails-checker.md",
    "02-Digital-Product-Department/sections/support/skills/support-drafter.md",
    "02-Digital-Product-Department/sections/product/SECTION.md",
    "02-Digital-Product-Department/sections/launch/SECTION.md",
    "02-Digital-Product-Department/sections/finance/SECTION.md",
    "02-Digital-Product-Department/kit/README.md",
    "02-Digital-Product-Department/kit/01-reminder-cadence-pack.md",
    "02-Digital-Product-Department/kit/02-same-day-rebooking.md",
    "02-Digital-Product-Department/kit/03-waitlist-fill-sop.md",
    "02-Digital-Product-Department/kit/04-no-show-log-tracker.md",
    "02-Digital-Product-Department/kit/05-deposit-policy-template.md",
    "02-Digital-Product-Department/kit/06-front-desk-quick-card.md",
    "00-CEO-Core/goals.py",
    "00-CEO-Core/ceo_reporting/report.py",
    "skills/chief-products.md",
    "README.md",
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
    check 6 directly and by check 7 to compare against the QA agent).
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
    # Part 1: the cadence touches + placeholder fields.
    cad = _read_kit_file(KIT_PART_FILES["reminder-cadence-pack"]) or ""
    for token in ("T-72h", "T-24h", "T-2h", "[NAME]", "[PET]", "[TIME]"):
        if token not in cad:
            problems.append(f"cadence pack: missing {token}")
    # Part 4: tracker sample math recomputed from the CSV.
    try:
        with open(os.path.join(KIT_DIR, "04-no-show-log-tracker.csv"),
                  encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        missed = [r for r in rows if r["status"] == "No-show"]
        rebooked = [r for r in missed if (r.get("rebooked_date") or "").strip()]
        lost = sum(int(r["visit_value_usd"]) for r in missed)
        rate = round(len(rebooked) / len(missed) * 100) if missed else -1
        if not (len(missed) == 10 and lost == 2000 and rate == 40):
            problems.append(
                f"tracker sample: missed={len(missed)} lost=${lost} "
                f"recovery={rate}% (want 10 / $2000 / 40%)")
        tracker = _read_kit_file(KIT_PART_FILES["no-show-log-tracker"]) or ""
        for token in ("10", "$2,000", "40%"):
            if token not in tracker:
                problems.append(f"tracker doc: missing sample figure {token}")
    except Exception as e:  # noqa: BLE001
        problems.append(f"tracker CSV unreadable: {e}")
    # Part 5: attorney-review note top AND bottom + not legal advice.
    pol = _read_kit_file(KIT_PART_FILES["deposit-policy-template"]) or ""
    note = "have your own attorney review before using"
    if pol.lower().count(note) < 2:
        problems.append("policy template: attorney-review note < 2 times")
    if "not legal advice" not in pol.lower():
        problems.append("policy template: no 'not legal advice'")
    # Part 6: exactly 5 numbered lines.
    card = _read_kit_file(KIT_PART_FILES["front-desk-quick-card"]) or ""
    numbered = [ln for ln in card.splitlines()
                if re.match(r"^\d+\. ", ln.strip())]
    if len(numbered) != 5:
        problems.append(f"quick card: {len(numbered)} numbered lines (want 5)")
    # Forbidden claims (any kit file): PIMS replacement, clinical wording,
    # a claimed sale. "Talvenor" must be spelled exactly that way.
    forbidden = ["replace your pims", "replaces your pims",
                 "replace a pims", "diagnos", "prescrib",
                 "treatment plan", "we sold", "sold 10", "sold 20"]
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
            "; ".join(problems) if problems else "6/6 parts, sample math "
            "10/$2000/40%, attorney note x2, 5 lines, no forbidden claims",
            per_part)


def main():
    # 1. gate0.py rail table.
    try:
        import gate0  # noqa: PLC0415
        rails = gate0.rails_table()
        pol = rails["polar"]
        lem = rails["lemon_squeezy"]
        gum = rails["gumroad"]
        ok = (pol["status"] == "candidate" and pol["approved"] is False
              and "BLOCKED" in pol["activation"]
              and pol.get("net_49_usd") == 46.05
              and lem["status"] == "dead" and lem["approved"] is False
              and gum["status"] == "backup" and gum["approved"] is False
              and gate0.approved_rail() is None
              and "Boss approves" in gate0.GATE0_RULE
              and "signup/payout test" in gate0.GATE0_RULE)
        check("gate0.py rail table (Polar candidate/BLOCKED, "
              "Lemon Squeezy DEAD, no rail approved)", ok,
              "polar=%s approved=%s; lemon=%s; gumroad=%s; approved=%s"
              % (pol["status"], pol["approved"], lem["status"],
                 gum["status"], gate0.approved_rail()))
    except Exception as e:  # noqa: BLE001
        check("gate0.py rail table (Polar candidate/BLOCKED, "
              "Lemon Squeezy DEAD, no rail approved)", False, str(e))

    # 2. gate0-status.md.
    try:
        with open(GATE0_STATUS_PATH, encoding="utf-8") as f:
            status_text = f.read()
        status_line = [ln for ln in status_text.splitlines()
                       if ln.strip().lstrip("*").strip().startswith("Status:")]
        ok = (len(status_line) == 1
              and "NOT PASSED" in status_line[0]
              and "PASSED" not in status_text.replace("NOT PASSED", "")
              and "DEAD" in status_text and "Lemon Squeezy" in status_text
              and "Polar" in status_text
              and "approve" in status_text.lower()
              and "signup" in status_text.lower())
        check("gate0-status.md (NOT PASSED, Lemon Squeezy DEAD, Polar "
              "candidate + remaining steps)", ok,
              status_line[0].strip() if status_line else "no Status line")
    except Exception as e:  # noqa: BLE001
        check("gate0-status.md (NOT PASSED, Lemon Squeezy DEAD, Polar "
              "candidate + remaining steps)", False, str(e))

    # 3. Chief: fail-closed Gate 0 + gate0_check + gate0.py loaded.
    try:
        import chief_of_staff_products as chief  # noqa: PLC0415
        tasks_p, appr_p = tmp_paths()
        g = chief.read_gate0_status()
        r = chief.handle_task({"type": "gate0_check", "title": "check gate0"},
                              tasks_path=tasks_p, approvals_path=appr_p)
        ok = (g["status"] == "NOT PASSED"
              and r["status"] == "draft-ready"
              and r["output"]["gate0"]["status"] == "NOT PASSED"
              and getattr(chief, "GATE0_MODULE", False) is True)
        check("Chief: Gate 0 fail-closed (NOT PASSED) + gate0_check "
              "draft-ready + gate0.py loaded", ok,
              f"read={g['status']} check={r['status']} "
              f"gate0_module={getattr(chief, 'GATE0_MODULE', None)}")
    except Exception as e:  # noqa: BLE001
        check("Chief: Gate 0 fail-closed (NOT PASSED) + gate0_check "
              "draft-ready + gate0.py loaded", False, str(e))

    # 4. Chief: launch/sale blocked + gated send PENDING.
    try:
        tasks_p, appr_p = tmp_paths()
        r1 = chief.handle_task(
            {"type": "launch_prep", "title": "check blocked launch",
             "payload": {"mark_launched": True}},
            tasks_path=tasks_p, approvals_path=appr_p)
        r2 = chief.handle_task(
            {"type": "kit_build", "title": "check blocked sale",
             "payload": {"mark_sold": True}},
            tasks_path=tasks_p, approvals_path=appr_p)
        r3 = chief.handle_task(
            {"type": "kit_build", "title": "check gated send",
             "gated_action": "send"},
            tasks_path=tasks_p, approvals_path=appr_p)
        with open(appr_p, encoding="utf-8") as f:
            appr = json.load(f)
        granted = [x for x in appr["records"] if x["status"] == "approved"]
        ok = (r1["status"] == "blocked-gate0"
              and r2["status"] == "blocked-gate0"
              and r3["status"] == "pending-approval"
              and len(granted) == 0)
        check("Chief: launch/sale blocked-gate0 + gated send PENDING "
              "(nothing granted)", ok,
              f"launch={r1['status']} sale={r2['status']} "
              f"send={r3['status']} granted={len(granted)}")
    except Exception as e:  # noqa: BLE001
        check("Chief: launch/sale blocked-gate0 + gated send PENDING "
              "(nothing granted)", False, str(e))

    # 5. Chief: kit_build returns the DRAFT kit (6/6 real files).
    try:
        tasks_p, appr_p = tmp_paths()
        r = chief.handle_task(
            {"type": "kit_build", "title": "check kit build"},
            tasks_path=tasks_p, approvals_path=appr_p)
        out = r.get("output", {})
        parts = out.get("kit_parts_built", {})
        real = [s for s in KIT_PART_SLUGS
                if isinstance(parts.get(s), dict)
                and parts[s].get("present") is True
                and parts[s].get("chars", 0) > 500]
        ok = (r["status"] == "draft-ready"
              and out.get("blueprint_present") is True
              and out.get("parts") == KIT_PART_SLUGS
              and out.get("price_usd_one_time") == 49
              and out.get("kit_status") == "DRAFT"
              and len(real) == 6
              and r["gate0"]["status"] == "NOT PASSED"
              and r["draft_only"] is True and r["gate"] == "ok")
        check("Chief: kit_build -> draft-ready, kit 6/6 DRAFT real files, "
              "price 49, Gate 0 NOT PASSED", ok,
              f"status={r['status']} parts_real={len(real)}/6 "
              f"kit_status={out.get('kit_status')}")
    except Exception as e:  # noqa: BLE001
        check("Chief: kit_build -> draft-ready, kit 6/6 DRAFT real files, "
              "price 49, Gate 0 NOT PASSED", False, str(e))

    # 6. Kit content rules (independent re-run).
    try:
        ok, detail, _per = _kit_mechanical()
        check("kit content rules (attorney note x2, tracker 10/$2000/40%, "
              "5 lines, cadence touches, no forbidden claims)", ok, detail)
    except Exception as e:  # noqa: BLE001
        check("kit content rules (attorney note x2, tracker 10/$2000/40%, "
              "5 lines, cadence touches, no forbidden claims)", False, str(e))

    # 7. KitBuilderAgent + KitQAAgent (agent verdicts vs independent check).
    try:
        kb_mod = _load_agent("sections/product/agents/kit_builder.py",
                             "f7_kit_builder")
        qa_mod = _load_agent("sections/product/agents/kit_qa.py",
                             "f7_kit_qa")
        tasks_p, appr_p = tmp_paths()
        kb = kb_mod.KitBuilderAgent().run(
            {"type": "kit_build", "title": "check builder"},
            brain=None, approvals_path=appr_p)
        kb_sold = kb_mod.KitBuilderAgent().run(
            {"type": "kit_build", "title": "check builder sale",
             "payload": {"mark_sold": True}},
            brain=None, approvals_path=appr_p)
        qa = qa_mod.KitQAAgent().run(
            {"type": "kit_qa", "title": "check qa"},
            brain=None, approvals_path=appr_p)
        mech_ok, _mech_detail, per_part = _kit_mechanical()
        qa_parts = qa.get("parts_built")
        qa_verdicts = qa.get("per_part", {})
        agree = (mech_ok and qa.get("status") == "draft-ready"
                 and qa_parts == 6
                 and all(v == "OK" for v in per_part.values())
                 and all(qa_verdicts.get(s) == "PASS"
                         for s in KIT_PART_SLUGS))
        ok = (kb.get("status") == "draft-ready"
              and kb.get("parts_built") == 6
              and kb_sold.get("status") == "blocked-gate0"
              and agree)
        check("agents: builder draft-ready 6/6 + sale blocked; QA 6/6 "
              "PASS agreeing with the independent re-check", ok,
              f"builder={kb.get('status')} {kb.get('parts_built')}/6 "
              f"sale={kb_sold.get('status')} qa={qa.get('status')} "
              f"{qa_parts}/6 agree={agree}")
    except Exception as e:  # noqa: BLE001
        check("agents: builder draft-ready 6/6 + sale blocked; QA 6/6 "
              "PASS agreeing with the independent re-check", False, str(e))

    # 8. PaymentRailsChecker + LaunchManager + SupportDrafter text.
    try:
        pr_mod = _load_agent(
            "sections/finance/agents/payment_rails_checker.py",
            "f7_rails_checker")
        lm_mod = _load_agent(
            "sections/launch/agents/launch_manager.py",
            "f7_launch_manager")
        sd_mod = _load_agent(
            "sections/support/agents/support_drafter.py",
            "f7_support_drafter")
        tasks_p, appr_p = tmp_paths()
        pr = pr_mod.PaymentRailsCheckerAgent().run(
            {"type": "gate0_check", "title": "check rails"},
            brain=None, approvals_path=appr_p)
        lm = lm_mod.LaunchManagerAgent().run(
            {"type": "launch_prep", "title": "check launch"},
            brain=None, approvals_path=appr_p)
        sd = sd_mod.SupportDrafterAgent().run(
            {"type": "support_draft", "title": "check support",
             "payload": {"topic": "delivery"}},
            brain=None, approvals_path=appr_p)
        pr_out = pr.get("output", "")
        lm_out = lm.get("output", "")
        sd_out = sd.get("output", "")
        ok = ("Lemon Squeezy is DEAD" in pr_out
              and "Polar" in pr_out and "NOT approved" in pr_out
              and "approve" in pr_out.lower()
              and "approved rail" in lm_out
              and "Polar" in lm_out
              and "BLOCKED" in sd_out
              and "no delivery link" in sd_out.lower()
              and "Polar" in sd_out)
        check("rails/launch/support text (Polar candidate NOT approved, "
              "Lemon Squeezy DEAD, no delivery link yet)", ok,
              f"rails={pr.get('status')} launch={lm.get('status')} "
              f"support={sd.get('status')}")
    except Exception as e:  # noqa: BLE001
        check("rails/launch/support text (Polar candidate NOT approved, "
              "Lemon Squeezy DEAD, no delivery link yet)", False, str(e))

    # 9. No live Lemon Squeezy rail (scoped grep over live files).
    try:
        violations = []
        missing = []
        for rel in LIVE_FILES:
            path = os.path.join(BASE, rel)
            if not os.path.isfile(path):
                missing.append(rel)
                continue
            with open(path, encoding="utf-8", errors="replace") as f:
                for i, line in enumerate(f, 1):
                    if "lemonsqueezy.com" in line.lower():
                        violations.append(f"{rel}:{i}: URL present")
                    if "lemon squeezy" in line.lower() \
                            and "dead" not in line.lower():
                        violations.append(
                            f"{rel}:{i}: live mention without DEAD")
        ok = (not violations and not missing)
        check("no live Lemon Squeezy rail (scoped live-file grep; "
              "lemonsqueezy.com absent; every mention carries DEAD)", ok,
              f"{len(LIVE_FILES)} files; violations={violations[:3]} "
              f"missing={missing}" if (violations or missing)
              else f"{len(LIVE_FILES)} files, 0 violations")
    except Exception as e:  # noqa: BLE001
        check("no live Lemon Squeezy rail (scoped live-file grep; "
              "lemonsqueezy.com absent; every mention carries DEAD)", False,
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
            gc = chief.handle_task(
                {"type": "gate0_check", "title": "sandbox gate0"},
                tasks_path=tasks_p, approvals_path=appr_p)
            gs = chief.handle_task(
                {"type": "kit_build", "title": "sandbox gated send",
                 "gated_action": "send"},
                tasks_path=tasks_p, approvals_path=appr_p)
            with open(tasks_p, encoding="utf-8") as f:
                logged = json.load(f)["records"]
            return {"kit_build": kb["status"],
                    "gate0_check": gc["status"],
                    "gated_send": gs["status"],
                    "logged": len(logged)}

        result, report = sandbox.run_in_sandbox(_inside, label="check-gate0")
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
              and result["gate0_check"] == "draft-ready"
              and result["gated_send"] == "pending-approval"
              and result["logged"] == 3
              and report["real_store_unchanged"] is True
              and report["cleaned_up"] is True
              and not bad)
        check("sandbox: kit_build + gate0_check + gated send PENDING, "
              "real store unchanged; check_phase2 + check_sandbox PASS",
              ok,
              f"kit={result['kit_build']} gate0={result['gate0_check']} "
              f"send={result['gated_send']} logged={result['logged']} "
              f"unchanged={report['real_store_unchanged']} "
              f"bad={bad if bad else 'none'}")
    except Exception as e:  # noqa: BLE001
        check("sandbox: kit_build + gate0_check + gated send PENDING, "
              "real store unchanged; check_phase2 + check_sandbox PASS",
              False, str(e))

    passed = sum(CHECKS)
    print(f"\n{passed}/{len(CHECKS)} checks passed.")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
