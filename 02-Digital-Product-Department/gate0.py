"""Gate 0 — payment-rail decision gate for the Vet No-Show Recovery Kit (F7).

Gate 0, re-defined in F7 (2026-11-28):
  - Gate 0 passes ONLY when Boss approves a payment rail AND the
    signup/payout test for that rail passes (Boss's step, recorded in
    02-Digital-Product-Department/gate0-status.md as "Status: PASSED").
  - Lemon Squeezy (DEAD) — new store sign-ups closed 2026-11-16;
    payment processing stops 2027-03-31. Never test it, never list
    it as a live rail, never send Boss to its site.
  - Polar is the VERIFIED candidate (Starter $0/mo, 5% + $0.50/sale;
    a $49 sale nets $46.05; payout via Stripe Connect Express to Boss's
    own Bangladesh bank; account review up to 14 days) — activation
    BLOCKED until Boss approves Polar. Do NOT sign up, do NOT create
    any account, do NOT present Polar as approved.
  - Gumroad is the backup (pays a BD creator as an individual, not an
    LLC; not the chosen rail; ~12.9% + $0.80 effective, $100 min payout).
  - The status file (gate0-status.md) remains the only source for
    PASSED — this module never writes PASSED itself (fail-closed).
    If the file is missing/unreadable, or its Status line does not
    start with "PASSED", Gate 0 is NOT PASSED.

No execution path: stdlib only, no send/publish/spend/delete, no
network, no sign-ups, no file writes. This module only describes
the gate; it never acts on it.
"""

import os

# --- rail table (canonical — the Chief + agents + checks read this) --------
# status: "candidate" (verified, awaiting Boss's approval),
#         "dead" (closed, never test), "backup" (not the chosen rail).
# approved: False for every rail until Boss approves one by name.
RAILS = {
    "polar": {
        "name": "Polar",
        "status": "candidate",
        "approved": False,
        "verified": True,
        "fee": "5% + $0.50/sale (+1.5% non-US card)",
        "net_49_usd": 46.05,
        "payout": "Stripe Connect Express to Boss's own Bangladesh bank "
                  "account (Wise/Payoneer/Revolut virtual accounts will NOT work)",
        "review": "account review up to 14 days; $10 minimum payout; "
                  "7-day settlement delay for new orgs",
        "activation": "BLOCKED — needs Boss's Polar approval first "
                      "(pending since 2026-11-26). Do NOT sign up.",
    },
    "lemon_squeezy": {
        "name": "Lemon Squeezy (DEAD)",
        "status": "dead",
        "approved": False,
        "verified": False,
        "fee": "5% + $0.50 (was — no longer available)",
        "net_49_usd": None,
        "payout": "closed",
        "review": "new store sign-ups closed 2026-11-16; payment "
                  "processing stops 2027-03-31",
        "activation": "DEAD — never test, never list as a live rail.",
    },
    "gumroad": {
        "name": "Gumroad",
        "status": "backup",
        "approved": False,
        "verified": False,
        "fee": "~12.9% + $0.80 effective, $100 min payout",
        "net_49_usd": 41.88,
        "payout": "BD bank payout exists; must register as an individual, "
                  "not an LLC",
        "review": "not the chosen rail; fallback only if Polar fails",
        "activation": "BACKUP — only if the approved rail fails.",
    },
}

# The rail Boss has approved by name. None = no rail approved yet.
# This is set ONLY by Boss's word — never by code, never by a test.
APPROVED_RAIL = None

GATE0_RULE = (
    "Gate 0 passes only when Boss approves a payment rail by name AND "
    "the signup/payout test for that rail passes (Boss's step, recorded "
    "in gate0-status.md as 'Status: PASSED'). Until then Gate 0 is "
    "NOT PASSED and the kit cannot be sold or launched."
)

# The kit's 6 parts (from kit-outline.md — the blueprint's structure).
KIT_PARTS = [
    "reminder-cadence-pack",
    "same-day-rebooking",
    "waitlist-fill-sop",
    "no-show-log-tracker",
    "deposit-policy-template",
    "front-desk-quick-card",
]


def rail_status(name):
    """The rail's record, or None for an unknown rail name."""
    if not isinstance(name, str):
        return None
    return RAILS.get(name.strip().lower())


def rails_table():
    """The full rail table (a copy — callers cannot mutate the module's)."""
    return {k: dict(v) for k, v in RAILS.items()}


def approved_rail():
    """The rail Boss approved, or None. None today — no rail is approved."""
    return APPROVED_RAIL


def gate0_definition():
    """The re-defined Gate 0: rule + current state (no rail approved)."""
    return {
        "rule": GATE0_RULE,
        "status": "NOT PASSED",
        "approved_rail": APPROVED_RAIL,
        "candidate": "polar",
        "candidate_activation": RAILS["polar"]["activation"],
        "dead_rail": "lemon_squeezy",
        "source": "02-Digital-Product-Department/gate0-status.md",
    }


def next_steps():
    """The exact remaining steps (all need Boss — nothing here acts)."""
    return [
        "1. Boss approves a payment rail by name (Polar is the verified "
        "candidate, awaiting his approval since 2026-11-26).",
        "2. Boss does the signup/payout test for the approved rail "
        "(~15 min, $0): sign up as an individual, check that BD bank "
        "payout is available.",
        "3. Boss reports the result (pass / fail / what it said). "
        "Only then is gate0-status.md updated to 'Status: PASSED'.",
        "4. If the approved rail fails, the next rail is tested "
        "(Gumroad as backup). If all rails are closed, the product "
        "track is fully KILLed and Boss is told.",
    ]


def read_gate0_status(status_path):
    """Fail-closed read of gate0-status.md (same contract as the Chief's
    reader): PASSED only if the Status line's value starts with "PASSED".
    Missing/unreadable/no Status line -> NOT PASSED."""
    try:
        with open(status_path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (FileNotFoundError, OSError):
        return {"status": "NOT PASSED", "source": status_path,
                "note": "gate0-status.md could not be read — fail-closed: "
                        "treated as NOT PASSED."}
    for line in lines:
        stripped = line.strip().lstrip("*").strip()
        if stripped.startswith("Status:"):
            value = stripped[len("Status:"):].strip().lstrip("*").strip()
            if value.startswith("PASSED"):
                return {"status": "PASSED", "source": status_path,
                        "note": "gate0-status.md says Status: PASSED."}
            return {"status": "NOT PASSED", "source": status_path,
                    "note": "Gate 0 has not passed — no rail is approved "
                            "yet; Polar is the verified candidate awaiting "
                            "Boss's approval; the signup/payout test for "
                            "the approved rail is Boss's step."}
    return {"status": "NOT PASSED", "source": status_path,
            "note": "No Status line found in gate0-status.md — fail-closed: "
                    "treated as NOT PASSED."}


def gate0_passed(status_path):
    """True only when the status file says PASSED (fail-closed)."""
    return read_gate0_status(status_path)["status"] == "PASSED"


if __name__ == "__main__":
    print("Gate 0 (re-defined F7):", gate0_definition()["status"])
    print("Approved rail:", approved_rail())
    print("Candidate: Polar —", RAILS["polar"]["activation"])
    print("Dead rail: Lemon Squeezy —", RAILS["lemon_squeezy"]["review"])
    print("Rule:", GATE0_RULE)
