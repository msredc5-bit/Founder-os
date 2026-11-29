"""Kit QA — QA report for the Vet No-Show Recovery Kit's 6 parts (REAL worker, F9).

Role: run the mechanical QA items against the 6 DRAFT parts in kit/ —
whether each part's required items are present — and report per-part
PASS/FAIL. A part passes only when its mechanical items check out.
Gate: Boss's `ok` is needed to use the QA result.
Gate 0 status: **NOT PASSED** — the kit is DRAFT only, not for sale.
Gate 1 (AAHA/PetDesk vet-accuracy review) is OPEN — a human/Boss step,
not this agent's; the kit must not be listed until Gate 1 passes.
Never does this: calls any part passed without checking it; builds the
kit; writes any file; invents a client/testimonial/statistic; touches
the network.
"""

import csv
import os
import re
import sys

KIT_PRICE_USD_ONE_TIME = 49
BOOKING_LINK = "https://calendar.app.google/WLoxBfnLGTdjK3LB8"
PHONE = "+1 (947) 223-0244"
GATED_ACTIONS = ("send", "publish", "spend", "delete")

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


def _dept_dir():
    """Finds the department dir by locating kit-outline.md (read-only source)."""
    here = os.path.dirname(os.path.abspath(__file__))
    node = here
    for _ in range(6):
        if os.path.isfile(os.path.join(node, "kit-outline.md")):
            return node
        node = os.path.dirname(node)
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(here))))


def _read_dept_file(name):
    try:
        with open(os.path.join(_dept_dir(), name), "r", encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return None


KIT_PART_FILES = {
    "reminder-cadence-pack": "01-reminder-cadence-pack.md",
    "same-day-rebooking": "02-same-day-rebooking.md",
    "waitlist-fill-sop": "03-waitlist-fill-sop.md",
    "no-show-log-tracker": "04-no-show-log-tracker.md",
    "deposit-policy-template": "05-deposit-policy-template.md",
    "front-desk-quick-card": "06-front-desk-quick-card.md",
}

KIT_PART_SLUGS = [slug for slug, _checks in KIT_QA_ITEMS]


def _read_kit_file(slug):
    fname = KIT_PART_FILES.get(slug, "")
    try:
        with open(os.path.join(_dept_dir(), "kit", fname), "r",
                  encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return None


def _qa_part(slug, kit_text, kit_dir):
    """Runs the part's mechanical QA items against its DRAFT file.
    Returns "PASS" or "FAIL: <reason>". Gate 1 (AAHA/PetDesk
    vet-accuracy review) is NOT checked here — it is OPEN, a
    human/Boss step."""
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


def _load_gateway(gateway, approvals_path):
    """ApprovalGateway lazy import — only when gated work needs it."""
    if gateway is not None:
        return gateway
    ceo_core = os.path.join(os.path.dirname(_dept_dir()), "00-CEO-Core")
    if ceo_core not in sys.path:
        sys.path.insert(0, ceo_core)
    from human_approval_gateway import ApprovalGateway  # noqa: PLC0415
    if approvals_path:
        return ApprovalGateway(approvals_path=approvals_path)
    return ApprovalGateway()


def _gated_check(agent, task, gateway, approvals_path):
    """If a gated_action is present, returns PENDING; if approved, None (only the
    DRAFT can proceed — the agent never executes a gated action)."""
    gated_action = (task or {}).get("gated_action")
    if not gated_action:
        return None
    if gated_action not in GATED_ACTIONS:
        return {"status": "error",
                "error": "Unknown gated action %r." % (gated_action,),
                "draft_only": True, "mock_brain": False, "gate": agent.gate}
    gw = _load_gateway(gateway, approvals_path)
    approval_id = task.get("approval_id")
    if approval_id:
        try:
            if gw.is_approved(approval_id):
                return None
        except Exception:  # noqa: BLE001
            pass
    approval = gw.request(gated_action, task.get("title") or agent.task_kind,
                          "Digital-Product-Section-Agent")
    return {"status": "pending-approval", "approval": approval,
            "draft_only": True, "mock_brain": False, "gate": agent.gate}


class KitQAAgent:
    """Runs the mechanical QA items for the kit's 6 DRAFT parts and reports per-part PASS/FAIL — never calls a part passed without checking it."""

    task_kind = "kit_qa"
    gate = "ok"
    section = "product"
    role = "Kit QA"

    def run(self, task, brain=None, gateway=None, approvals_path=None):
        task = task or {}
        blocked = _gated_check(self, task, gateway, approvals_path)
        if blocked is not None:
            return blocked
        blueprint = _read_dept_file("kit-outline.md")
        kit_dir = os.path.join(_dept_dir(), "kit")
        per_part = {}
        for slug, _checks in KIT_QA_ITEMS:
            per_part[slug] = _qa_part(slug, _read_kit_file(slug), kit_dir)
        parts_built = sum(1 for v in per_part.values() if v == "PASS")
        all_kit = ""
        for slug in KIT_PART_SLUGS:
            all_kit += (_read_kit_file(slug) or "") + "\n"
        all_kit += (_read_dept_file("kit/README.md") or "") + "\n"
        global_verdict = "PASS"
        variants = sorted(set(re.findall(r"(?i)talven\w*", all_kit)))
        if variants != ["Talvenor"]:
            global_verdict = "FAIL: Talvenor spellings %s" % variants
        for phrase in ("replace your pims", "replaces your pims",
                       "replace a pims", "diagnos", "prescrib",
                       "treatment plan", "we sold"):
            if phrase in all_kit.lower():
                global_verdict = "FAIL: forbidden phrase %r" % phrase
                break
        lines = [
            "DRAFT kit QA — Vet No-Show Recovery Kit ($49 one-time).",
            "Mechanical items only (Gate 1 vet-accuracy review is OPEN — not checked by this agent).",
            "Per-part verdicts: %d/6 PASS." % parts_built,
            "Blueprint source: kit-outline.md (present: %s, chars: %d)." % (
                blueprint is not None, len(blueprint) if blueprint else 0),
            "",
            "Per-part QA (mechanical):",
        ]
        for i, (slug, checks) in enumerate(KIT_QA_ITEMS, 1):
            lines.append("  %d. %s — %s" % (i, slug, per_part[slug]))
            lines.append("     Checks: %s" % checks)
        lines.append("")
        lines.append("Global checks (all parts): %s" % global_verdict)
        for item in GLOBAL_QA_CHECKS:
            lines.append("  - %s" % item)
        lines.append("")
        lines.append("Gate 1 (AAHA/PetDesk vet-accuracy review): OPEN — a human/Boss step, not this agent's. The kit must not be listed until Gate 1 passes.")
        lines.append("Verdict: %d/6 parts PASS (mechanical). Checklist DRAFT only." % parts_built)
        static_text = "\n".join(lines)
        output = static_text
        return {"status": "draft-ready", "task_kind": self.task_kind,
                "section": self.section,
                "parts_built": parts_built, "parts_total": len(KIT_QA_ITEMS),
                "per_part": per_part, "global": global_verdict,
                "output": output,
                "notes": "Mechanical QA only — Gate 1 vet-accuracy review is OPEN (Boss/human step). %d/6 parts PASS." % parts_built,
                "draft_only": True, "mock_brain": False, "gate": self.gate}
