"""Policy engine — FOUNDER OS F4 (policy engine, Layer 12 Governance).

A PURE evaluator for the bounded policy-based autonomous execution
decision (Boss, 2026-11-24). Given an action + context it returns
one decision — ALLOW, BLOCK, or REQUIRE_FOUNDER_APPROVAL — with the
reason and the rule that decided it. It performs NO action itself:
it never sends, publishes, spends, deletes, or approves anything.

Position: the engine sits BEHIND the existing approval gate
(permissions.py / ApprovalGateway). It never bypasses the gate —
an ALLOW here is not an approval; a gated action still needs the
Founder's exact gate word through the ApprovalGateway. The engine
only answers the policy question: "is this action inside the
bounds the Founder set?" The gate answers the execution question.

Decision rules (from the 2026-11-24 bounded decision, in order):
  1. FOUNDER-ONLY kinds — money, contracts, refunds, payments,
     deletion, credentials, security, deployment/production — ALWAYS
     require per-action Founder approval, even inside a campaign
     policy. No policy can cover them.
  2. PERMISSION first — when the action names a core tool, the F3
     permission table (permissions.check_permission) is consulted:
     a denial short-circuits to BLOCK. The engine evaluates against
     the completed 78-key table; it never grants a tool.
  3. EXTERNAL kinds (send / publish / upload — the repetitive
     campaign actions) — ALLOW only inside a pre-approved campaign
     policy that matches the action (see matches_policy). No
     matching policy exists today (none has ever been approved), so
     every external action is BLOCKED + escalated until the Founder
     approves a campaign policy.
  4. INTERNAL kinds — research, discovery, verification, CRM, QA,
     monitoring, delegation, reporting, drafting, planning, and the
     known internal task types — are AUTONOMOUS: ALLOW.
  5. UNKNOWN kinds fail closed: REQUIRE_FOUNDER_APPROVAL. An action
     the engine cannot classify is a human decision, never an
     automatic allow.

Campaign policy schema (no policy file exists in the repo — a
policy is a dict passed to evaluate(); the Founder approves one
by writing it down, not by code creating it):
  {"id": str, "allowed_kinds": [str, ...], "audience": str | [str],
   "templates": [str, ...], "volume_per_day": int,
   "frequency": str, "restrictions": [str, ...],
   "approved_by": str, "approved_at": str, "expires_at": str | None}
matches_policy() requires ALL of: kind allowed, template (when the
action names one) listed, audience (when the action names one)
covered, volume (when the action names one) within the daily cap,
approved_by present, not expired.

Decisions: "allow" | "block" | "require_founder_approval".
Every decision carries escalate=True except "allow" — a block or a
founder-approval requirement is always an escalation to a human.

Stdlib only. No I/O, no network, no send, no publish, no spend.
"""

import permissions

# Action kinds that are internal work — autonomous by the bounded
# decision (research, discovery, verification, CRM, QA, monitoring,
# delegation, reporting) + the concrete internal task types the
# Chiefs route today (their gated halves are separate actions).
INTERNAL_KINDS = frozenset({
    # Generic internal categories (2026-11-24 decision wording).
    "research", "discovery", "verification", "crm", "qa",
    "monitoring", "delegation", "reporting", "draft", "plan",
    "status_read", "skill_search", "find_skill",
    # Concrete internal task types (agency / products / content).
    "prospect_research", "content_plan", "caption_write",
    "report_compile", "schedule_help", "inbox_triage",
    "reply_triage", "negotiation_prep", "objection_sim",
    "receptionist_qa", "receptionist_build", "onboarding_draft",
    "video_produce", "publish_prep", "lead_chain", "lead_scoring",
    "gate0_check", "script_write", "market_research",
    "trend_analysis", "ideation", "copywriting", "seo", "analytics",
})

# Repetitive external actions — allowed ONLY inside a pre-approved
# campaign policy (none exists yet).
EXTERNAL_KINDS = frozenset({"send", "publish", "upload"})

