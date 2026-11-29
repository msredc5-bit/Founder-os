"""test_permissions.py — FOUNDER OS F10 (H4a) + F3 (H4b) regression tests.

Default-deny: an unidentified caller (agent_key None) is denied every
one of the 9 core tools. There is no legacy bypass path any more.
Identified agents keep exactly the table behaviour from before, and
non-core tools (e.g. send_email) are still ungoverned by this table.

F3 (H4b): the table covers every registry agent explicitly — 78 keys
(CEO + Chief + 8 managers + 68 unique worker classes; QAEngineer is
registered twice and shares one key). The 45 no-tool workers are
explicit empty sets (the DRAFT's "Gets no tool" decision), not
omissions, and no worker gained a gated tool.
"""

import json
import os
import re

import permissions


def test_unidentified_caller_denied_every_core_tool():
    for tool in ("draft_email", "status_read", "gmail_send",
                 "n8n_trigger", "booking_reply"):
        ok, reason = permissions.check_permission(None, tool)
        assert ok is False
        assert "default-deny" in reason


def test_identified_agents_keep_table_behaviour():
    ok, _ = permissions.check_permission("OutreachDrafter", "draft_email")
    assert ok is True
    ok, _ = permissions.check_permission("main_ceo_bot", "status_read")
    assert ok is True
    ok, reason = permissions.check_permission("OutreachDrafter",
                                              "gmail_send")
    assert ok is False and "not allowed" in reason
    ok, _ = permissions.check_permission("NoSuchAgent", "draft_email")
    assert ok is False


def test_non_core_tool_still_ungoverned_by_table():
    # send_email is not one of the 9 core tools — the table does not
    # govern it, even for an unidentified caller. (Its own registry
    # and gate decide.) This pins the scope of the F10 change: only
    # the 9 core tools moved to default-deny.
    ok, reason = permissions.check_permission(None, "send_email")
    assert ok is True and "not one of the 9 core tools" in reason

# ---------------------------------------------------------------------------
# FOUNDER OS F3 (H4b) — the table covers every registry agent explicitly.
# ---------------------------------------------------------------------------

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REGISTRY = os.path.join(
    _REPO_ROOT, "01-Agency-Department", "agents", "agent-registry",
    "registry.json")

# Task name -> worker class for the 4 shared WorkerBase files
# (01-Agency-Department/engine/workers/src/workers/).
_SHARED_TASK_TO_CLASS = {
    "acquisition.py": {
        "prospect_research": "ProspectResearcher",
        "outreach_draft": "OutreachDrafter",
        "reply_triage": "ReplyHandler",
        "negotiation_prep": "NegotiationCoach",
    },
    "marketing.py": {
        "content_plan": "ContentPlanner",
        "video_produce": "VideoProducer",
        "caption_write": "CaptionWriter",
        "publish_prep": "PublishPrep",
        "objection_sim": "ObjectionSimulator",
    },
    "admin.py": {
        "inbox_triage": "InboxTriager",
        "report_compile": "ReportCompiler",
        "schedule_help": "SchedulerAssistant",
    },
    "delivery.py": {
        "receptionist_build": "RetellBuilder",
        "receptionist_qa": "QAEngineer",
        "onboarding_draft": "OnboardingAgent",
    },
}


def _registry_worker_classes():
    """Every registry entry's worker class name, resolved from its file."""
    with open(_REGISTRY, encoding="utf-8") as f:
        entries = json.load(f)
    classes = []
    for entry in entries:
        worker_file = entry["worker_file"]
        base = os.path.basename(worker_file)
        with open(os.path.join(_REPO_ROOT, worker_file),
                  encoding="utf-8") as f:
            src = f.read()
        found = re.findall(r"^class\s+([A-Za-z_][A-Za-z0-9_]*)",
                           src, re.M)
        if base in _SHARED_TASK_TO_CLASS:
            task = re.search(r"\(([a-z_]+)\)", entry.get("notes", ""))
            assert task is not None, entry
            classes.append(_SHARED_TASK_TO_CLASS[base][task.group(1)])
        else:
            assert len(found) == 1, (worker_file, found)
            classes.append(found[0])
    return entries, classes


def test_table_covers_all_69_registry_entries():
    entries, classes = _registry_worker_classes()
    assert len(entries) == 69
    assert len(classes) == 69
    missing = [c for c in classes if c not in permissions.AGENT_TOOLS]
    assert missing == [], missing


def test_table_has_78_keys_and_no_new_gated_assignments():
    # 78 keys = CEO + Chief + 8 managers + 68 unique worker classes
    # (QAEngineer is registered twice and shares one key).
    assert len(permissions.AGENT_TOOLS) == 78
    holders = [a for a, tools in permissions.AGENT_TOOLS.items()
               if "gmail_send" in tools or "n8n_trigger" in tools]
    assert holders == ["chief_of_staff_agency"]
    assert set(permissions.GATE_REQUEST_ONLY) == {"chief_of_staff_agency"}


def test_f3_no_tool_workers_have_explicit_empty_sets():
    # The 45 F3 classes (46 registry entries, QAEngineer twice) — the
    # DRAFT's "Gets no tool" decision, wired explicitly, not omitted.
    no_tool = (
        "AISolutionArchitect", "AccessControlAgent", "AdCampaignAgent",
        "AutomationRDAgent", "BackupRecoveryAgent", "BillingInvoiceAgent",
        "CRMIntegrationAgent", "CRMManagerAgent",
        "CalendarIntegrationAgent", "CallMonitoringAgent",
        "CallScenarioTestingAgent", "ClientIntakeReceiverAgent",
        "ClientSuccessAgent", "ComplianceCalendarAgent",
        "ComplianceReviewAgent", "ContentPlanner",
        "ConversationDesigner", "DataValidationAgent", "DeploymentAgent",
        "DocumentManagementAgent", "ExpenseTrackingAgent",
        "InboxTriager", "MarketPositioningAgent",
        "N8nAutomationEngineer", "NegotiationCoach",
        "NewAIProductResearchAgent", "NewFeatureResearchAgent",
        "ObjectionSimulator", "OnboardingAgent",
        "ProductImprovementAgent", "PromptEngineeringAgent",
        "PrototypeBuilderAgent", "PublishPrep", "QAEngineer",
        "RenewalUpsellAgent", "RetellBuilder", "RetentionAgent",
        "SEOAgent", "SalesCloserAgent", "SecurityMonitoringAgent",
        "ServiceDeliveryManagerAgent", "SubscriptionTrackingAgent",
        "TechnologyEvaluationAgent", "VapiIntegrationAgent",
        "WorkflowTestingAgent",
    )
    assert len(no_tool) == 45
    for agent in no_tool:
        assert permissions.allowed_tools(agent) == frozenset(), agent
        ok, _ = permissions.check_permission(agent, "draft_email")
        assert ok is False
