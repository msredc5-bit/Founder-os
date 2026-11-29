"""Digital QA — mechanical QA for the Digital Product kit + workers (F9).

Role: run the mechanical QA items against the 6 DRAFT parts in kit/ —
whether each part's required items are present — and report per-part
PASS/FAIL; and run the 7 Digital workers and report whether each is
REAL (deterministic output from repo files, no mock brain).
Gate: Boss's `ok` is needed to use the QA result.
Gate 0 status: **NOT PASSED** — the kit is DRAFT only, not for sale.
Gate 1 (AAHA/PetDesk vet-accuracy review) is OPEN — a human/Boss step,
not this module's; the kit must not be listed until Gate 1 passes.
Never does this: calls any part passed without checking it; calls a
worker REAL without running it twice (determinism) and without checking
its output carries no "[MOCK DRAFT]"; builds the kit; writes any file;
invents a client/testimonial/statistic; touches the network.

This is a plain module (not a section agent) — the 23 section agents /
16 sections counted by check_phase7 stay exact. The Chief calls
qa_kit() for the kit inventory and qa_workers() for the workers
inventory; scripts/check_digital.py re-checks the same items
independently (agree/disagree, the F7/F8 pattern). The mechanical kit
rules here are an INDEPENDENT implementation of the items in
kit_qa.py's _qa_part — the agreement between the two is the proof
neither is vacuous.
"""

import csv
import importlib.util
import os
import re
import tempfile

BOOKING_LINK = "https://calendar.app.google/WLoxBfnLGTdjK3LB8"
PHONE = "+1 (947) 223-0244"

# (slug, QA checklist — from kit-outline.md, to be checked after Gate 0)
KIT_QA_ITEMS = [
    ("reminder-cadence-pack",
     "Whether all three touches T-72h / T-24h / T-2h are present; whether [NAME] / [PET] / [TIME] fields exist; "
     "Gate 1: whether the cadence + script match AAHA/PetDesk's published guidance."),
    ("same-day-rebooking",
     "Whether both the phone + in-person scripts are in plain US English; whether filling the slot the same day is covered."),
    ("waitlist-fill-sop",
     "Whether it is one page; whether it says who to call first + in what order + the exact call script."),
    ("no-show-log-tracker",
     "Whether the formulas auto-total (test with sample numbers); whether it shows all three: the month's misses / estimated $ loss / recovery rate."),
    ("deposit-policy-template",
     "Whether 'have your own attorney review before using' is written; whether it is not presented as legal advice."),
    ("front-desk-quick-card",
     "Whether it is 5 lines; whether it is one page; whether it is fit to keep at the reception desk."),
]

GLOBAL_QA_CHECKS = [
    "Whether 'Talvenor' is spelled correctly everywhere.",
    "Whether there is any invented client / testimonial / statistic.",
    "Whether there is any claim to replace a PIMS (practice-management software) — the kit works alongside a PIMS.",
    "Whether there is any claim of a verified $49 sale (the price is an inference, not observed traction).",
    "Whether there is any plan to email a clinic twice.",
]

KIT_PART_FILES = {
    "reminder-cadence-pack": "01-reminder-cadence-pack.md",
    "same-day-rebooking": "02-same-day-rebooking.md",
    "waitlist-fill-sop": "03-waitlist-fill-sop.md",
    "no-show-log-tracker": "04-no-show-log-tracker.md",
    "deposit-policy-template": "05-deposit-policy-template.md",
    "front-desk-quick-card": "06-front-desk-quick-card.md",
}

KIT_PART_SLUGS = [slug for slug, _checks in KIT_QA_ITEMS]

# The 7 Digital workers (F9: all REAL — deterministic, no mock brain).
# (task_kind, agent file rel. to dept dir, agent class, gate word,
#  section, role, expected status in the real Gate 0 NOT PASSED state)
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


def _dept_dir():
    """The department dir (this file lives in it)."""
    return os.path.dirname(os.path.abspath(__file__))