# Always per-action Founder approval, whatever any policy says.
FOUNDER_ONLY_KINDS = frozenset({
    "spend", "contract", "refund", "payment", "delete",
    "credential", "security", "deploy", "production",
})

# Task type -> action kind, for callers that route task dicts
# (run_office / Chiefs) instead of naming a kind directly. A task
# type whose gated half is a separate action maps to its internal
# half here; the gated action is evaluated as its own action.
TASK_KIND = {
    "prospect_research": "prospect_research",
    "content_plan": "content_plan",
    "caption_write": "caption_write",
    "report_compile": "report_compile",
    "schedule_help": "schedule_help",
    "inbox_triage": "inbox_triage",
    "reply_triage": "reply_triage",
    "negotiation_prep": "negotiation_prep",
    "objection_sim": "objection_sim",
    "receptionist_qa": "receptionist_qa",
    "receptionist_build": "receptionist_build",
    "onboarding_draft": "onboarding_draft",
    "video_produce": "video_produce",
    "publish_prep": "publish_prep",
    "lead_chain": "lead_chain",
    "find_skill": "find_skill",
    "gate0_check": "gate0_check",
    "script_write": "script_write",
    "outreach_draft": "send",
    "publish_post": "publish",
    "send_email": "send",
    "upload_video": "upload",
}

# Required fields of a campaign policy dict (see module docstring).
CAMPAIGN_POLICY_FIELDS = (
    "id", "allowed_kinds", "audience", "templates",
    "volume_per_day", "frequency", "restrictions",
    "approved_by", "approved_at",
)


def kind_for_action(action):
    """The action kind for an action dict: explicit "kind" wins,
    else the task-type map, else the "type" field itself. None
    when the action names no kind at all."""
    if not isinstance(action, dict):
        return None
    kind = action.get("kind")
    if isinstance(kind, str) and kind.strip():
        return kind.strip()
    task_type = action.get("type")
    if isinstance(task_type, str) and task_type.strip():
        task_type = task_type.strip()
        return TASK_KIND.get(task_type, task_type)
    return None


def _parse_iso(value):
    """datetime from an ISO string, or None when unparseable."""
    if not isinstance(value, str):
        return None
    try:
        from datetime import datetime
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def matches_policy(action, policy):
    """(matched, reason) — is this action inside this campaign
    policy? ALL conditions must hold; the first failure names it.

    A policy dict is not trusted on shape alone: missing required
    fields, an unapproved policy (no approved_by), or an expired
    policy never matches.
    """
    if not isinstance(policy, dict):
        return False, "no campaign policy was supplied"
    for field in CAMPAIGN_POLICY_FIELDS:
        if field not in policy:
            return False, (f"campaign policy {policy.get('id')!r} is "
                           f"missing required field {field!r}")
    if not policy.get("approved_by"):
        return False, (f"campaign policy {policy.get('id')!r} has no "
                       "approved_by — it was never approved")
    expires_at = _parse_iso(policy.get("expires_at"))
    if expires_at is not None:
        from datetime import datetime, timezone
        if datetime.now(timezone.utc) > expires_at:
            return False, (f"campaign policy {policy.get('id')!r} "
                           "expired")
    kind = kind_for_action(action)
    allowed_kinds = policy.get("allowed_kinds") or []
    if kind not in allowed_kinds:
        return False, (f"kind {kind!r} is not in campaign policy "
                       f"{policy.get('id')!r} allowed_kinds")
    template = action.get("template")
    if isinstance(template, str) and template.strip():
        templates = policy.get("templates") or []
        if template not in templates:
            return False, (f"template {template!r} is not in campaign "
                           f"policy {policy.get('id')!r} templates")
    audience = action.get("audience")
    if isinstance(audience, str) and audience.strip():
        policy_audience = policy.get("audience")
        if isinstance(policy_audience, list):
            if audience not in policy_audience:
                return False, (f"audience {audience!r} is not in "
                               f"campaign policy {policy.get('id')!r} "
                               "audience")
        elif policy_audience != audience:
            return False, (f"audience {audience!r} does not match "
                           f"campaign policy {policy.get('id')!r} "
                           "audience")
    volume = action.get("volume")
    if isinstance(volume, int) and not isinstance(volume, bool):
        cap = policy.get("volume_per_day")
        if isinstance(cap, int) and volume > cap:
            return False, (f"volume {volume} exceeds campaign policy "
                           f"{policy.get('id')!r} cap {cap}/day")
    return True, (f"action is inside campaign policy "
                  f"{policy.get('id')!r}")


