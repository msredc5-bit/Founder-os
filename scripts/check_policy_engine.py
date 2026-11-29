#!/usr/bin/env python3
"""check_policy_engine.py — FOUNDER OS F4 self-check for the policy engine.

What it checks (pure evaluation — no I/O, no store, no network):
  1. policy_engine.py imports; PolicyEngine + evaluate_policy /
     check_policy aliases exist.
  2. Internal work is autonomous (research, report_compile,
     find_skill -> allow).
  3. External actions without a campaign policy are BLOCKED +
     escalated (send / publish / upload).
  4. Founder-only kinds always require per-action Founder approval
     (spend / contract / refund / delete / credential / security) —
     even inside a matching campaign policy.
  5. Permission short-circuit: an agent without the tool is
     blocked (permission-denied); the Chief may request gmail_send
     but still needs a campaign policy for the external action.
  6. Campaign policy matching: a matching policy allows; wrong
     template blocks; over-volume blocks; expired blocks;
     unapproved (no approved_by) blocks; missing fields block.
  7. Unknown kinds fail closed (require_founder_approval).
  8. The engine never approves execution: it imports only
     permissions (no live_tools / tool_calling / gateway), and an
     ALLOW decision is a policy answer only — the module docstring
     states the ApprovalGateway still applies.

Stdlib only. Run: python3 scripts/check_policy_engine.py
"""

import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
POLICY_ENGINE_PY = os.path.join(CEO_CORE_DIR, "policy_engine.py")

sys.path.insert(0, CEO_CORE_DIR)

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append(ok)
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
    return ok


def _policy(**overrides):
    policy = {
        "id": "campaign-check-001", "allowed_kinds": ["send"],
        "audience": "pa-plumbers", "templates": ["day4-batch"],
        "volume_per_day": 25, "frequency": "daily",
        "restrictions": ["no weekends"], "approved_by": "Boss",
        "approved_at": "2026-11-28T00:00:00Z", "expires_at": None,
    }
    policy.update(overrides)
    return policy