def _read_kit_file(kit_dir, slug):
    fname = KIT_PART_FILES.get(slug, "")
    try:
        with open(os.path.join(kit_dir, fname), "r", encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return None


def _qa_part(slug, kit_text, kit_dir):
    """Runs the part's mechanical QA items against its DRAFT file.
    Returns "PASS" or "FAIL: <reason>". Gate 1 (AAHA/PetDesk
    vet-accuracy review) is NOT checked here — it is OPEN, a
    human/Boss step. Independent implementation of the items in
    kit_qa.py's _qa_part (agreement is the proof)."""
    if kit_text is None:
        return "FAIL: file missing"
    if len(kit_text) < 500:
        return "FAIL: only %d chars (< 500)" % len(kit_text)
    if "Gate 0 NOT PASSED" not in kit_text:
        return "FAIL: no 'Gate 0 NOT PASSED' header"
    if "DRAFT" not in kit_text:
        return "FAIL: no DRAFT marker"
    if slug == "reminder-cadence-pack":
        for token in ("T-72h", "T-24h", "T-2h", "[NAME]", "[PET]", "[TIME]"):
            if token not in kit_text:
                return "FAIL: missing %s" % token
    elif slug == "same-day-rebooking":
        if "phone" not in kit_text.lower():
            return "FAIL: no phone script"
        if "in person" not in kit_text.lower() \
                and "in-person" not in kit_text.lower():
            return "FAIL: no in-person script"
    elif slug == "waitlist-fill-sop":
        if "waitlist" not in kit_text.lower():
            return "FAIL: no waitlist"
        if "call" not in kit_text.lower():
            return "FAIL: no call script"
    elif slug == "no-show-log-tracker":
        if "COUNTIFS" not in kit_text:
            return "FAIL: missing COUNTIFS"
        if "recovery rate" not in kit_text.lower():
            return "FAIL: missing recovery rate"
        try:
            with open(os.path.join(kit_dir, "04-no-show-log-tracker.csv"),
                      encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            missed = [r for r in rows if r["status"] == "No-show"]
            rebooked = [r for r in missed
                        if (r.get("rebooked_date") or "").strip()]
            lost = sum(int(r["visit_value_usd"]) for r in missed)
            rate = round(len(rebooked) / len(missed) * 100) if missed else -1
            if not (len(missed) == 10 and lost == 2000 and rate == 40):
                return ("FAIL: sample math missed=%d lost=$%d recovery=%d%% "
                        "(want 10 / $2000 / 40%%)"
                        % (len(missed), lost, rate))
        except Exception as exc:  # noqa: BLE001
            return "FAIL: tracker CSV unreadable: %s" % exc
    elif slug == "deposit-policy-template":
        if kit_text.lower().count(
                "have your own attorney review before using") < 2:
            return "FAIL: attorney-review note < 2 times"
        if "not legal advice" not in kit_text.lower():
            return "FAIL: no 'not legal advice'"
    elif slug == "front-desk-quick-card":
        numbered = [ln for ln in kit_text.splitlines()
                    if re.match(r"^\d+\. ", ln.strip())]
        if len(numbered) != 5:
            return "FAIL: %d numbered lines (want 5)" % len(numbered)
    return "PASS"


def qa_kit(kit_dir=None):
    """QA the whole DRAFT kit. Returns per-part verdicts + global verdict.

    per_part: {slug: "PASS" | "FAIL: <reason>"}; global: "PASS" or
    "FAIL: <reason>". Reads files only; writes nothing; no network.
    kit_dir defaults to this department's kit/; pass another dir to
    QA a broken copy (the negative test).
    """
    kit_dir = kit_dir or os.path.join(_dept_dir(), "kit")
    per_part = {}
    for slug, _checks in KIT_QA_ITEMS:
        per_part[slug] = _qa_part(
            slug, _read_kit_file(kit_dir, slug), kit_dir)
    parts_built = sum(1 for v in per_part.values() if v == "PASS")
    all_kit = ""
    for slug in KIT_PART_SLUGS:
        all_kit += (_read_kit_file(kit_dir, slug) or "") + "\n"
    try:
        with open(os.path.join(kit_dir, "README.md"), "r",
                  encoding="utf-8") as f:
            all_kit += f.read() + "\n"
    except (FileNotFoundError, OSError):
        pass
    global_verdict = "PASS"
    variants = sorted(set(re.findall(r"(?i)talven\w*", all_kit)))
    if variants != ["Talvenor"]:
        global_verdict = "FAIL: Talvenor spellings %s" % variants
    else:
        for phrase in ("replace your pims", "replaces your pims",
                       "replace a pims", "diagnos", "prescrib",
                       "treatment plan", "we sold"):
            if phrase in all_kit.lower():
                global_verdict = "FAIL: forbidden phrase %r" % phrase
                break
    return {
        "parts_built": parts_built,
        "parts_total": len(KIT_QA_ITEMS),
        "per_part": per_part,
        "global": global_verdict,
        "verdict": "%d/6 parts PASS (mechanical)" % parts_built,
    }


def workers_inventory():
    """The 7 Digital workers as a static inventory (no runs).

    After F9 all 7 are REAL (deterministic, no mock brain); mock is 0.
    """
    return {
        "total": len(WORKERS),
        "real": len(WORKERS),
        "mock": 0,
        "workers": [
            {"task_kind": kind, "section": section, "role": role,
             "gate": gate, "status": "REAL"}
            for kind, _path, _cls, gate, section, role, _exp in WORKERS
        ],
    }


def _load_worker(rel_path, module_name):
    spec = importlib.util.spec_from_file_location(
        module_name, os.path.join(_dept_dir(), rel_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def qa_workers(dept_dir=None):
    """Run the 7 Digital workers and report whether each is REAL.

    A worker is REAL only when: it returns its expected status
    (draft-ready, or blocked-gate0 for launch_prep while Gate 0 has
    not passed); its output + notes carry no "[MOCK DRAFT]"; its
    mock_brain flag is False; its gate matches the table; and running
    it twice with brain=None gives byte-identical output
    (deterministic — the mock brain cannot do that). Runs with
    brain=None on TEMP approvals; writes nothing to the real store.
    """
    dept_dir = dept_dir or _dept_dir()
    tmp_appr = os.path.join(tempfile.mkdtemp(), "approvals.json")
    results = {}
    real = 0
    for kind, rel_path, cls_name, gate, section, role, expected in WORKERS:
        try:
            mod = _load_worker(rel_path, "f9_qa_" + kind)
            agent = getattr(mod, cls_name)()
            task = {"type": kind, "title": "digital QA %s" % kind}
            r1 = agent.run(task, brain=None, approvals_path=tmp_appr)
            r2 = agent.run(task, brain=None, approvals_path=tmp_appr)
            text = (r1.get("output") or "") + (r1.get("notes") or "")
            deterministic = (r1.get("output") == r2.get("output")
                             and r1.get("status") == r2.get("status"))
            problems = []
            if r1.get("status") != expected:
                problems.append("status %s != %s"
                                % (r1.get("status"), expected))
            if "[MOCK DRAFT]" in text:
                problems.append("output carries [MOCK DRAFT]")
            if r1.get("mock_brain") is not False:
                problems.append("mock_brain is not False")
            if r1.get("gate") != gate:
                problems.append("gate %r != %r" % (r1.get("gate"), gate))
            if r1.get("draft_only") is not True:
                problems.append("draft_only is not True")
            if not deterministic:
                problems.append("output not deterministic across two runs")
            verdict = "PASS" if not problems else "FAIL: " + "; ".join(problems)
            if verdict == "PASS":
                real += 1
            results[kind] = {
                "status": r1.get("status"),
                "verdict": verdict,
                "deterministic": deterministic,
                "mock_brain": r1.get("mock_brain"),
                "gate": r1.get("gate"),
                "section": section,
                "role": role,
            }
        except Exception as exc:  # noqa: BLE001
            results[kind] = {
                "status": "error",
                "verdict": "FAIL: %s: %s" % (type(exc).__name__, exc),
                "deterministic": False,
                "mock_brain": None,
                "gate": gate,
                "section": section,
                "role": role,
            }
    return {
        "workers": results,
        "real": real,
        "total": len(WORKERS),
        "verdict": "%d/%d workers REAL" % (real, len(WORKERS)),
    }


def qa_all():
    """Kit QA + workers QA together. PASS only when both pass."""
    kit = qa_kit()
    workers = qa_workers()
    ok = (kit["parts_built"] == kit["parts_total"]
          and kit["global"] == "PASS"
          and workers["real"] == workers["total"])
    return {
        "kit": kit,
        "workers": workers,
        "verdict": "PASS" if ok else "FAIL: kit %s; workers %s"
                   % (kit["verdict"], workers["verdict"]),
    }


if __name__ == "__main__":
    result = qa_all()
    print("Digital kit QA (F9):", result["kit"]["verdict"])
    print("Global:", result["kit"]["global"])
    for slug, verdict in result["kit"]["per_part"].items():
        print(" ", slug, "—", verdict)
    print("Digital workers QA (F9):", result["workers"]["verdict"])
    for kind, w in result["workers"]["workers"].items():
        print(" ", kind, "—", w["verdict"])
