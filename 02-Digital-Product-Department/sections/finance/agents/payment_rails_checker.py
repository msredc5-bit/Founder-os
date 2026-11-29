"""Payment-Rails Checker — Gate 0 test steps + record of Boss's result (REAL worker, F9).

Role: write the Gate 0 test steps and record Boss's result —
Boss approves a rail by name (Polar is the verified candidate, NOT
approved; Lemon Squeezy is DEAD), then the signup/payout test for the
approved rail; if the approved rail fails, the fallback order: the
next rail (Gumroad as backup).
Gate: no gate — this is only checking + recording.
Gate 0 status: **NOT PASSED** — this role watches Gate 0,
but never writes "PASSED" itself. Boss's result is recorded only when Boss
reports it (as a verbatim quote); this agent does not change the Status line
of gate0-status.md — it writes no file at all.
Never does this: signs up on any payment rail itself (Lemon Squeezy is DEAD, Polar is NOT approved);
says Gate 0 PASSED on its own; brings Etsy into the plan (closed for
Bangladesh — hard no); writes any file; touches the network.
"""

import os
import sys

BOOKING_LINK = "https://calendar.app.google/WLoxBfnLGTdjK3LB8"
PHONE = "+1 (947) 223-0244"
GATED_ACTIONS = ("send", "publish", "spend", "delete")

GATE0_STEPS = [
    "1. Boss approves a payment rail by name (Polar is the verified candidate — NOT approved; Lemon Squeezy is DEAD, never test it). No sign-up before the approval.",
    "2. Boss signs up on the approved rail as an individual (not MAINUDDIN LLC — the LLC is US-registered with no US bank, so individual is the right path).",
    "3. Look at the payout method — check whether BD bank payout is available (Polar: Stripe Connect Express to Boss's own BD bank; Wise/Payoneer/Revolut virtual accounts will NOT work).",
    "4. Tell Boss the result: pass / fail / what it said (a screenshot helps). Boss's step, ~15 min, $0.",
    "5. If the approved rail fails, test the backup rail — Gumroad (BD bank payout exists, must register as an individual, not an LLC).",
    "6. If all rails are closed, the product track is fully KILLed — the kit will not be built, Boss will be told.",
]

RAIL_FEES = [
    "Lemon Squeezy: DEAD — 5% + $0.50 was the old fee; new store sign-ups closed 2026-11-16, payment processing stops 2027-03-31.",
    "Polar: 5% + $0.50 ($49 sale nets $46.05); candidate, NOT approved.",
    "Gumroad: ~12.9% + $0.80 effective, $100 min payout.",
    "Etsy: hard no — closed for Bangladesh, never in the plan.",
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


class PaymentRailsCheckerAgent:
    """Writes Gate 0 test steps + records Boss's result — does not sign up."""

    task_kind = "gate0_check"
    gate = None
    section = "finance"
    role = "Payment-Rails Checker"

    def run(self, task, brain=None, gateway=None, approvals_path=None):
        task = task or {}
        blocked = _gated_check(self, task, gateway, approvals_path)
        if blocked is not None:
            return blocked
        payload = task.get("payload") or {}
        gate0 = _gate0_status()
        lines = [
            "Gate 0 — Approved-Rail Signup/Payout Test (test steps + record). Lemon Squeezy is DEAD; Polar is the verified candidate (NOT approved).",
            "Current status (read from gate0-status.md): %s." % gate0["status"],
            "",
            "Test steps (Boss's step, ~15 min, $0 — this agent never signs up itself):",
        ]
        lines.extend("  " + step for step in GATE0_STEPS)
        lines.append("")
        lines.append("Rail fees (research report §2, 2026-11-12):")
        lines.extend("  - " + fee for fee in RAIL_FEES)
        boss_result = (payload.get("boss_result") or "").strip()
        if boss_result:
            lines.append("")
            lines.append("Result reported by Boss (record only — verbatim quote, not this agent's verdict):")
            lines.append("  \"%s\"" % boss_result)
            lines.append("This agent never writes Gate 0 PASSED itself. Changing the Status line of gate0-status.md is a manual step on Boss's word — this agent writes no file.")
        else:
            lines.append("")
            lines.append("Boss's result has not arrived yet — it will be recorded only when Boss tests and reports it. This agent never writes PASSED/FAILED on its own.")
        static_text = "\n".join(lines)
        output = static_text
        return {"status": "draft-ready", "task_kind": self.task_kind,
                "section": self.section, "gate0": gate0,
                "boss_result_recorded": bool(boss_result),
                "output": output,
                "notes": "Gate 0's true status, read from gate0-status.md. No verdict without Boss's result.",
                "draft_only": True, "mock_brain": False, "gate": self.gate}