def main():
    # 1. Module imports; API exists.
    try:
        import policy_engine
        engine = policy_engine.PolicyEngine()
        ok = (callable(getattr(engine, "evaluate", None))
              and callable(getattr(engine, "evaluate_policy", None))
              and callable(getattr(engine, "check_policy", None))
              and callable(getattr(policy_engine, "evaluate", None)))
        check("policy_engine imports; evaluate/evaluate_policy/"
              "check_policy exist", ok, "")
    except Exception as e:  # noqa: BLE001
        check("policy_engine imports; evaluate/evaluate_policy/"
              "check_policy exist", False, str(e))
        return _finish()

    # 2. Internal work is autonomous.
    try:
        ok = all(
            engine.evaluate({"kind": k, "detail": "x"})["decision"]
            == "allow"
            for k in ("research", "report_compile", "find_skill",
                      "verification", "monitoring"))
        check("internal work autonomous (research/report_compile/"
              "find_skill/verification/monitoring -> allow)", ok, "")
    except Exception as e:  # noqa: BLE001
        check("internal work autonomous (research/report_compile/"
              "find_skill/verification/monitoring -> allow)", False, str(e))

    # 3. External without a policy: BLOCK + escalate.
    try:
        ok = all(
            (d := engine.evaluate({"kind": k, "detail": "x"}))["decision"]
            == "block" and d["rule"] == "no-campaign-policy"
            and d["escalate"] is True
            for k in ("send", "publish", "upload"))
        check("external without campaign policy -> block + escalate",
              ok, "")
    except Exception as e:  # noqa: BLE001
        check("external without campaign policy -> block + escalate",
              False, str(e))

    # 4. Founder-only always needs per-action approval.
    try:
        policy = _policy()
        ok = all(
            engine.evaluate({"kind": k, "campaign_policy": policy,
                             "detail": "x"})["decision"]
            == "require_founder_approval"
            for k in ("spend", "contract", "refund", "delete",
                      "credential", "security"))
        check("founder-only kinds need per-action approval even "
              "inside a policy", ok, "")
    except Exception as e:  # noqa: BLE001
        check("founder-only kinds need per-action approval even "
              "inside a policy", False, str(e))

    # 5. Permission short-circuit.
    try:
        d1 = engine.evaluate({"kind": "send",
                              "agent": "OutreachDrafter",
                              "tool": "gmail_send", "detail": "x"})
        d2 = engine.evaluate({"kind": "send",
                              "agent": "chief_of_staff_agency",
                              "tool": "gmail_send", "detail": "x"})
        check("permission short-circuit (worker w/o tool -> block; "
              "Chief w/o policy -> block)",
              d1["decision"] == "block"
              and d1["rule"] == "permission-denied"
              and d2["decision"] == "block"
              and d2["rule"] == "no-campaign-policy",
              f"d1={d1['rule']}, d2={d2['rule']}")
    except Exception as e:  # noqa: BLE001
        check("permission short-circuit (worker w/o tool -> block; "
              "Chief w/o policy -> block)", False, str(e))

    # 6. Campaign policy matching.
    try:
        policy = _policy()
        base = {"kind": "send", "agent": "chief_of_staff_agency",
                "tool": "gmail_send", "template": "day4-batch",
                "audience": "pa-plumbers", "volume": 25,
                "campaign_policy": policy, "detail": "x"}
        d_ok = engine.evaluate(dict(base))
        d_tpl = engine.evaluate(dict(base, template="other"))
        d_vol = engine.evaluate(dict(base, volume=26))
        d_exp = engine.evaluate(dict(
            base, campaign_policy=_policy(
                expires_at="2026-01-01T00:00:00Z")))
        d_unap = engine.evaluate(dict(
            base, campaign_policy=_policy(approved_by="")))
        d_nofield = engine.evaluate(dict(
            base, campaign_policy={"id": "bad"}))
        ok = (d_ok["decision"] == "allow"
              and d_ok["policy_id"] == "campaign-check-001"
              and d_tpl["decision"] == "block"
              and d_vol["decision"] == "block"
              and d_exp["decision"] == "block"
              and d_unap["decision"] == "block"
              and d_nofield["decision"] == "block")
        check("campaign policy match (allow) / wrong template / "
              "over volume / expired / unapproved / missing fields "
              "(all block)", ok,
              f"ok={d_ok['decision']}, tpl={d_tpl['decision']}, "
              f"vol={d_vol['decision']}, exp={d_exp['decision']}, "
              f"unap={d_unap['decision']}, nofield={d_nofield['decision']}")
    except Exception as e:  # noqa: BLE001
        check("campaign policy match (allow) / wrong template / "
              "over volume / expired / unapproved / missing fields "
              "(all block)", False, str(e))

    # 7. Unknown kinds fail closed.
    try:
        d1 = engine.evaluate({"kind": "teleport", "detail": "x"})
        d2 = engine.evaluate({})
        d3 = engine.evaluate("not a dict")
        ok = (d1["decision"] == "require_founder_approval"
              and d1["rule"] == "unknown-kind-fail-closed"
              and d2["decision"] == "require_founder_approval"
              and d3["decision"] == "require_founder_approval")
        check("unknown kinds fail closed (require_founder_approval)",
              ok, "")
    except Exception as e:  # noqa: BLE001
        check("unknown kinds fail closed (require_founder_approval)",
              False, str(e))

    # 8. The engine never approves execution (static check).
    try:
        with open(POLICY_ENGINE_PY, encoding="utf-8") as f:
            src = f.read()
        banned = [n for n in ("live_tools", "tool_calling",
                              "human_approval_gateway")
                  if f"import {n}" in src or f"from {n} " in src]
        doc_ok = ("never bypasses the gate" in src
                  and "ApprovalGateway" in src)
        check("engine never approves execution (imports only "
              "permissions; docstring states the gate still applies)",
              not banned and doc_ok,
              f"banned imports={banned}")
    except Exception as e:  # noqa: BLE001
        check("engine never approves execution (imports only "
              "permissions; docstring states the gate still applies)",
              False, str(e))

    return _finish()


def _finish():
    total = len(CHECKS)
    passed = sum(1 for c in CHECKS if c)
    print(f"\ncheck_policy_engine: {passed}/{total} PASS")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