class PolicyEngine:
    """Pure evaluator for the bounded policy decision."""

    def evaluate(self, action, context=None):
        """Decide one action. Returns a decision dict:
        {"decision": "allow" | "block" | "require_founder_approval",
         "reason": str, "rule": str, "escalate": bool,
         "policy_id": str | None, "kind": str | None}.

        action: {"kind" | "type": str, "detail": str,
                 "agent": str | None, "tool": str | None,
                 "campaign_policy": dict | None, "template": str,
                 "audience": str, "volume": int}
        context: {"campaign_policy": dict} (a policy may also ride
        on the action itself).
        """
        if not isinstance(action, dict):
            return {
                "decision": "require_founder_approval",
                "reason": "action is not an object — cannot classify it",
                "rule": "unknown-kind-fail-closed",
                "escalate": True, "policy_id": None, "kind": None,
            }
        kind = kind_for_action(action)
        if kind is None:
            return {
                "decision": "require_founder_approval",
                "reason": "action names no kind — cannot classify it",
                "rule": "unknown-kind-fail-closed",
                "escalate": True, "policy_id": None, "kind": None,
            }
        # Rule 1 — founder-only kinds always need per-action approval.
        if kind in FOUNDER_ONLY_KINDS:
            return {
                "decision": "require_founder_approval",
                "reason": (f"kind {kind!r} always needs per-action "
                           "Founder approval (money / contract / refund "
                           "/ deletion / credential / security) — no "
                           "campaign policy can cover it"),
                "rule": "founder-only",
                "escalate": True, "policy_id": None, "kind": kind,
            }
        # Rule 2 — the permission table first, when a core tool is named.
        tool = action.get("tool")
        if isinstance(tool, str) and tool.strip():
            agent = action.get("agent")
            allowed, perm_reason = permissions.check_permission(
                agent, tool.strip())
            if not allowed:
                return {
                    "decision": "block",
                    "reason": (f"permission denied: {perm_reason}"),
                    "rule": "permission-denied",
                    "escalate": True, "policy_id": None, "kind": kind,
                }
        # Rule 3 — external actions only inside a matching policy.
        if kind in EXTERNAL_KINDS:
            policy = action.get("campaign_policy")
            if policy is None and isinstance(context, dict):
                policy = context.get("campaign_policy")
            matched, match_reason = matches_policy(action, policy)
            if matched:
                return {
                    "decision": "allow",
                    "reason": match_reason,
                    "rule": "inside-campaign-policy",
                    "escalate": False,
                    "policy_id": policy.get("id"),
                    "kind": kind,
                }
            return {
                "decision": "block",
                "reason": (f"external action {kind!r} is outside any "
                           f"pre-approved campaign policy: {match_reason}"),
                "rule": "no-campaign-policy",
                "escalate": True, "policy_id": None, "kind": kind,
            }
        # Rule 4 — internal work is autonomous.
        if kind in INTERNAL_KINDS:
            return {
                "decision": "allow",
                "reason": (f"kind {kind!r} is internal work — autonomous "
                           "under the bounded policy decision (2026-11-24)"),
                "rule": "internal-autonomous",
                "escalate": False, "policy_id": None, "kind": kind,
            }
        # Rule 5 — unknown kinds fail closed to a human.
        return {
            "decision": "require_founder_approval",
            "reason": (f"kind {kind!r} is not classified — a human must "
                       "decide"),
            "rule": "unknown-kind-fail-closed",
            "escalate": True, "policy_id": None, "kind": kind,
        }

    def evaluate_policy(self, action, context=None):
        """Alias for evaluate() — the name the 2026-11-27 audit's
        pinned test looked for (it asserted this API did not exist)."""
        return self.evaluate(action, context=context)

    def check_policy(self, action, context=None):
        """Alias for evaluate() — same decision, second name."""
        return self.evaluate(action, context=context)


