"""Kit Builder — builder of the Vet No-Show Recovery Kit's 6 parts (REAL worker, F9).

Role: read the blueprint (design) in kit-outline.md and the DRAFT kit
files in kit/ and return a report of the kit's 6 parts + the build order.
Gate: Boss's `ok` is needed to start building / use the output.
Gate 0 status: **NOT PASSED** — no rail approved; Polar is the verified
candidate, activation BLOCKED until Boss approves it; Lemon Squeezy is DEAD.
The kit's 6 parts exist as DRAFT files (kit/, 6/6) — this agent
reports them; it builds no new file, writes no file, marks nothing as
sold/launched, invents no client/testimonial/statistic, claims no
verified $49 sale exists, touches no network. Only a sale/launch claim
is blocked at Gate 0 (status `blocked-gate0`).
"""

import os
import sys

KIT_PRICE_USD_ONE_TIME = 49
KIT_LAUNCH_PRICE_USD_ONE_TIME = 39
BOOKING_LINK = "https://calendar.app.google/WLoxBfnLGTdjK3LB8"
PHONE = "+1 (947) 223-0244"
PA_LIST_TARGET = 100
GATED_ACTIONS = ("send", "publish", "spend", "delete")

KIT_PARTS = [
    ("reminder-cadence-pack", "Reminder Cadence Pack — T-72h / T-24h / T-2h SMS + email + call script"),
    ("same-day-rebooking", "Same-Day Rebooking Scripts — phone + in-person script"),
    ("waitlist-fill-sop", "Waitlist-Fill SOP — one-page SOP + call script"),
    ("no-show-log-tracker", "No-Show Log + $ Tracker — Sheets, with formulas"),
    ("deposit-policy-template", "Deposit / No-Show Policy Template — with attorney-review note"),
    ("front-desk-quick-card", "Front-Desk Quick Card — 5 lines, one page"),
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


def _gate0_status():
    """Reads the Status line of gate0-status.md — NOT PASSED unless PASSED is written (fail-closed)."""
    text = _read_dept_file("gate0-status.md")
    if text is None:
        return {"status": "NOT PASSED",
                "note": "gate0-status.md could not be read — fail-closed: treated as NOT PASSED."}
    for line in text.splitlines():
        stripped = line.strip().lstrip("*").strip()
        if stripped.startswith("Status:"):
            value = stripped[len("Status:"):].strip().lstrip("*").strip()
            if value.startswith("PASSED"):
                return {"status": "PASSED",
                        "note": "gate0-status.md says Status: PASSED."}
            return {"status": "NOT PASSED",
                    "note": "Gate 0 has not passed — no rail is approved yet; Polar is the verified candidate awaiting Boss's approval; the signup/payout test for the approved rail is Boss's step."}
    return {"status": "NOT PASSED",
            "note": "No Status line found in gate0-status.md — fail-closed: treated as NOT PASSED."}


KIT_PART_FILES = {
    "reminder-cadence-pack": "01-reminder-cadence-pack.md",
    "same-day-rebooking": "02-same-day-rebooking.md",
    "waitlist-fill-sop": "03-waitlist-fill-sop.md",
    "no-show-log-tracker": "04-no-show-log-tracker.md",
    "deposit-policy-template": "05-deposit-policy-template.md",
    "front-desk-quick-card": "06-front-desk-quick-card.md",
}


def _read_kit_parts():
    """Reads the DRAFT kit files in kit/ — per part: present + char count.
    Read-only; a missing file is reported, never invented."""
    dept = _dept_dir()
    parts = {}
    for slug, _name in KIT_PARTS:
        fname = KIT_PART_FILES.get(slug, "")
        try:
            with open(os.path.join(dept, "kit", fname), "r",
                      encoding="utf-8") as f:
                text = f.read()
            parts[slug] = {"present": True, "chars": len(text),
                           "file": fname}
        except (FileNotFoundError, OSError):
            parts[slug] = {"present": False, "chars": 0, "file": fname}
    return parts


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


class KitBuilderAgent:
    """Reports the DRAFT kit (6/6 parts in kit/) + build order — builds no new file itself."""

    task_kind = "kit_build"
    gate = "ok"
    section = "product"
    role = "Kit Builder"

    def run(self, task, brain=None, gateway=None, approvals_path=None):
        task = task or {}
        blocked = _gated_check(self, task, gateway, approvals_path)
        if blocked is not None:
            return blocked
        payload = task.get("payload") or {}
        gate0 = _gate0_status()
        blueprint = _read_dept_file("kit-outline.md")
        kit = _read_kit_parts()
        parts_built = sum(1 for p in kit.values()
                          if p["present"] and p["chars"] > 500)
        per_part = {slug: ("PASS" if kit[slug]["present"]
                           and kit[slug]["chars"] > 500 else "FAIL")
                    for slug, _n in KIT_PARTS}
        parts_text = "\n".join(
            "  %d. %s — %s (file: %s, chars: %d)" % (
                i, slug, name, kit[slug]["file"], kit[slug]["chars"])
            for i, (slug, name) in enumerate(KIT_PARTS, 1))
        build_order = (
            "Build order (kit-outline.md — after Gate 0, 3–4 weeks, 1 hour/day, $0):\n"
            "  Week 0 — Gate 0: Boss approves a rail (Polar is the verified candidate — NOT approved; Lemon Squeezy is DEAD) + signup/payout test (Boss's step)\n"
            "  Week 1 — Validate + list: check the cadence against AAHA/PetDesk (Gate 1); complete the PA list to 100\n"
            "  Week 2 — Build: build the 6 parts in Sheets/Docs; test the $ tracker formula on a sample; attorney-review note in the policy\n"
            "  Week 3 — Store + sales page: Approved-rail listing (Polar, once approved) + Gumroad (backup); sales page (Boss review)\n"
            "  Week 4 — Launch: 25 emails/day to 100 clinics (4 days); write replies + sales in a sheet")
        summary = (
            "DRAFT kit — Vet No-Show Recovery Kit ($49 one-time; launch price $39 for the first 30 buyers).\n"
            "Format: Google Sheets + Google Docs + copy-paste script. No code, no app, nothing to install.\n"
            "For whom: independent companion-animal vet clinic, 1–5 vets (not a corporate chain, not a solo mobile vet).\n"
            "The kit's 6 parts (DRAFT — %d/6 present, each > 500 chars):\n" % parts_built + parts_text + "\n" + build_order + "\n"
            "Blueprint source: kit-outline.md (present: %s, chars: %d). Kit files: kit/ (DRAFT, Gate 0 NOT PASSED — not for sale)." % (
                blueprint is not None, len(blueprint) if blueprint else 0))
        if payload.get("mark_sold") or payload.get("mark_launched"):
            return {"status": "blocked-gate0", "task_kind": self.task_kind,
                    "section": self.section, "gate0": gate0, "output": summary,
                    "parts_built": parts_built, "per_part": per_part,
                    "notes": "A sale/launch claim is blocked at Gate 0 — nothing was recorded as sold/launched, sales are still 0.",
                    "draft_only": True, "mock_brain": False, "gate": self.gate}
        # F7: the kit's 6 parts exist as DRAFT files — the agent reports
        # them (draft-ready); it does not build a new file. Only a
        # sale/launch claim is blocked at Gate 0.
        if gate0["status"] == "PASSED":
            note = ("Gate 0 has passed — the DRAFT kit is ready for QA + "
                    "listing. This agent builds no file; it reports the "
                    "DRAFT kit + build order.")
        else:
            note = ("Gate 0 NOT PASSED — the kit is DRAFT only, not for "
                    "sale. This agent builds no file; it reports the DRAFT "
                    "kit + build order.")
        output = summary
        return {"status": "draft-ready", "task_kind": self.task_kind,
                "section": self.section, "gate0": gate0, "output": output,
                "parts_built": parts_built, "per_part": per_part,
                "notes": note,
                "draft_only": True, "mock_brain": False, "gate": self.gate}