# Backwards-compatible module-level entry point.
_default_engine = None


def evaluate(action, context=None):
    """Evaluate one action with the shared default engine."""
    global _default_engine
    if _default_engine is None:
        _default_engine = PolicyEngine()
    return _default_engine.evaluate(action, context=context)


if __name__ == "__main__":
    # Self-test — pure evaluation, no I/O, no store, no network.
    engine = PolicyEngine()
    d = engine.evaluate({"kind": "research", "detail": "prospect list"})
    assert d["decision"] == "allow" and d["rule"] == "internal-autonomous"
    d = engine.evaluate({"kind": "send", "detail": "Day 4 batch"})
    assert d["decision"] == "block" and d["rule"] == "no-campaign-policy"
    assert d["escalate"] is True
    d = engine.evaluate({"kind": "spend", "detail": "$5"})
    assert d["decision"] == "require_founder_approval"
    assert d["rule"] == "founder-only"
    d = engine.evaluate({"kind": "delete", "detail": "old record"})
    assert d["decision"] == "require_founder_approval"
    d = engine.evaluate({"kind": "teleport", "detail": "?"})
    assert d["decision"] == "require_founder_approval"
    assert d["rule"] == "unknown-kind-fail-closed"
    d = engine.evaluate({})
    assert d["decision"] == "require_founder_approval"
    # Permission short-circuit: a worker with no gmail_send assignment.
    d = engine.evaluate({"kind": "send", "agent": "OutreachDrafter",
                         "tool": "gmail_send", "detail": "x"})
    assert d["decision"] == "block" and d["rule"] == "permission-denied"
    # The Chief MAY request gmail_send — but without a campaign policy
    # the policy layer still blocks the external action.
    d = engine.evaluate({"kind": "send", "agent": "chief_of_staff_agency",
                         "tool": "gmail_send", "detail": "x"})
    assert d["decision"] == "block" and d["rule"] == "no-campaign-policy"
    # A matching campaign policy allows the same action.
    policy = {
        "id": "campaign-test-001", "allowed_kinds": ["send"],
        "audience": "pa-plumbers", "templates": ["day4-batch"],
        "volume_per_day": 25, "frequency": "daily",
        "restrictions": ["no weekends"], "approved_by": "Boss",
        "approved_at": "2026-11-28T00:00:00Z", "expires_at": None,
    }
    d = engine.evaluate(
        {"kind": "send", "agent": "chief_of_staff_agency",
         "tool": "gmail_send", "template": "day4-batch",
         "audience": "pa-plumbers", "volume": 25,
         "campaign_policy": policy, "detail": "x"})
    assert d["decision"] == "allow" and d["policy_id"] == "campaign-test-001"
    # Same policy, wrong template -> block. Over volume -> block.
    d = engine.evaluate(
        {"kind": "send", "agent": "chief_of_staff_agency",
         "tool": "gmail_send", "template": "other",
         "campaign_policy": policy, "detail": "x"})
    assert d["decision"] == "block"
    d = engine.evaluate(
        {"kind": "send", "agent": "chief_of_staff_agency",
         "tool": "gmail_send", "template": "day4-batch",
         "volume": 26, "campaign_policy": policy, "detail": "x"})
    assert d["decision"] == "block"
    # A policy never covers a founder-only kind.
    d = engine.evaluate(
        {"kind": "spend", "agent": "chief_of_staff_agency",
         "campaign_policy": policy, "detail": "$5"})
    assert d["decision"] == "require_founder_approval"
    print("policy_engine: OK (internal allow, external block without "
          "policy, founder-only, permission short-circuit, policy match)")
