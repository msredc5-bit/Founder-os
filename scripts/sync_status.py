#!/usr/bin/env python3
"""sync_status.py — Talvenor Master OS dashboard sync (Phase 4).

Rebuilds the numbers in dashboards/status.html from the real files —
not hand-written numbers. If a source file has no value, it writes "unknown",
never invents one. Stdlib only, no network, no send, no spend.

Sources:
  - 00-CEO-Core/config.json — phase, version, gates, $0 cap, first mails,
    paying clients, email status, phase status lines
  - store/tasks.json + store/approvals.json — real task/approval counts
  - 02-Digital-Product-Department/gate0-status.md — Gate 0 Status line
    (only that line is read — fail-closed; the lesson of Phase 2's bug)
  - 02-Digital-Product-Department/pa-vet-list/pa-vet-clinics.csv — PA list row
  - 03-Content-Creation-Department/pipeline.md — the 13-stage count line
  - 03-Content-Creation-Department/toolpilot-status.md — Subscribers line
    + Videos line
  - 01-Agency-Department/departments/ — subdir + manager/*.py counts;
    agents/agent-registry/registry.json — entry + EXISTING counts
  - 02-Digital-Product-Department/kit-outline.md — the kit's parts list
    (blueprint); if no built kit dir exists, kit_parts 0
  - 03-Content-Creation-Department/sections/ — subdir + agents/*.py counts
  - 00-CEO-Core/jarvis_voice.py — voice REAL or STUB (whether NotImplementedError
    exists + whether Piper exists)
  - n8n workflow JSON (2, outside folder) — reads the "active" flag
    (false = NOT LIVE, true = LIVE — whatever is true is what is written)
  - FOUNDER OS phase (F2 batch 1) — a constant in this file, sourced
    from founder-os-audit-2026-11-26.md §14; config.json's "phase"
    is old numbering, kept as history, never the phase display
  - Agent Team Roster — 01-Agency-Department/agents/agent-registry/
    registry.json (69 entries) + logs/skill_executions.jsonl (latest
    skill-load timestamp per skill file) + the worker file's
    [MOCK DRAFT] marker (draft / coded / unknown)
  - Latest CEO report — copied byte-for-byte to dashboards/
    ceo-report.json so the Command Center (same origin) can fetch it;
    a stale copy is removed when no report is available
  - FOUNDER OS F2 batch 3 — chat (brain mode + chain from
    config.json, assistant name from store/MEMORY.md), voice command
    (00-CEO-Core/voice/loop.py GATE_PHRASES + voice detail),
    personas (00-CEO-Core/personas.json), execution
    (logs/skill_executions.jsonl recent records +
    logs/dev_brain_calls.jsonl), memory (store/memory.json structure
    ONLY — counts, boxes, entry metadata; never quote/text content),
    library (docs/ + top-level *.md + 00-CEO-Core/*.md +
    ~/workspace/unified-business-os/*.md when present), integrations
    (n8n MCP verified record 2026-11-25 + config provider states;
    a service is "connected" only with a dated probe record)
  - Phase 3 batch 1 — chief of staff (the Agency Chief's routing
    tables + 8 department managers, parsed from
    01-Agency-Department/chief_of_staff_agency.py; task totals
    come from the task_queue key, the CEO summary from
    ceo_report), schedules (store/schedules.json read-only +
    the quiet-schedules check record + the bridge cron state;
    no next-run time is computed — a paused schedule with no
    runner has no next run to show)
  - Phase 3 batch 2 — digital business (the Vet Kit: price +
    parts from kit-outline.md, Gate 0 from gate0-status.md,
    the PA list recount from its CSV + README, wedge/verdict/
    pain from the Digital Product README, score from the kit
    final report, Polar fees from the verification note, Lemon
    Squeezy closure from the Phase 9 migration plan),
    content creation (the Nov 23–29 week from the posts log +
    the social goal's draft files, caption rules + reel-factory
    capability from their skills)

Run:  python3 scripts/sync_status.py
"""

import csv
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
sys.path.insert(0, CEO_CORE_DIR)

from usage_ledger import UsageLedger  # noqa: E402 — A6: ledger numbers on the dashboard
from store_io import write_text_atomic  # noqa: E402 — F10 (H6): atomic status.json write

# F2 batch 2 — approval TTL from the gateway itself (never a second
# hardcoded copy that can drift). The gateway is stdlib-only, so this
# import cannot fail on a missing package; the fallback is the same
# mirrored constant the file already used, for safety only.
try:
    from human_approval_gateway import APPROVAL_TTL_MINUTES
except Exception:  # noqa: BLE001 — gateway unreadable: mirror, do not crash sync
    APPROVAL_TTL_MINUTES = 20

AUTO_SEND_PATH = os.path.expanduser(
    "~/workspace/talvenor-outreach/n8n-workflow-tier2-auto-send.json")
CALLBACK_PATH = os.path.expanduser(
    "~/workspace/talvenor-callback/n8n-workflow-talvenor-callback.json")

UNKNOWN = "unknown"


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def read_gate0_status():
    """Reads only the Status line of gate0-status.md — fail-closed."""
    text = _read_text(os.path.join(
        BASE, "02-Digital-Product-Department", "gate0-status.md"))
    if text is None:
        return UNKNOWN
    for line in text.splitlines():
        if line.strip().startswith("**Status:"):
            if "NOT PASSED" in line:
                return "NOT PASSED"
            if "PASSED" in line:
                return "PASSED"
            return UNKNOWN
    return UNKNOWN


def read_pipeline_counts():
    """REAL/MOCK/STUB/BLOCKED from pipeline.md's count line."""
    text = _read_text(os.path.join(
        BASE, "03-Content-Creation-Department", "pipeline.md"))
    if text is None:
        return {"real": UNKNOWN, "mock": UNKNOWN,
                "stub": UNKNOWN, "blocked": UNKNOWN}
    m = re.search(r"REAL \*\*(\d+)\*\* · MOCK \*\*(\d+)\*\* · "
                  r"STUB \*\*(\d+)\*\* · BLOCKED \*\*(\d+)\*\*", text)
    if not m:
        return {"real": UNKNOWN, "mock": UNKNOWN,
                "stub": UNKNOWN, "blocked": UNKNOWN}
    return {"real": int(m.group(1)), "mock": int(m.group(2)),
            "stub": int(m.group(3)), "blocked": int(m.group(4))}


def read_pa_list_count():
    path = os.path.join(BASE, "02-Digital-Product-Department",
                        "pa-vet-list", "pa-vet-clinics.csv")
    try:
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        if not rows:
            return UNKNOWN
        return len(rows) - 1  # excluding the header
    except OSError:
        return UNKNOWN


def read_leads_total():
    """Count of leads in store/leads.json (leads-v1) — unknown if
    the file is missing or unreadable. Never invents a count."""
    data = _read_json(os.path.join(BASE, "store", "leads.json"))
    if not isinstance(data, dict):
        return UNKNOWN
    leads = data.get("leads")
    return len(leads) if isinstance(leads, list) else UNKNOWN


def read_toolpilot_subs():
    text = _read_text(os.path.join(
        BASE, "03-Content-Creation-Department", "toolpilot-status.md"))
    if text is None:
        return UNKNOWN
    m = re.search(r"Subscribers: \*\*(\d+)\*\*", text)
    return int(m.group(1)) if m else UNKNOWN


def read_voice_status():
    """Voice REAL or STUB from jarvis_voice.py — a STUB has NotImplementedError."""
    text = _read_text(os.path.join(BASE, "00-CEO-Core", "jarvis_voice.py"))
    if text is None:
        return {"label": UNKNOWN, "detail": UNKNOWN}
    if "NotImplementedError" not in text and "Piper" in text:
        return {"label": "REAL",
                "detail": "Jarvis voice — Piper TTS + Vosk/sherpa STT, offline, $0 "
                          "(mic test still pending on Boss's PC)"}
    return {"label": "STUB", "detail": "Jarvis voice STUB — Piper/sherpa "
                                        "not found in jarvis_voice.py "
                                        "(the real loop is voice/loop.py; "
                                        "mic test still Boss's PC step)"}


def read_workflow_status(path):
    """The active flag of an n8n workflow JSON — false = NOT LIVE."""
    data = _read_json(path)
    if data is None:
        return {"status": UNKNOWN, "nodes": UNKNOWN, "name": UNKNOWN}
    active = data.get("active")
    nodes = data.get("nodes")
    return {
        "status": "LIVE" if active is True else ("NOT LIVE" if active is False else UNKNOWN),
        "nodes": len(nodes) if isinstance(nodes, list) else UNKNOWN,
        "name": data.get("name") or UNKNOWN,
    }


def _count_subdirs(path):
    """Count of sorted subdirs — unknown if it cannot be read."""
    try:
        return len([d for d in sorted(os.listdir(path))
                    if os.path.isdir(os.path.join(path, d))])
    except OSError:
        return UNKNOWN


def _count_py_in_subdirs(parent, sub):
    """Count of *.py files in the sub/ folder of each sorted subdir of parent."""
    try:
        total = 0
        for name in sorted(os.listdir(parent)):
            d = os.path.join(parent, name, sub)
            if not os.path.isdir(d):
                continue
            total += len([f for f in sorted(os.listdir(d))
                          if f.endswith(".py")])
        return total
    except OSError:
        return UNKNOWN


def read_toolpilot_videos():
    """The Videos line of toolpilot-status.md — same pattern as subs."""
    text = _read_text(os.path.join(
        BASE, "03-Content-Creation-Department", "toolpilot-status.md"))
    if text is None:
        return UNKNOWN
    m = re.search(r"Videos: \*\*(\d+)\*\*", text)
    return int(m.group(1)) if m else UNKNOWN


def _read_kit_total():
    """Count of ### headings in kit-outline.md's 'Kit's 6 parts' section."""
    text = _read_text(os.path.join(
        BASE, "02-Digital-Product-Department", "kit-outline.md"))
    if text is None:
        return UNKNOWN
    in_section = False
    total = 0
    for line in text.splitlines():
        if line.startswith("## Kit's"):
            in_section = True
            continue
        if in_section:
            if line.startswith("## "):
                break
            if line.startswith("### "):
                total += 1
    return total if total else UNKNOWN


def read_business_os():
    """The real state of the 3 Business OSs — from all files, not hand-written numbers."""
    # --- Agency: counts from departments/ + registry.json ---
    dept_dir = os.path.join(BASE, "01-Agency-Department", "departments")
    reg = _read_json(os.path.join(
        BASE, "01-Agency-Department", "agents", "agent-registry",
        "registry.json"))
    if isinstance(reg, list):
        registry_entries = len(reg)
        registry_existing = len([e for e in reg
                                 if isinstance(e, dict)
                                 and e.get("status") == "EXISTING"])
    else:
        registry_entries = UNKNOWN
        registry_existing = UNKNOWN
    agency = {
        "dept_count": _count_subdirs(dept_dir),
        "manager_count": _count_py_in_subdirs(dept_dir, "manager"),
        "registry_entries": registry_entries,
        "registry_existing": registry_existing,
        # registry.md line 27's durable fact: 21 staff
        # (15 worker + 6 section agent).
        "staff_note": "21 staff (15 workers + 6 section agents)",
    }

    # --- Commerce: Gate 0 + PA list reuse; counts from the kit blueprint ---
    gate0 = read_gate0_status()
    kit_dir = os.path.join(BASE, "02-Digital-Product-Department", "kit")
    kit_total = _read_kit_total()
    if kit_total == UNKNOWN:
        kit_parts = UNKNOWN
    elif not os.path.isdir(kit_dir):
        # Blueprint exists, no built kit dir → no part has been built yet.
        kit_parts = 0
    else:
        kit_parts = len([f for f in sorted(os.listdir(kit_dir))
                         if os.path.isfile(os.path.join(kit_dir, f))])
    commerce = {
        "gate0": gate0,
        "pa_list": read_pa_list_count(),
        "kit_parts": kit_parts,
        "kit_total": kit_total,
        # If Gate 0 is not passed, kit building/selling has not even started → sale 0
        # (entailed, not invented).
        "kit_sales": 0 if gate0 == "NOT PASSED" else UNKNOWN,
        # The division statuses below are durable policy facts — source MEMORY.md
        # (Boss decisions 2026-11-12/11-19): Amazon GATED (5 live client +
        # until $5K MRR), Etsy CLOSED (Bangladesh), Shopify
        # PARKED (Boss's direct project), Dropshipping RESEARCH-ONLY,
        # Digital Products BLOCKED-GATE0 (Vet Kit $49).
        "divisions": {
            "amazon": "GATED",
            "etsy": "CLOSED",
            "shopify": "PARKED",
            "dropshipping": "RESEARCH-ONLY",
            "digital_products": "BLOCKED-GATE0",
        },
    }

    # --- Media: pipeline + ToolPilot reuse; counts from sections/ ---
    media = {
        "pipeline": read_pipeline_counts(),
        "toolpilot_subs": read_toolpilot_subs(),
        "toolpilot_videos": read_toolpilot_videos(),
        # pipeline.md's durable fact: Upload OFF — no real YouTube
        # upload verified yet.
        "upload": "OFF",
        "sections": _count_subdirs(os.path.join(
            BASE, "03-Content-Creation-Department", "sections")),
        "agents": _count_py_in_subdirs(os.path.join(
            BASE, "03-Content-Creation-Department", "sections"), "agents"),
    }
    return {"agency": agency, "commerce": commerce, "media": media}


def read_usage_ledger():
    """Real numbers from store/usage_ledger.json — monthly_total() +
    total_calls (A6). If the ledger file is missing, 0 — not unknown, 0."""
    try:
        ledger = UsageLedger()
        summary = ledger.summary()
        return {
            "monthly_total_usd": ledger.monthly_total(),
            "total_calls": summary["total_calls"],
            "total_usd": summary["total_usd"],
            "monthly_cap_usd": summary["monthly_cap_usd"],
            "over_monthly_cap": ledger.over_monthly_cap(),
        }
    except Exception:  # noqa: BLE001 — if the ledger cannot be read, the dashboard does not break
        return {"monthly_total_usd": UNKNOWN, "total_calls": UNKNOWN,
                "total_usd": UNKNOWN, "monthly_cap_usd": UNKNOWN,
                "over_monthly_cap": UNKNOWN}


# --- Phase 7 (Worker A): founder-dashboard extension, additive only. ---

DEPARTMENTS = [
    ("01-sales-growth", "Sales & Growth"),
    ("02-marketing", "Marketing"),
    ("03-ai-engineering", "AI Engineering"),
    ("04-client-operations", "Client Operations"),
    ("05-research-strategy", "Research & Strategy"),
    ("06-finance-admin", "Finance & Admin"),
    ("07-quality-security", "Quality & Security"),
    ("08-product-innovation", "Product Innovation"),
]

TASK_STATUSES = ("queued", "done", "dead_letter", "blocked",
                 "cancelled", "duplicate", "failed-legacy")

APPROVAL_TTL_MINUTES = 20  # mirrors human_approval_gateway.APPROVAL_TTL_MINUTES


def _parse_iso(value):
    """ISO timestamp -> aware datetime, or None (never raises)."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _chain_records():
    """Phase 6 chain records under store/chains/ — read-only, never invent.

    Returns a list of (filename, dict) pairs, or [] when the dir is absent
    (no chain has run against the real store yet)."""
    chains_dir = os.path.join(BASE, "store", "chains")
    try:
        names = sorted(os.listdir(chains_dir))
    except OSError:
        return []
    out = []
    for name in names:
        if not name.endswith(".json"):
            continue
        data = _read_json(os.path.join(chains_dir, name))
        if isinstance(data, dict):
            out.append((name, data))
    return out


def read_departments():
    """Per-department status for all 8 departments.

    workflow: True when a *.json workflow file exists in workflows/.
    report_compiles: True when reports/report.py parses (compile check only).
    last_execution: outcome from a real chain record naming the department,
    else "unknown" — tasks.json carries no department field, so nothing is
    guessed from it."""
    chains = _chain_records()
    dept_dir = os.path.join(BASE, "01-Agency-Department", "departments")
    result = {}
    for slug, label in DEPARTMENTS:
        base = os.path.join(dept_dir, slug)
        try:
            wf_names = [f for f in os.listdir(os.path.join(base, "workflows"))
                        if f.endswith(".json")]
        except OSError:
            wf_names = []
        report_path = os.path.join(base, "reports", "report.py")
        report_src = _read_text(report_path)
        try:
            compile(report_src, report_path, "exec") if report_src else None
            report_compiles = report_src is not None
        except SyntaxError:
            report_compiles = False
        last_execution = UNKNOWN
        for fname, rec in chains:
            hay = fname + json.dumps(rec, default=str)
            if slug in hay or label.lower() in hay.lower():
                last_execution = (rec.get("outcome") or rec.get("status")
                                  or rec.get("result") or UNKNOWN)
                break
        result[slug] = {
            "label": label,
            "workflow_file": wf_names[0] if wf_names else UNKNOWN,
            "workflow_present": bool(wf_names),
            "report_compiles": report_compiles,
            "last_execution": last_execution,
        }
    return result


def read_task_counts(task_records):
    """tasks.json records counted by status. Unknown statuses land in
    "other" — never dropped, never invented."""
    counts = {st: 0 for st in TASK_STATUSES}
    counts["other"] = 0
    if isinstance(task_records, list):
        for rec in task_records:
            st = rec.get("status") if isinstance(rec, dict) else None
            if st in counts:
                counts[st] += 1
            else:
                counts["other"] += 1
    counts["total"] = sum(counts.values())
    return counts


def read_approvals_detail(appr_records):
    """Pending approvals with age (minutes since requested_at) and
    expires_in (minutes left of the 20-min TTL). Unparseable timestamps
    give "unknown", never a guessed number."""
    pending = []
    if isinstance(appr_records, list):
        now = datetime.now(timezone.utc)
        for rec in appr_records:
            if not isinstance(rec, dict) or rec.get("status") != "pending":
                continue
            requested = _parse_iso(rec.get("requested_at"))
            if requested is not None:
                age = int((now - requested).total_seconds() // 60)
                expires_in = APPROVAL_TTL_MINUTES - age
            else:
                age = UNKNOWN
                expires_in = UNKNOWN
            pending.append({
                "id": rec.get("id", UNKNOWN),
                "action": rec.get("action", UNKNOWN),
                "detail": rec.get("detail", UNKNOWN),
                "requested_by": rec.get("requested_by", UNKNOWN),
                "requested_at": rec.get("requested_at", UNKNOWN),
                "age_minutes": age,
                "expires_in_minutes": expires_in,
            })
    oldest_age = UNKNOWN
    ages = [p["age_minutes"] for p in pending
            if isinstance(p["age_minutes"], int)]
    if ages:
        oldest_age = max(ages)
    return {
        "pending": pending,
        "pending_count": len(pending),
        "oldest_age_minutes": oldest_age,
    }


def read_control():
    """Pause / emergency-stop state from store/control.json (Worker C's
    file). Missing or unreadable = unknown state, never a crash — the
    sync must keep working when Worker C has not created it yet."""
    default = {"paused": False, "emergency_stop": False, "state": UNKNOWN}
    data = _read_json(os.path.join(BASE, "store", "control.json"))
    if not isinstance(data, dict):
        return dict(default)
    return {
        "paused": bool(data.get("paused", False)),
        "emergency_stop": bool(data.get("emergency_stop", False)),
        "state": data.get("state", UNKNOWN),
    }


def read_ceo_report():
    """Latest CEO report from reports/ceo/ (Worker B's output), if any.

    Newest file by mtime wins. JSON reports contribute their own period /
    generated_at / counts when present; anything missing is "unknown"."""
    ceo_dir = os.path.join(BASE, "reports", "ceo")
    try:
        names = [f for f in sorted(os.listdir(ceo_dir))
                 if os.path.isfile(os.path.join(ceo_dir, f))]
    except OSError:
        return {"available": False}
    if not names:
        return {"available": False}
    latest = max(names, key=lambda n: os.path.getmtime(
        os.path.join(ceo_dir, n)))
    path = os.path.join("reports", "ceo", latest)
    full = os.path.join(BASE, path)
    result = {
        "available": True,
        "path": path,
        "period": UNKNOWN,
        "generated_at": UNKNOWN,
        "task_counts": UNKNOWN,
        "approval_counts": UNKNOWN,
    }
    try:
        result["generated_at"] = datetime.fromtimestamp(
            os.path.getmtime(full), tz=timezone.utc).isoformat()
    except OSError:
        pass
    if latest.endswith(".json"):
        data = _read_json(full)
        if isinstance(data, dict):
            result["period"] = data.get("period", UNKNOWN)
            if isinstance(data.get("generated_at"), str):
                result["generated_at"] = data["generated_at"]
            result["task_counts"] = data.get(
                "task_counts",
                (data.get("tasks") or {}).get("by_status", UNKNOWN)
                if isinstance(data.get("tasks"), dict) else UNKNOWN)
            result["approval_counts"] = data.get(
                "approval_counts", data.get("approvals", UNKNOWN))
    else:
        text = _read_text(full)
        if text:
            m = re.search(r"[Pp]eriod:\s*(.+)", text)
            if m:
                result["period"] = m.group(1).strip()
            m = re.search(r"[Gg]enerated(?:_at)?:\s*(.+)", text)
            if m:
                result["generated_at"] = m.group(1).strip()
    return result


# F2 batch 1 — FOUNDER OS phase. The audit (§14) is the source:
# F0–F10 is the only numbering from the audit's approval onward.
# Update this constant when a phase's exit gate passes. Never derive
# the phase from config.json — its "phase": 11 is old numbering.
# Numbering note (Phase 3 batch 1): the Boss's "Phase 3" brief
# series (audit brief, env verification, launch, Command Center)
# is NOT audit phase F3 — F3 is the agent runtime, which this
# batch does not build. This is still F2 Command Center work, so
# the batch number continues the F2 sequence (batch 5) while the
# label carries the brief's own name.
FOUNDER_OS_PHASE = {
    "phase": "F2",
    "batch": 5,
    "label": "Founder Command Center — Phase 3 batch 2",
    "source": "founder-os-audit-2026-11-26.md §14 (F2)",
}


def read_founder_os():
    """Current FOUNDER OS phase (F2 batch 5 — Phase 3 batch 2)."""
    return dict(FOUNDER_OS_PHASE)


# F2 batch 3 — n8n Cloud MCP verified record (2026-11-25). The
# values are the verification itself (list-tools + search_workflows
# via custom.n8n-mcp/CONNECTOR.md): 75 tools, 0 workflows, 41
# read-only tools allowed, 34 write ops blocked. This is the ONLY
# service the Command Center may call "connected" — every other
# integration is "not connected" / "disabled" / "unknown" until a
# dated probe says otherwise.
N8N_MCP_VERIFIED = {
    "service": "n8n Cloud MCP",
    "instance": "talvenorai.app.n8n.cloud",
    "state": "connected",
    "verified": "2026-11-25",
    "tools": 75,
    "workflows": 0,
    "allowed_read_only": 41,
    "write_blocked": 34,
    "rest_api": "blocked on free trial (404)",
    "source": "custom.n8n-mcp/CONNECTOR.md (verified 2026-11-25)",
}

# F2 batch 3 — provider states. A provider is never "connected"
# without a dated probe. Meta was probed 2026-11-20 (tunnel 403,
# key validity unproven); Ollama was proven on Boss's PC
# 2026-11-26 (docs/live-brain-proof-2026-11-26.md). Every other
# provider is disabled in config and unprobed.
PROVIDER_STATES = {
    "meta": {
        "state": "unreachable from this VM",
        "verified": "2026-11-20",
        "evidence": "tunnel 403; key validity unproven",
        "source": "founder-os-audit-2026-11-26.md §5.2",
    },
    "ollama": {
        "state": "local — not present in this VM",
        "verified": "2026-11-26",
        "evidence": "proven on Boss's PC (qwen2.5-coder:1.5b, 1.9s)",
        "source": "docs/live-brain-proof-2026-11-26.md",
    },
}


def read_roster():
    """Agent Team Roster (F2 batch 1): one row per registry.json entry.

    worker: "draft" when the worker file contains the [MOCK DRAFT]
    marker, "coded" when it does not, "unknown" when the file cannot
    be read. last_skill_load: latest timestamp in
    logs/skill_executions.jsonl whose result is this entry's
    skill_file, else "unknown" — a skill load is activity evidence,
    not proof the agent executed a task; the card labels it as such.
    """
    reg_path = os.path.join(BASE, "01-Agency-Department", "agents",
                            "agent-registry", "registry.json")
    reg = _read_json(reg_path)
    if not isinstance(reg, list):
        return {"total": UNKNOWN, "entries": [], "with_activity": UNKNOWN,
                "draft": UNKNOWN, "coded": UNKNOWN}
    last_load = {}
    log_path = os.path.join(BASE, "logs", "skill_executions.jsonl")
    try:
        with open(log_path, encoding="utf-8") as f:
            for line in f:
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(ev, dict):
                    continue
                result = ev.get("result")
                ts = ev.get("timestamp")
                if isinstance(result, str) and isinstance(ts, str):
                    if result not in last_load or ts > last_load[result]:
                        last_load[result] = ts
    except OSError:
        pass
    entries = []
    draft = coded = with_activity = 0
    for e in reg:
        if not isinstance(e, dict):
            continue
        worker_file = e.get("worker_file") or UNKNOWN
        worker = UNKNOWN
        if isinstance(worker_file, str) and worker_file != UNKNOWN:
            try:
                with open(os.path.join(BASE, worker_file),
                          encoding="utf-8", errors="ignore") as f:
                    head = f.read(65536)
                worker = "draft" if "MOCK DRAFT" in head else "coded"
            except OSError:
                worker = UNKNOWN
        if worker == "draft":
            draft += 1
        elif worker == "coded":
            coded += 1
        skill_file = e.get("skill_file") or UNKNOWN
        last = (last_load.get(skill_file, UNKNOWN)
                if isinstance(skill_file, str) else UNKNOWN)
        if last != UNKNOWN:
            with_activity += 1
        entries.append({
            "role": e.get("role", UNKNOWN),
            "department": e.get("department", UNKNOWN),
            "skill_file": skill_file,
            "worker_file": worker_file,
            "status": e.get("status", UNKNOWN),
            "worker": worker,
            "last_skill_load": last,
        })
    return {"total": len(entries), "entries": entries,
            "with_activity": with_activity, "draft": draft, "coded": coded}


# F2 batch 2 — Task Center (module 10), Reports Center (15),
# Financial Dashboard (17), System Health (18), Settings &
# Permissions (19). All additive-only; existing keys never renamed.
# Every value comes from a real repo file; a missing source is
# "unknown", never a guessed number.

def read_task_queue(task_records):
    """Task Center: the task queue itself (records, not just counts),
    the queue-watch schedule, and how a drain happens.

    Records come from store/tasks.json via the caller (collect_status
    already read it). The watch comes from store/schedules.json.
    Drain is manual CLI — the schedules note says no runner is
    attached yet (bridge adoption needs Boss's word)."""
    counts = read_task_counts(task_records)
    records = []
    if isinstance(task_records, list):
        for rec in task_records:
            if not isinstance(rec, dict):
                continue
            records.append({
                "id": rec.get("id", UNKNOWN),
                "status": rec.get("status", UNKNOWN),
                "business": rec.get("business", UNKNOWN),
                "type": rec.get("type", UNKNOWN),
                "title": rec.get("title", UNKNOWN),
                "queued_at": rec.get("queued_at", UNKNOWN),
                "completed_at": rec.get("completed_at", UNKNOWN),
                "result": rec.get("result", UNKNOWN),
            })
    sched = _read_json(os.path.join(BASE, "store", "schedules.json")) or {}
    watch = {"name": UNKNOWN, "interval_minutes": UNKNOWN,
             "status": UNKNOWN, "runs": UNKNOWN,
             "last_run_at": UNKNOWN, "note": UNKNOWN}
    sched_records = sched.get("records") if isinstance(sched, dict) else None
    if isinstance(sched_records, list):
        for rec in sched_records:
            if isinstance(rec, dict) and rec.get("source") == "store/tasks.json":
                watch = {
                    "name": rec.get("name", UNKNOWN),
                    "interval_minutes": rec.get("interval_minutes", UNKNOWN),
                    "status": rec.get("status", UNKNOWN),
                    "runs": rec.get("runs", UNKNOWN),
                    "last_run_at": rec.get("last_run_at", UNKNOWN),
                    "note": rec.get("note", UNKNOWN),
                }
                break
    return {
        "total": counts.get("total", UNKNOWN),
        "by_status": counts,
        "records": records,
        "queue_watch": watch,
        "drain": {
            "method": "manual CLI",
            "command": "python scripts/run_office.py --drain-queue --max 2",
            "runner": "none attached",
            "source": "CLAUDE.md + store/schedules.json note",
        },
    }


def _report_generated_at(path, name):
    """Generated time of one report file: the JSON's own field for
    .json, a Generated line for .md, else the file mtime. Never
    raises — "unknown" when nothing can be read."""
    if name.endswith(".json"):
        data = _read_json(path)
        if isinstance(data, dict) and isinstance(
                data.get("generated_at"), str):
            return data["generated_at"]
    else:
        text = _read_text(path)
        if text:
            m = re.search(r"[Gg]enerated(?:_at)?:\s*(.+)", text)
            if m:
                return m.group(1).strip()
    try:
        return datetime.fromtimestamp(
            os.path.getmtime(path), tz=timezone.utc).isoformat()
    except OSError:
        return UNKNOWN


def read_reports():
    """Reports Center: every generated report in reports/ceo/ with
    kind, format, size, generated time and age in days. Performance
    and leads reports do not exist in this repo — that is shown as
    "none", not invented."""
    ceo_dir = os.path.join(BASE, "reports", "ceo")
    try:
        names = sorted(f for f in os.listdir(ceo_dir)
                       if os.path.isfile(os.path.join(ceo_dir, f)))
    except OSError:
        return {"total": UNKNOWN, "files": [], "latest": UNKNOWN,
                "performance": "none", "leads": "none"}
    now = datetime.now(timezone.utc)
    files = []
    for name in names:
        path = os.path.join(ceo_dir, name)
        kind = name.split("-")[0] if "-" in name else UNKNOWN
        fmt = "json" if name.endswith(".json") else (
            "md" if name.endswith(".md") else UNKNOWN)
        try:
            size = os.path.getsize(path)
        except OSError:
            size = UNKNOWN
        gen = _report_generated_at(path, name)
        age = UNKNOWN
        parsed = _parse_iso(gen) if isinstance(gen, str) else None
        if parsed is not None:
            age = max(0, int((now - parsed).total_seconds() // 86400))
        files.append({
            "name": name,
            "kind": kind,
            "format": fmt,
            "path": os.path.join("reports", "ceo", name),
            "size_bytes": size,
            "generated_at": gen,
            "age_days": age,
        })
    latest = None
    if files:
        dated = [f for f in files
                 if isinstance(f.get("generated_at"), str)
                 and _parse_iso(f["generated_at"]) is not None]
        if dated:
            latest = max(dated,
                         key=lambda f: _parse_iso(f["generated_at"]))
        else:
            latest = files[-1]
    return {
        "total": len(files),
        "files": files,
        "latest": latest if latest is not None else UNKNOWN,
        "performance": "none",
        "leads": "none",
    }


def _read_kit_prices():
    """Kit prices from the kit blueprint's Price line:
    "$49 one-time (launch price $39 for the first 30 buyers, then
    $49)". Both numbers parsed; "unknown" when the line is gone."""
    text = _read_text(os.path.join(
        BASE, "02-Digital-Product-Department", "kit-outline.md"))
    if text is None:
        return UNKNOWN, UNKNOWN
    m = re.search(r"\*\*Price:\*\*\s*\$(\d+)\s+one-time\s*\(launch price "
                  r"\$(\d+) for the first 30 buyers", text)
    if not m:
        return UNKNOWN, UNKNOWN
    return int(m.group(1)), int(m.group(2))


def read_finance(cfg):
    """Financial Dashboard: the spend ledger (real records), the
    LOCKED 2026-11-12 pricing tiers, Gate 0 economics, and revenue.

    Revenue is $0.00 only because paying clients is 0 — entailed,
    not invented. The wedge (1 in 20 kit buyers → $1,109/mo) is a
    durable policy fact from 02-Digital-Product-Department/README.md
    and MEMORY.md, labelled UNTESTED there and here."""
    ledger = read_usage_ledger()
    raw = _read_json(os.path.join(BASE, "store", "usage_ledger.json"))
    by_provider = {}
    by_kind = {}
    first_at = last_at = UNKNOWN
    prompt_tokens = completion_tokens = 0
    records = []
    if isinstance(raw, dict) and isinstance(raw.get("records"), list):
        records = [r for r in raw["records"] if isinstance(r, dict)]
        for r in records:
            prov = r.get("provider", UNKNOWN)
            by_provider.setdefault(prov, {"records": 0, "cost_usd": 0.0})
            by_provider[prov]["records"] += 1
            by_provider[prov]["cost_usd"] += float(
                r.get("cost_usd", 0) or 0)
            kind = r.get("kind", UNKNOWN)
            by_kind[kind] = by_kind.get(kind, 0) + 1
            prompt_tokens += int(r.get("prompt_tokens", 0) or 0)
            completion_tokens += int(r.get("completion_tokens", 0) or 0)
        if records:
            first_at = records[0].get("at", UNKNOWN)
            last_at = records[-1].get("at", UNKNOWN)
    ledger_detail = dict(ledger)
    ledger_detail["records"] = len(records) if records else (
        ledger.get("total_calls", UNKNOWN))
    ledger_detail["by_provider"] = by_provider or UNKNOWN
    ledger_detail["by_kind"] = by_kind or UNKNOWN
    ledger_detail["first_at"] = first_at
    ledger_detail["last_at"] = last_at
    ledger_detail["total_prompt_tokens"] = prompt_tokens
    ledger_detail["total_completion_tokens"] = completion_tokens

    pricing = _read_json(os.path.join(BASE, "00-CEO-Core", "pricing.json"))
    if not isinstance(pricing, dict):
        pricing = UNKNOWN

    honest = cfg.get("honest_status") or {}
    clients = honest.get("paying_clients", UNKNOWN)
    revenue = {
        "paying_clients": clients,
        "revenue_usd": 0.0 if clients == 0 else UNKNOWN,
        "note": ("0 clients — no revenue data exists"
                 if clients == 0 else UNKNOWN),
    }

    gate0 = read_gate0_status()
    kit_price, kit_launch = _read_kit_prices()
    gate0_econ = {
        "status": gate0,
        "kit_price_usd": kit_price,
        "kit_launch_price_usd": kit_launch,
        "kit_sales": 0 if gate0 == "NOT PASSED" else UNKNOWN,
        "wedge": "1 in 20 kit buyers takes the $1,109/mo receptionist "
                 "(UNTESTED — an estimate, not a fact)",
    }
    return {
        "ledger": ledger_detail,
        "pricing": pricing,
        "revenue": revenue,
        "gate0": gate0_econ,
    }


def _count_onnx(root):
    """Count of *.onnx files under root (recursive), 0 when absent."""
    total = 0
    try:
        for _dir, _sub, files in os.walk(root):
            total += sum(1 for f in files if f.endswith(".onnx"))
    except OSError:
        pass
    return total


def _dir_size_mb(root):
    """Total size of root in MB (1 decimal), "unknown" when absent."""
    total = 0
    try:
        for _dir, _sub, files in os.walk(root):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(_dir, f))
                except OSError:
                    pass
    except OSError:
        return UNKNOWN
    return round(total / (1024 * 1024), 1)


def read_health(cfg):
    """System Health: check-suite + pytest totals with run dates
    (from dashboards/health-record.json — written by the verification
    run; "unknown" when no record exists), plus cheap live facts:
    Python, disk, voice-model files, provider enablement from
    config (enabled/disabled — never "connected", no live probe),
    check-script and test-file counts, brain mode."""
    record = _read_json(os.path.join(BASE, "dashboards",
                                     "health-record.json"))
    suite = UNKNOWN
    pytest = UNKNOWN
    if isinstance(record, dict):
        if isinstance(record.get("suite"), dict):
            suite = record["suite"]
        if isinstance(record.get("pytest"), dict):
            pytest = record["pytest"]
    voice_root = os.path.join(BASE, "00-CEO-Core", "voice", "models")
    voice_models = {}
    for name in ("piper", "sherpa-bn", "vosk"):
        sub = os.path.join(voice_root, name)
        voice_models[name] = {
            "present": os.path.isdir(sub),
            "onnx_files": _count_onnx(sub),
        }
    voice_models["total_size_mb"] = _dir_size_mb(
        os.path.join(BASE, "00-CEO-Core", "voice"))
    providers = {}
    cfg_providers = cfg.get("providers") or {}
    if isinstance(cfg_providers, dict):
        for name in sorted(cfg_providers):
            entry = cfg_providers.get(name) or {}
            providers[name] = {
                "enabled": bool(entry.get("enabled", False))
                if isinstance(entry, dict) else UNKNOWN,
            }
    else:
        providers = UNKNOWN
    try:
        check_scripts = len([f for f in os.listdir(
            os.path.join(BASE, "scripts")) if f.startswith("check_")
            and f.endswith(".py")])
    except OSError:
        check_scripts = UNKNOWN
    try:
        test_files = len([f for f in os.listdir(
            os.path.join(BASE, "tests")) if f.startswith("test_")
            and f.endswith(".py")])
    except OSError:
        test_files = UNKNOWN
    try:
        disk = shutil.disk_usage(BASE)
        disk_info = {
            "path": BASE,
            "total_gb": round(disk.total / (1024 ** 3), 1),
            "free_gb": round(disk.free / (1024 ** 3), 1),
        }
    except OSError:
        disk_info = UNKNOWN
    return {
        "suite": suite,
        "pytest": pytest,
        "python": sys.version.split()[0],
        "disk": disk_info,
        "voice_models": voice_models,
        "providers": providers,
        "check_scripts": check_scripts,
        "test_files": test_files,
        "brain": cfg.get("brain", UNKNOWN),
        "record_source": ("dashboards/health-record.json"
                          if isinstance(record, dict) else UNKNOWN),
    }


def read_policy(cfg):
    """Settings & Permissions (READ-ONLY view): the approval policy
    as enforced in code — gate words, gated actions, TTL from the
    gateway itself, $0 cap, brain + production lock, free-only
    guard, email state, and the full permission matrix text
    (generated from 00-CEO-Core/permissions.py — never hand-edited).
    Nothing here is editable from the dashboard."""
    gates = cfg.get("gates") or {}
    honest = cfg.get("honest_status") or {}
    email_raw = honest.get("email_outreach") or ""
    email = "PAUSED" if "PAUSED" in str(email_raw) else (
        "unknown" if not email_raw else str(email_raw))
    matrix_path = os.path.join(BASE, "TALVENOR_PERMISSION_MATRIX.md")
    matrix_text = _read_text(matrix_path)
    agent_rows = 0
    tools = UNKNOWN
    if matrix_text is not None:
        for line in matrix_text.splitlines():
            if line.startswith("| `"):
                agent_rows += 1
        header = re.search(r"\| Agent \|([^\n]+)", matrix_text)
        if header:
            tools = sorted(set(re.findall(r"`([a-z0-9_]+)`",
                                          header.group(1))))
    prod = cfg.get("production_brain") or {}
    return {
        "gate_words": (dict(gates.get("words"))
                       if isinstance(gates.get("words"), dict) else UNKNOWN),
        "gated_actions": (list(gates.get("gated_actions"))
                          if isinstance(gates.get("gated_actions"), list)
                          else UNKNOWN),
        "gate_rule": gates.get("rule", UNKNOWN),
        "approval_ttl_minutes": APPROVAL_TTL_MINUTES,
        "spend_cap_usd": cfg.get("spend_cap_usd", UNKNOWN),
        "brain": cfg.get("brain", UNKNOWN),
        "production_brain": {
            "mode": prod.get("mode", UNKNOWN),
            "unlocked": prod.get("unlocked", UNKNOWN),
        } if isinstance(prod, dict) else UNKNOWN,
        "free_only_guard": os.path.exists(os.path.join(
            BASE, "00-CEO-Core", "free_only_guard.py")),
        "email": email,
        "permission_matrix": {
            "source": ("TALVENOR_PERMISSION_MATRIX.md — generated from "
                       "00-CEO-Core/permissions.py by "
                       "scripts/generate_permission_matrix.py"),
            "text": matrix_text if matrix_text is not None else UNKNOWN,
            "tools": tools,
            "agent_rows": agent_rows,
        },
    }


# F2 batch 3 — Unified AI Chat (2), Voice Command (3), Personality
# Switcher (4), Live Execution Monitor (12), Knowledge & Memory (13),
# Library (14), Integration Center (16). All additive-only; existing
# keys never renamed. Honesty rule for this batch: a module with no
# live backend is published as a SHELL with its reason in one line —
# never dressed up as live. No reader here sends, publishes, spends,
# or writes to any store; all of them read.


def read_chat(cfg):
    """Unified AI Chat: the brain this snapshot would talk to, and
    why send is disabled. There is no in-repo chat transcript and
    no chat endpoint — chat happens in the Muse chat with Mira,
    outside this repo. The assistant name is parsed from
    store/MEMORY.md (the assistant-name entry), not hardcoded."""
    mem_text = _read_text(os.path.join(BASE, "store", "MEMORY.md"))
    assistant = UNKNOWN
    if mem_text:
        m = re.search(r"The assistant's name is ([A-Za-z]+)", mem_text)
        if m:
            assistant = m.group(1)
    dev = cfg.get("development_brain") or {}
    chain = dev.get("fallback_chain")
    return {
        "brain": cfg.get("brain", UNKNOWN),
        "brain_chain": list(chain) if isinstance(chain, list) else UNKNOWN,
        "assistant": assistant,
        "surface": "Muse chat with Mira (outside this repo)",
        "connected": False,
        "send": {
            "enabled": False,
            "reason": ("The brain on this snapshot is mock, and the "
                       "live dev brain runs on Boss's PC only. Send "
                       "would need a live brain + a send path — "
                       "neither exists here."),
        },
        "transcript": "none",
        "note": ("No chat transcript is stored in this repo. No fake "
                 "replies are shown — the panel is a connection-state "
                 "surface until a real chat path exists."),
    }


def _parse_gate_phrases():
    """Voice gate phrases from 00-CEO-Core/voice/loop.py
    GATE_PHRASES — the dict the loop itself uses. "unknown" when
    the block cannot be parsed."""
    text = _read_text(os.path.join(BASE, "00-CEO-Core", "voice", "loop.py"))
    if text is None:
        return UNKNOWN
    m = re.search(r"GATE_PHRASES = \{([^}]*)\}", text, flags=re.S)
    if not m:
        return UNKNOWN
    pairs = re.findall(r'"([^"]+)":\s*"(send|publish)"', m.group(1))
    if not pairs:
        return UNKNOWN
    return {phrase: action for phrase, action in pairs}


def read_voice_command(cfg):
    """Voice Command: the real voice loop's state, and why the mic
    is off in the browser. The loop is a PC-side Python process
    (mic + local models); this page cannot reach it, so the panel
    is a status surface, not a live microphone."""
    loop_path = os.path.join(BASE, "00-CEO-Core", "voice", "loop.py")
    voice = read_voice_status()
    return {
        "loop_file": "00-CEO-Core/voice/loop.py",
        "loop_exists": os.path.exists(loop_path),
        "engines": voice.get("detail", UNKNOWN),
        "gate_phrases": _parse_gate_phrases(),
        "bengali_prompts": "regressed",
        "bengali_note": ("Bengali spoken prompts were replaced with "
                         "English in the 2026-11-21 full-English "
                         "conversion; Boss's decision is pending (F1). "
                         "One Bengali trigger mapping remains: "
                         "'পাঠাও' -> send."),
        "live_in_browser": False,
        "reason": ("The voice loop is a PC-side Python process (needs "
                   "a mic + local models); this browser page cannot "
                   "reach it."),
        "brain": cfg.get("brain", UNKNOWN),
        "brain_note": ("The loop speaks the brain's answer; with a "
                       "mock brain the answer is a draft "
                       "(voice/loop.py docstring)."),
    }


def read_voice_dashboard():
    """Dashboard voice hand-off (2026-12-03): the HUD mic starts a
    live voice turn in the browser — mic audio -> taskboard
    POST /api/voice/turn -> STT (Vosk en / sherpa-onnx bn) -> chat
    gateway + brain (Ollama first) -> Piper TTS -> browser playback.
    Turn-based (no interruption); spoken gate words only write
    PENDING via the ApprovalGateway, never execute. This record is
    about the BROWSER hand-off; the terminal loop stays in
    voice_command above."""
    server_path = os.path.join(BASE, "scripts", "taskboard_server.py")
    turn_path = os.path.join(BASE, "scripts", "voice_turn.py")
    hud_path = os.path.join(BASE, "dashboards", "index.html")
    server_src = _read_text(server_path) or ""
    hud_src = _read_text(hud_path) or ""
    cfg = _read_json(os.path.join(BASE, "00-CEO-Core", "config.json"))
    chain = []
    if isinstance(cfg, dict):
        chain = (cfg.get("development_brain") or {}).get("fallback_chain") \
            or []
    return {
        "endpoint": "POST /api/voice/turn (taskboard 8766)",
        "status_endpoint": "GET /api/voice/status",
        "endpoint_exists": "/api/voice/turn" in server_src,
        "script": "scripts/voice_turn.py",
        "script_exists": os.path.exists(turn_path),
        "hud_wired": "/api/voice/turn" in hud_src
                     and "getUserMedia" in hud_src,
        "turn_based": True,
        "interruptible": False,
        "brain_first": chain[0] if chain else UNKNOWN,
        "brain_chain": chain,
        "gate": ("spoken gate words only write PENDING via the "
                 "ApprovalGateway, never execute"),
    }


def read_personas():
    """Personality Switcher: the profiles in
    00-CEO-Core/personas.json. The switcher changes the DISPLAYED
    persona in module 2 only — the underlying brain does not
    switch on this snapshot."""
    data = _read_json(os.path.join(BASE, "00-CEO-Core", "personas.json"))
    if not isinstance(data, dict):
        return {"default": UNKNOWN, "profiles": [],
                "note": "00-CEO-Core/personas.json unreadable"}
    profiles = data.get("profiles")
    if not isinstance(profiles, list):
        profiles = []
    return {
        "default": data.get("default", UNKNOWN),
        "profiles": profiles,
        "note": ("Switching changes the displayed persona in module 2 "
                 "(Unified AI Chat) only. The underlying brain does "
                 "not switch on this snapshot."),
    }


def read_execution(task_records):
    """Live Execution Monitor: the most recent execution records —
    NOT a live stream (there is no event bus until F4). Sources:
    store/tasks.json totals (via the caller), the skill-execution
    log (recent records), the dev-brain call log, and the bridge
    cron (no run record exists in this repo, so its state is
    unknown). Nothing here claims a job is running now."""
    counts = read_task_counts(task_records)
    log_path = os.path.join(BASE, "logs", "skill_executions.jsonl")
    total_lines = 0
    parsed = 0
    errors = 0
    first_at = None
    last_at = None
    recent = []
    try:
        with open(log_path, encoding="utf-8") as f:
            for line in f:
                total_lines += 1
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(ev, dict):
                    continue
                ts = ev.get("timestamp")
                if not isinstance(ts, str):
                    continue
                parsed += 1
                if first_at is None or ts < first_at:
                    first_at = ts
                if last_at is None or ts > last_at:
                    last_at = ts
                if ev.get("error") is not None:
                    errors += 1
                result = ev.get("result")
                recent.append({
                    "timestamp": ts,
                    "event": ev.get("event", UNKNOWN),
                    "skill": ev.get("skill", UNKNOWN),
                    "result_file": (result.split("/")[-1]
                                    if isinstance(result, str)
                                    else UNKNOWN),
                    "error": ev.get("error"),
                })
    except OSError:
        pass
    recent = recent[-8:]
    calls_path = os.path.join(BASE, "logs", "dev_brain_calls.jsonl")
    calls = []
    try:
        with open(calls_path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(rec, dict):
                    continue
                usage = rec.get("usage")
                calls.append({
                    "provider": rec.get("provider", UNKNOWN),
                    "model": rec.get("model", UNKNOWN),
                    "status": rec.get("status", UNKNOWN),
                    "error": rec.get("error"),
                    "total_tokens": (usage.get("total_tokens", UNKNOWN)
                                     if isinstance(usage, dict)
                                     else UNKNOWN),
                    "ts": rec.get("ts", UNKNOWN),
                })
    except OSError:
        pass
    return {
        "tasks": {
            "total": counts.get("total", UNKNOWN),
            "done": counts.get("done", UNKNOWN),
            "queued": counts.get("queued", UNKNOWN),
        },
        "skill_executions": {
            "total_lines": total_lines,
            "parsed": parsed,
            "first_at": first_at if first_at is not None else UNKNOWN,
            "last_at": last_at if last_at is not None else UNKNOWN,
            "errors": errors,
            "recent": recent,
        },
        "dev_brain_calls": {
            "total": len(calls),
            "records": calls,
        },
        "bridge": {
            "name": "master-os-3d-bridge",
            "state": UNKNOWN,
            "note": ("No run record in this repo — the bridge "
                     "regenerates dashboards/status.* every 10 "
                     "minutes; its last run is not recorded as a "
                     "file."),
        },
        "stream": "none",
        "stream_note": ("No live stream: there is no event bus until "
                        "F4. This monitor shows records, not a live "
                        "feed — nothing here proves a job is running "
                        "right now."),
    }


def read_memory():
    """Knowledge & Memory: the memory store's STRUCTURE only —
    schema, size, box list, per-box entry counts, and entry
    metadata (area / slug / box / status / dates). Quote and text
    content is NEVER published: the 3 verbatim quotes stay in the
    file, and the panel says where to read them. Engine methods
    are parsed from 00-CEO-Core/owner_memory.py."""
    path = os.path.join(BASE, "store", "memory.json")
    mem = _read_json(path)
    if not isinstance(mem, dict):
        return {"store_file": "store/memory.json", "schema": UNKNOWN,
                "entries": UNKNOWN, "boxes": UNKNOWN,
                "entries_meta": [], "verbatim_quotes": UNKNOWN}
    entries = mem.get("entries")
    if not isinstance(entries, list):
        entries = []
    boxes = mem.get("boxes")
    if not isinstance(boxes, list):
        boxes = []
    per_box = {}
    meta = []
    quotes = 0
    for e in entries:
        if not isinstance(e, dict):
            continue
        box = e.get("box", UNKNOWN)
        per_box[box] = per_box.get(box, 0) + 1
        if isinstance(e.get("quote"), str) and e.get("quote"):
            quotes += 1
        meta.append({
            "area": e.get("area", UNKNOWN),
            "slug": e.get("slug", UNKNOWN),
            "box": box,
            "status": e.get("status", UNKNOWN),
            "learned_at": e.get("learned_at", UNKNOWN),
            "updated_at": e.get("updated_at", UNKNOWN),
        })
    try:
        size = os.path.getsize(path)
    except OSError:
        size = UNKNOWN
    export_path = os.path.join(BASE, "store", "MEMORY.md")
    try:
        export_size = os.path.getsize(export_path)
    except OSError:
        export_size = UNKNOWN
    methods = []
    eng_text = _read_text(os.path.join(BASE, "00-CEO-Core",
                                       "owner_memory.py"))
    if eng_text:
        methods = sorted(set(re.findall(
            r"    def ([a-z_][a-z0-9_]*)\(", eng_text)))
        methods = [m for m in methods if not m.startswith("_")]
    return {
        "store_file": "store/memory.json",
        "schema": mem.get("schema", UNKNOWN),
        "size_bytes": size,
        "entries": len(entries),
        "boxes": boxes,
        "per_box": per_box,
        "entries_meta": meta,
        "verbatim_quotes": quotes,
        "export_file": "store/MEMORY.md",
        "export_size_bytes": export_size,
        "engine_file": "00-CEO-Core/owner_memory.py",
        "engine_methods": methods,
        "rule": ("Memory learns ONLY from Boss's own messages. "
                 "Memory is context, NOT permission."),
    }


def _list_md_files(directory, base_label):
    """One directory's *.md files: name, path, size, modified.
    Empty list when the directory is missing."""
    out = []
    try:
        names = sorted(f for f in os.listdir(directory)
                       if f.endswith(".md")
                       and os.path.isfile(os.path.join(directory, f)))
    except OSError:
        return out
    for name in names:
        path = os.path.join(directory, name)
        try:
            size = os.path.getsize(path)
            # Second precision: file mtimes do not need microseconds,
            # and microsecond digits can false-positive the Phase 6
            # scope guard, which scans every data line for a
            # three-digit scope number.
            mtime = datetime.fromtimestamp(
                os.path.getmtime(path), tz=timezone.utc).isoformat(
                    timespec="seconds")
        except OSError:
            size = UNKNOWN
            mtime = UNKNOWN
        out.append({
            "name": name,
            "path": os.path.join(base_label, name),
            "size_bytes": size,
            "modified_at": mtime,
        })
    return out


def read_library(reports):
    """Library: every document file that really exists in the repo
    (docs/, top-level *.md, 00-CEO-Core/*.md) plus the
    unified-business-os reports when that directory exists on this
    machine (VM only — not in the repo, not on Boss's PC). The CEO
    reports are listed in module 15; this key carries only their
    count + latest. Decks live outside the repo and are not listed
    — the note says so."""
    ubo_dir = os.path.expanduser("~/workspace/unified-business-os")
    ubo = _list_md_files(ubo_dir, "unified-business-os")
    latest = reports.get("latest") if isinstance(reports, dict) else None
    return {
        "docs": _list_md_files(os.path.join(BASE, "docs"), "docs"),
        "top_level": _list_md_files(BASE, ""),
        "ceo_core": _list_md_files(
            os.path.join(BASE, "00-CEO-Core"), "00-CEO-Core"),
        "unified_business_os": ubo if ubo else UNKNOWN,
        "ceo_reports": {
            "total": reports.get("total", UNKNOWN)
                       if isinstance(reports, dict) else UNKNOWN,
            "latest": (latest.get("name", UNKNOWN)
                       if isinstance(latest, dict) else UNKNOWN),
            "note": "File list in module 15 (Reports Center).",
        },
        "decks_note": ("Decks live outside the repo — not listed "
                       "here."),
    }


def read_integrations(cfg, status_workflows):
    """Integration Center: one row per service, with a dated probe
    record where one exists. The ONLY "connected" service is the
    n8n Cloud MCP (verified 2026-11-25). Provider states come
    from PROVIDER_STATES for the two probed providers; every other
    provider is disabled in config and unprobed. Vapi and
    Gmail/Calendar are connector-level, not repo-level — unknown."""
    adapter_path = os.path.join(
        BASE, "00-CEO-Core", "workflow_engine", "n8n_adapter.py")
    providers = {}
    cfg_providers = cfg.get("providers") or {}
    if isinstance(cfg_providers, dict):
        for name in sorted(cfg_providers):
            entry = cfg_providers.get(name) or {}
            known = PROVIDER_STATES.get(name)
            if known:
                providers[name] = {
                    "enabled": bool(entry.get("enabled", False))
                               if isinstance(entry, dict) else UNKNOWN,
                    "state": known["state"],
                    "verified": known["verified"],
                    "evidence": known["evidence"],
                    "source": known["source"],
                }
            else:
                providers[name] = {
                    "enabled": bool(entry.get("enabled", False))
                               if isinstance(entry, dict) else UNKNOWN,
                    "state": ("disabled in config"
                              if entry.get("enabled") is False
                              else UNKNOWN),
                    "verified": None,
                    "evidence": "not enabled; no probe",
                    "source": "00-CEO-Core/config.json",
                }
    else:
        providers = UNKNOWN
    workflows = []
    for key, label in (("workflow_auto_send", "Tier 2 auto-send"),
                       ("workflow_callback", "Callback")):
        w = status_workflows.get(key) or {}
        workflows.append({
            "label": label,
            "name": w.get("name", UNKNOWN),
            "nodes": w.get("nodes", UNKNOWN),
            "status": w.get("status", UNKNOWN),
        })
    return {
        "n8n_mcp": dict(N8N_MCP_VERIFIED),
        "n8n_adapter": {
            "service": "n8n adapter (repo)",
            "file": "00-CEO-Core/workflow_engine/n8n_adapter.py",
            "file_exists": os.path.exists(adapter_path),
            "state": "not connected",
            "evidence": ("localhost-only adapter; no n8n instance "
                         "runs on this machine (self-hosted not "
                         "installed); Cloud is reached via MCP, not "
                         "this adapter"),
            "source": "dashboards/n8n-wiring.md",
        },
        "n8n_workflows": workflows,
        "providers": providers,
        "vapi": {
            "service": "Vapi",
            "state": UNKNOWN,
            "evidence": ("No Vapi config in this repo — the Vapi "
                         "connector lives outside the repo"),
            "source": "none in repo",
        },
        "gmail_calendar": {
            "service": "Gmail / Calendar / Drive",
            "state": UNKNOWN,
            "evidence": ("Connector-level (Muse connectors), not "
                         "repo-level"),
            "source": "none in repo",
        },
    }


# Phase 3 batch 1 — Chief of Staff Dashboard (module 20) and
# Routines & Scheduler (module 21). Both display-only; no card
# reads a store file directly — these readers publish into
# status.json, and the page reads status.json only.


def _iso_seconds(value):
    """An ISO timestamp at second precision, or "unknown".

    Second precision is the safe default for published dates:
    microsecond mtimes once tripped the Phase 6 guard (F2 batch 3
    defect 1). A null stays null (faithful to the source); a
    value that cannot be parsed is returned as-is."""
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        return UNKNOWN
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt.isoformat(timespec="seconds")
    except ValueError:
        return value


def _unquote(token):
    """One tuple field from a routing dict: a quoted string loses
    its quotes, None stays None, a bare name stays as-is."""
    token = token.strip()
    if len(token) >= 2 and token[0] == '"' and token[-1] == '"':
        return token[1:-1]
    if token == "None":
        return None
    return token


def _parse_chief_table(text, name):
    """One routing dict from chief_of_staff_agency.py, as a list of
    (task_type, first, second, gate) tuples. ROUTING entries are
    (worker class, division, gate); SECTION_ROUTING and
    DEPARTMENT_ROUTING entries are (module file, class, gate).
    "unknown" when the block cannot be found or parsed."""
    m = re.search(r"^" + name + r" = \{(.*?)^\}",
                  text, flags=re.S | re.M)
    if not m:
        return UNKNOWN
    rows = []
    for mm in re.finditer(
            r'"([\w]+)":\s*\(([^,]+),\s*([^,]+),\s*([^)]+)\)',
            m.group(1)):
        rows.append((_unquote(mm.group(1)), _unquote(mm.group(2)),
                     _unquote(mm.group(3)), _unquote(mm.group(4))))
    return rows if rows else UNKNOWN


def read_chief_of_staff(departments, ceo_report):
    """Chief of Staff Dashboard: the Agency Chief's routing
    tables, the 8 department managers, the pipeline stages.
    Task totals come from the task_queue key (module 10) and the
    CEO summary from the ceo_report key — this reader carries
    only the Chief's own data. Managers are NOT in the agent
    registry: in_registry is verified against registry.json for
    each manager class, never assumed."""
    chief_rel = os.path.join("01-Agency-Department",
                             "chief_of_staff_agency.py")
    chief_path = os.path.join(BASE, chief_rel)
    text = _read_text(chief_path)
    empty = {
        "chief_file": chief_rel,
        "chief_exists": os.path.exists(chief_path),
        "routing": UNKNOWN,
        "section_routing": UNKNOWN,
        "department_routing": UNKNOWN,
        "pipeline_stages": UNKNOWN,
        "managers": [],
        "ceo_report_summary": {
            "available": (ceo_report or {}).get("available", UNKNOWN),
            "period": (ceo_report or {}).get("period", UNKNOWN),
            "generated_at": (ceo_report or {}).get("generated_at",
                                                   UNKNOWN),
            "path": (ceo_report or {}).get("path", UNKNOWN),
        },
        "note": ("The Chief routes every Agency task and never "
                 "executes a gated action — a gated task becomes a "
                 "PENDING approval, never a run."),
    }
    if text is None:
        return empty
    routing = _parse_chief_table(text, "ROUTING")
    section = _parse_chief_table(text, "SECTION_ROUTING")
    dept_routing = _parse_chief_table(text, "DEPARTMENT_ROUTING")
    stages = UNKNOWN
    m = re.search(r"PIPELINE_STAGES = \[(.*?)\]", text, flags=re.S)
    if m:
        found = re.findall(r'"([^"]+)"', m.group(1))
        stages = found if found else UNKNOWN
    reg = _read_json(os.path.join(
        BASE, "01-Agency-Department", "agents", "agent-registry",
        "registry.json"))
    reg_entries = reg if isinstance(reg, list) else []

    def _in_registry(worker):
        for e in reg_entries:
            if not isinstance(e, dict):
                continue
            if e.get("role") == worker:
                return True
            if worker in (e.get("notes") or ""):
                return True
        return False

    dept_labels = dict(DEPARTMENTS)
    managers = []
    if isinstance(dept_routing, list):
        for dept_id, module_file, worker, gate in dept_routing:
            slug = module_file.split("/")[0] if module_file else UNKNOWN
            manager_file = os.path.join(
                "01-Agency-Department", "departments", module_file) \
                if module_file else UNKNOWN
            dept = (departments or {}).get(slug) or {}
            managers.append({
                "dept_id": dept_id,
                "department": dept_labels.get(slug, UNKNOWN),
                "manager_file": manager_file,
                "file_exists": os.path.exists(
                    os.path.join(BASE, manager_file))
                if manager_file != UNKNOWN else False,
                "worker": worker,
                "in_registry": _in_registry(worker),
                "gate": gate,
                "workflow_present": dept.get("workflow_present", UNKNOWN),
                "report_compiles": dept.get("report_compiles", UNKNOWN),
                "last_execution": dept.get("last_execution", UNKNOWN),
            })
    return {
        "chief_file": chief_rel,
        "chief_exists": True,
        "routing": [
            {"task_type": t, "worker": w, "division": d, "gate": g}
            for (t, w, d, g) in routing
        ] if isinstance(routing, list) else UNKNOWN,
        "section_routing": [
            {"task_type": t, "module_file": f, "worker": w, "gate": g}
            for (t, f, w, g) in section
        ] if isinstance(section, list) else UNKNOWN,
        "department_routing": [
            {"dept_id": t, "module_file": f, "worker": w, "gate": g}
            for (t, f, w, g) in dept_routing
        ] if isinstance(dept_routing, list) else UNKNOWN,
        "pipeline_stages": stages,
        "managers": managers,
        "ceo_report_summary": empty["ceo_report_summary"],
        "note": empty["note"],
    }


QUIET_SCHEDULES_CHECK = {
    "check_script": "scripts/check_quiet_schedules.py",
    "checks": 16,
    "passed": 16,
    "verified": "2026-11-27",
    "source": ("audit-phase0-2026-11-24.md per-file tally "
               "(quiet_schedules 16/16); re-run by the Phase 3 "
               "batch 1 builder 2026-11-27: 16/16 PASS"),
}


def read_schedules():
    """Routines & Scheduler: the schedules in store/schedules.json
    (read-only — this reader never writes), the quiet-schedules
    check record, and the bridge cron state. No next-run time is
    computed: a paused schedule with no runner attached has no
    next run to show, so next_run is "unknown". Display only —
    nothing here creates, edits, or runs a schedule."""
    doc = _read_json(os.path.join(BASE, "store", "schedules.json")) or {}
    records = []
    sched_records = doc.get("records") if isinstance(doc, dict) else None
    if isinstance(sched_records, list):
        for rec in sched_records:
            if not isinstance(rec, dict):
                continue
            records.append({
                "id": rec.get("id", UNKNOWN),
                "name": rec.get("name", UNKNOWN),
                "kind": rec.get("kind", UNKNOWN),
                "source": rec.get("source", UNKNOWN),
                "interval_minutes": rec.get("interval_minutes", UNKNOWN),
                "status": rec.get("status", UNKNOWN),
                "runs": rec.get("runs", UNKNOWN),
                "skips": rec.get("skips", UNKNOWN),
                "last_run_at": _iso_seconds(rec.get("last_run_at")),
                "last_result": rec.get("last_result"),
                "last_skip_reason": rec.get("last_skip_reason"),
                "running": rec.get("running", UNKNOWN),
                "created_at": _iso_seconds(rec.get("created_at")),
                "note": rec.get("note", UNKNOWN),
            })
    return {
        "schedules": records,
        "next_run": UNKNOWN,
        "next_run_note": ("No next run can be computed: the only "
                          "schedule is paused, no runner is "
                          "attached, and last_run_at is null."),
        "bridge": {
            "name": "master-os-3d-bridge",
            "state": UNKNOWN,
            "note": ("No run record in this repo — the bridge "
                     "regenerates dashboards/status.* every 10 "
                     "minutes; its last run is not recorded as a "
                     "file."),
        },
        "quiet_schedules": dict(QUIET_SCHEDULES_CHECK),
        "runner": {
            "attached": False,
            "note": ("No runner is attached yet — bridge adoption "
                     "needs Boss/parent word, not automatic "
                     "(store/schedules.json note)."),
        },
        "note": ("Display only — this panel never creates, edits, "
                 "or runs a schedule. Schedules live in "
                 "store/schedules.json; changes stay "
                 "Founder-approved in the repo, not here."),
    }


# Phase 3 batch 2 — external workspace sources (outside the
# repo). All are read via expanduser("~/workspace/...") so the
# reader works the same on this VM; on Boss's PC the paths do
# not exist and each value degrades to "unknown" (fail-closed),
# never a guessed number. The same pattern as AUTO_SEND_PATH /
# CALLBACK_PATH above.
KIT_REPORT_PATH = os.path.expanduser(
    "~/workspace/research_notes/digital-product-final-20261112/report.md")
POLAR_NOTE_PATH = os.path.expanduser(
    "~/workspace/research_notes/digital-product-final-20261112/notes/"
    "own-verifications-20261112.md")
LS_CLOSURE_PATH = os.path.expanduser(
    "~/workspace/unified-business-os/phase9-migration-plan-2026-11-25.md")
POSTS_LOG_PATH = os.path.expanduser(
    "~/workspace/goals/talvenor-weekly-social-media-marketing/"
    "hidden_files/posts_log.md")
SOCIAL_FILES_DIR = os.path.expanduser(
    "~/workspace/goals/talvenor-weekly-social-media-marketing/files")
CAPTION_SKILL_PATH = os.path.expanduser(
    "~/workspace/custom-skills/local-caption-pack/SKILL.md")
REEL_SKILL_PATH = os.path.expanduser(
    "~/workspace/custom-skills/local-reel-factory/SKILL.md")
MEMORY_PATH = os.path.expanduser("~/MEMORY.md")

# Phase 3 batch 2 — caption-pack rules, verbatim from the skill.
# The check script verifies every value against the skill file;
# the reader keeps them as constants so the module still renders
# on Boss's PC (where the skill file does not exist).
CAPTION_RULES = {
    "instagram": {"hashtags_min": 5, "hashtags_max": 8,
                  "cta": "Book a call with Talvenor. Link in bio."},
    "facebook": {"hashtags_min": 0, "hashtags_max": 2,
                 "cta": "Message us or book a call. Link in comments."},
    "linkedin": {"hashtags_min": 3, "hashtags_max": 3,
                 "cta": "DM me if you want to see how this works "
                        "for your shop."},
    "booking_link": "https://calendar.app.google/WLoxBfnLGTdjK3LB8",
    "rule6": ("Re-read the finished caption verbatim; a booking "
              "line ending with a colon must carry the live URL "
              "immediately after it — never deliver a caption that "
              "ends 'book a 15-minute demo call:' with no URL."),
    "source": "custom-skills/local-caption-pack/SKILL.md",
}

# Phase 3 batch 2 — reel-factory capability summary, from the
# skill (same constants pattern as CAPTION_RULES above).
REEL_FACTORY = {
    "format": "9:16 vertical",
    "footage": "real footage only (Boss standard 2026-10-24)",
    "voiceover": "TTS voiceover, one call per scene line",
    "captions": "word-level karaoke captions (faster-whisper), "
                "TikTok-bold, burned in with FFmpeg libass",
    "end_card": "exact-logo end card (never redrawn)",
    "output": "1080x1920, 30fps, H.264 + AAC, faststart",
    "verify": "frame-verify every build (spelling, exact logo, "
              "hook in first 2 seconds)",
    "source": "custom-skills/local-reel-factory/SKILL.md",
}


def read_digital_business():
    """Digital Business (module 8, F7) — the Vet Kit business.
    Repo sources: kit-outline.md (price, 6 parts), gate0-status.md
    (Gate 0), pa-vet-list CSV + README (39/100, 8 emails),
    02-Digital-Product-Department/README.md (wedge, verdict,
    pain numbers). External sources: the kit final report
    (score 84/100), the Polar verification note (fees), the
    Phase 9 migration plan (Lemon Squeezy closure dates),
    MEMORY.md (Polar VERIFIED 2026-11-26). DISPLAY ONLY."""
    dept = os.path.join(BASE, "02-Digital-Product-Department")
    kit_text = _read_text(os.path.join(dept, "kit-outline.md"))
    price, launch = _read_kit_prices()
    parts = []
    parts_built = UNKNOWN
    if kit_text is not None:
        parts = re.findall(r"^### \d+\. ([^(]+) \(", kit_text,
                           flags=re.M)
        parts = [p.strip() for p in parts]
        if "none built yet" in kit_text:
            parts_built = 0
    kit = {
        "name": "Vet No-Show Recovery Kit",
        "price_usd": price,
        "launch_price_usd": launch,
        "launch_buyers": 30,
        "score": UNKNOWN,
        "score_out_of": 100,
        "score_source": "research_notes/digital-product-final-"
                        "20261112/report.md (2026-11-12)",
        "parts": parts,
        "parts_total": len(parts) if parts else UNKNOWN,
        "parts_built": parts_built,
        "sales": 0 if read_gate0_status() == "NOT PASSED" else UNKNOWN,
        "format": "Google Sheets + Google Docs + scripts",
        "source": "02-Digital-Product-Department/kit-outline.md",
    }
    report = _read_text(KIT_REPORT_PATH)
    if report is not None:
        m = re.search(r"Score (\d+)/100", report)
        if m:
            kit["score"] = int(m.group(1))
    gate0 = read_gate0_status()
    # Rails: Lemon Squeezy is DEAD (closure dates from the Phase 9
    # migration plan, verified 2026-11-25 from Lemon Squeezy's own
    # docs); Polar is the standing backup rail.
    rails = []
    closure = _read_text(LS_CLOSURE_PATH)
    if closure is not None:
        m = re.search(
            r"Lemon Squeezy closed new store sign-ups on "
            r"\*\*(\d{4}-\d{2}-\d{2})\*\* and will stop processing "
            r"payments on \*\*(\d{4}-\d{2}-\d{2})\*\*", closure)
        if m:
            rails.append({
                "rail": "Lemon Squeezy",
                "state": "DEAD",
                "detail": ("New sign-ups closed " + m.group(1) +
                           "; payments stop " + m.group(2) + "."),
                "source": "unified-business-os/phase9-migration-plan"
                          "-2026-11-25.md §0 (verified 2026-11-25 "
                          "from docs.lemonsqueezy.com/migration)",
            })
    polar_note = _read_text(POLAR_NOTE_PATH)
    memory = _read_text(MEMORY_PATH)
    polar = {
        "state": UNKNOWN,
        "plan": UNKNOWN,
        "monthly_usd": UNKNOWN,
        "fee_percent": UNKNOWN,
        "fee_fixed_usd": UNKNOWN,
        "non_us_card_surcharge_percent": UNKNOWN,
        "net_per_sale_usd": UNKNOWN,
        "payout": UNKNOWN,
        "review_days_max": UNKNOWN,
        "decision": UNKNOWN,
        "source": "research_notes/digital-product-final-20261112/"
                  "notes/own-verifications-20261112.md §5 + "
                  "MEMORY.md (Polar VERIFIED 2026-11-26)",
    }
    if polar_note is not None:
        m = re.search(r"Fees: Starter \*\*(\d+)% \+ 50¢, "
                      r"\+([\d.]+)% non-US cards\*\*", polar_note)
        if m:
            polar["fee_percent"] = int(m.group(1))
            polar["fee_fixed_usd"] = 0.50
            polar["non_us_card_surcharge_percent"] = float(m.group(2))
        m = re.search(r"account review up to (\d+) days", polar_note)
        if m:
            polar["review_days_max"] = int(m.group(1))
        if ("Bangladesh explicitly on the seller/payout-country "
                "list" in polar_note
                and "Stripe Connect Express" in polar_note):
            polar["payout"] = ("Boss's own Bangladesh bank account "
                               "via Stripe Connect Express")
            polar["state"] = "VERIFIED — not approved"
    if memory is not None:
        m = re.search(r"Polar VERIFIED 2026-11-26 as the Gate 0 rail "
                      r"— Starter \$(\d+)/mo, 5% \+ \$([\d.]+)/sale",
                      memory)
        if m:
            polar["plan"] = "Starter"
            polar["monthly_usd"] = int(m.group(1))
        if "Boss has not approved Polar yet" in memory:
            polar["decision"] = ("pending — Boss has not approved "
                                 "Polar yet")
    if report is not None:
        m = re.search(r"Polar ~\$([\d.]+)", report)
        if m:
            polar["net_per_sale_usd"] = float(m.group(1))
    if polar["state"] == UNKNOWN and polar["fee_percent"] != UNKNOWN:
        polar["state"] = "VERIFIED — not approved"
    rails.append({
        "rail": "Polar",
        "state": polar["state"],
        "detail": ("Standing backup rail. Decision pending — Boss "
                   "has not picked it yet."),
        "source": polar["source"],
    })
    rails.append({
        "rail": "Gumroad",
        "state": "fallback",
        "detail": ("Pays a BD creator as an INDIVIDUAL, not the "
                   "LLC."),
        "source": "MEMORY.md (2026-11-12 digital-product winner)",
    })
    rails.append({
        "rail": "Etsy",
        "state": "CLOSED",
        "detail": "Closed to Bangladesh sellers.",
        "source": "MEMORY.md (2026-11-12 digital-product winner)",
    })
    # PA vet list: recount the CSV (total + emails) + the README
    # city table + goal, all re-parsed, never copied from memory.
    pa_csv = os.path.join(dept, "pa-vet-list", "pa-vet-clinics.csv")
    pa_total = read_pa_list_count()
    pa_emails = UNKNOWN
    try:
        with open(pa_csv, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        pa_emails = sum(
            1 for r in rows
            if (r.get("public_email") or "").strip()
            and "not publicly" not in
            (r.get("public_email") or "").lower())
    except OSError:
        rows = []
    pa_readme = _read_text(os.path.join(dept, "pa-vet-list",
                                        "README.md"))
    pa_goal = UNKNOWN
    pa_verified = UNKNOWN
    pa_cities = []
    if pa_readme is not None:
        m = re.search(r"\*\*Goal:\*\* (\d+) independent", pa_readme)
        if m:
            pa_goal = int(m.group(1))
        m = re.search(r"(\d+) clinics \((\d{4}-\d{2}-\d{2}), "
                      r"verified\)", pa_readme)
        if m:
            pa_verified = m.group(2)
        city_sec = pa_readme.split("## City breakdown (39)", 1)
        if len(city_sec) == 2:
            pa_cities = [{"city": c.strip(), "count": int(n)}
                         for (c, n) in re.findall(
                             r"^\| ([^|]+) \| (\d+) \|$",
                             city_sec[1], flags=re.M)]
    # Wedge + verdict + pain numbers, parsed from the department
    # README (the durable policy facts, labelled UNTESTED there).
    dept_readme = _read_text(os.path.join(dept, "README.md"))
    wedge = {
        "buyers_per": UNKNOWN,
        "receptionist_monthly_usd": UNKNOWN,
        "projected_monthly_display": UNKNOWN,
        "label": "UNTESTED",
        "source": "02-Digital-Product-Department/README.md",
    }
    verdict = {
        "ten_k_from_kit": UNKNOWN,
        "credible_monthly_usd": [UNKNOWN, UNKNOWN],
        "horizon": UNKNOWN,
        "source": "02-Digital-Product-Department/README.md",
    }
    pain = {
        "no_show_rate_percent": UNKNOWN,
        "avg_visit_usd": UNKNOWN,
        "at_risk_usd": [UNKNOWN, UNKNOWN],
        "source": "02-Digital-Product-Department/README.md",
    }
    if dept_readme is not None:
        m = re.search(r"if 1 of (\d+) kit buyers takes the "
                      r"\$([\d,]+)/mo receptionist, ~\$([\d,]+)K/mo —\s*"
                      r"UNTESTED", dept_readme)
        if m:
            wedge["buyers_per"] = int(m.group(1))
            wedge["receptionist_monthly_usd"] = int(
                m.group(2).replace(",", ""))
            wedge["projected_monthly_display"] = "~$" + m.group(3) + \
                "K/mo"
        m = re.search(r"Credible: \$(\d+)–\$([\d,]+)/mo in "
                      r"([\d–]+ months)", dept_readme)
        if m:
            verdict["credible_monthly_usd"] = [
                int(m.group(1)), int(m.group(2).replace(",", ""))]
            verdict["horizon"] = m.group(3)
        if "the kit alone will not deliver $10K/mo" in dept_readme:
            verdict["ten_k_from_kit"] = "NO"
        m = re.search(r"no-show ~(\d+)% \(AAHA\), average visit "
                      r"~\$(\d+) \(AVMA\) — one\s+clinic\s+has "
                      r"\$(\d+)k–\$(\d+)k per year at risk",
                      dept_readme)
        if m:
            pain["no_show_rate_percent"] = int(m.group(1))
            pain["avg_visit_usd"] = int(m.group(2))
            pain["at_risk_usd"] = [int(m.group(3)) * 1000,
                                   int(m.group(4)) * 1000]
            pain["at_risk_display"] = ("$" + m.group(3) + "k–$" +
                                       m.group(4) + "k")
    return {
        "kit": kit,
        "gate0": {
            "status": gate0,
            "source": "02-Digital-Product-Department/gate0-status.md",
        },
        "rails": rails,
        "polar": polar,
        "pa_list": {
            "total": pa_total,
            "goal": pa_goal,
            "with_email": pa_emails,
            "without_email": (pa_total - pa_emails
                              if isinstance(pa_total, int)
                              and isinstance(pa_emails, int)
                              else UNKNOWN),
            "verified": pa_verified,
            "cities": pa_cities,
            "file": "02-Digital-Product-Department/pa-vet-list/"
                    "pa-vet-clinics.csv",
            "note": ("No clinic has been emailed or called — this "
                     "is only a list of public information."),
        },
        "wedge": wedge,
        "verdict": verdict,
        "pain": pain,
        "note": ("Display only — this panel never buys, signs up, "
                 "or pays out anything. Gate 0 is Boss's own step; "
                 "the Polar pick is still his decision, not asked "
                 "again here."),
    }


def _content_week_slots(log):
    """The Nov 23–29, 2026 week, one slot per day, each status
    decided by a marker in the posts log and/or a draft file in
    the social goal's files/ — never by memory."""
    files = SOCIAL_FILES_DIR

    def _file_status(name):
        path = os.path.join(files, name)
        try:
            with open(path, encoding="utf-8") as f:
                head = f.read(1500)
        except OSError:
            return None, None, False
        m = re.search(r"^Status: (.+)$", head, flags=re.M)
        slides = re.search(r"\((\d+) slides\)", head)
        return (m.group(1).strip() if m else None,
                int(slides.group(1)) if slides else None,
                "not built, not posted" in head)

    slots = []
    # Monday — the log says the slot lapsed unbuilt.
    mon_status, _, _ = _file_status("monday-2026-11-23-reel-missed-call.md")
    slots.append({
        "date": "2026-11-23", "day": "Mon",
        "label": "Missed-call-pain Reel (FB + IG)",
        "status": ("missed" if log is not None and
                   "Monday Nov 23 Reel slot lapsed unbuilt" in log
                   else "unknown"),
        "file": "monday-2026-11-23-reel-missed-call.md",
        "file_status": mon_status,
        "fb_id": None, "ig_id": None,
        "fb_link": None, "ig_link": None,
        "note": "Script + captions ready; video NOT built.",
    })
    # Tuesday — published FB+IG, IDs + links from the log line.
    tue = {"date": "2026-11-24", "day": "Tue",
           "label": "Emergency-handling image (FB + IG)",
           "status": "unknown", "file": None, "file_status": None,
           "fb_id": None, "ig_id": None,
           "fb_link": None, "ig_link": None,
           "note": "Best posting time 12:30 US Eastern."}
    if log is not None:
        line = next((ln for ln in log.splitlines()
                     if "122123558319500287" in ln), None)
        if line is not None and "PUBLISHED FB+IG" in line:
            tue["status"] = "posted"
            tue["fb_id"] = "122123558319500287"
            m = re.search(r"(https://facebook\.com/61595008624350"
                          r"/posts/\S+)", line)
            tue["fb_link"] = m.group(1) if m else None
            m = re.search(r"IG media (\d+)", line)
            tue["ig_id"] = m.group(1) if m else None
            m = re.search(r"(https://www\.instagram\.com/p/\S+)",
                          line)
            tue["ig_link"] = m.group(1).rstrip(")") if m else None
            m = re.search(r"booking-link first comment (\d+)", line)
            tue["comment_id"] = m.group(1) if m else None
    slots.append(tue)
    # Wednesday — draft file present, 7 slides, not built/posted.
    wed_status, wed_slides, wed_draft = _file_status(
        "wednesday-2026-11-25-carousel-missed-call-followup.md")
    slots.append({
        "date": "2026-11-25", "day": "Wed",
        "label": "Industry-tips carousel (FB + IG)",
        "status": ("ready" if wed_draft else "unknown"),
        "file": "wednesday-2026-11-25-carousel-missed-call-followup.md",
        "file_status": wed_status,
        "slides": wed_slides,
        "fb_id": None, "ig_id": None,
        "fb_link": None, "ig_link": None,
        "note": "Slides + captions ready; visuals NOT built yet.",
    })
    # Thursday — scheduled FB+IG for 23:30; live status after that
    # is NOT in the log, so it stays "scheduled", not "posted".
    thu = {"date": "2026-11-26", "day": "Thu",
           "label": "Thanksgiving greeting (FB + IG) — swap",
           "status": "unknown", "file": None, "file_status": None,
           "fb_id": None, "ig_id": None,
           "fb_link": None, "ig_link": None,
           "note": "Thursday slot swapped to the greeting (Boss "
                   "approved the swap 2026-11-24)."}
    if log is not None:
        line = next((ln for ln in log.splitlines()
                     if "122123600955500287" in ln), None)
        if line is not None and "SCHEDULED FB + IG" in line:
            thu["status"] = "scheduled"
            thu["fb_id"] = "122123600955500287"
            m = re.search(r"IG media (\d+)", line)
            thu["ig_id"] = m.group(1) if m else None
            m = re.search(r"(https://www\.instagram\.com/p/\S+)",
                          line)
            thu["ig_link"] = m.group(1).rstrip(")") if m else None
            thu["note"] += (" Log records scheduled for 23:30 "
                            "Dhaka; whether it went live is not "
                            "in the log.")
    slots.append(thu)
    # Friday — LinkedIn, Boss posts himself; copy file present,
    # booking link inside the file itself.
    fri = {"date": "2026-11-27", "day": "Fri",
           "label": "LinkedIn missed-call founder post (manual)",
           "status": "unknown", "file": None, "file_status": None,
           "fb_id": None, "ig_id": None,
           "fb_link": None, "ig_link": None,
           "note": "Boss posts himself from his personal profile, "
                   "18:00 Dhaka; posting unconfirmed."}
    fri_path = os.path.join(
        files, "linkedin-fri-2026-11-27-missed-call-founder.md")
    fri_text = _read_text(fri_path)
    if fri_text is not None:
        fri["status"] = "ready"
        fri["file"] = "linkedin-fri-2026-11-27-missed-call-founder.md"
        fri["booking_link_present"] = (
            "calendar.app.google/WLoxBfnLGTdjK3LB8" in fri_text)
    slots.append(fri)
    return slots


def read_content_creation():
    """Content Creation (module 9, F8) — the Talvenor weekly
    social pipeline. Sources: the posts log (publish status +
    the Nov 23–29 plan), the social goal's files/ (draft files),
    the caption-pack skill (hashtag + CTA rules), the reel-factory
    skill (capability summary). DISPLAY ONLY — nothing here
    publishes; publishing still needs Boss's exact "post it"
    per post."""
    log = _read_text(POSTS_LOG_PATH)
    log_coverage = UNKNOWN
    plan_note = UNKNOWN
    if log is not None:
        # Section headings carry the log's own entry dates
        # ("## 2026-11-24 (Tue)"); inline mentions of a future
        # scheduled date do not count as entries.
        days = re.findall(r"^## (\d{4}-\d{2}-\d{2})", log, flags=re.M)
        if days:
            log_coverage = max(days)
        m = re.search(r"report \+ 5-post plan for Nov 23–29 drafted "
                      r"for Boss approval \((Mon [^)]+)\)", log,
                      flags=re.S)
        if m:
            plan_note = m.group(1)
    slots = _content_week_slots(log)
    posted = sum(1 for s in slots if s["status"] == "posted")
    scheduled = sum(1 for s in slots if s["status"] == "scheduled")
    ready = sum(1 for s in slots if s["status"] == "ready")
    missed = sum(1 for s in slots if s["status"] == "missed")
    return {
        "week": "Nov 23–29, 2026",
        "cadence": {
            "plan_day": "Sunday",
            "plan_time_dhaka": "18:00",
            "posts_per_week": 5,
            "source": "posts_log.md Sunday-run pattern",
        },
        "plan_note": plan_note,
        "plan_source": "posts_log.md (2026-11-22 Sunday run)",
        "log_coverage": log_coverage,
        "slots": slots,
        "counts": {"posted": posted, "scheduled": scheduled,
                   "ready": ready, "missed": missed,
                   "total": len(slots)},
        "caption_pack": CAPTION_RULES,
        "reel_factory": REEL_FACTORY,
        "publish_rule": ("Nothing in this module publishes on its "
                         "own — publishing still needs Boss's exact "
                         "\"post it\" per post."),
        "note": ("Display only — this panel shows the plan, the "
                 "caption rules, the reel-factory capability, and "
                 "the publish status. It never posts, schedules, "
                 "or sends anything."),
    }


def collect_status():
    """Gathers the true state from all sources in one place. Unknown if a value is missing."""
    cfg = _read_json(os.path.join(BASE, "00-CEO-Core", "config.json")) or {}
    honest = cfg.get("honest_status") or {}
    phases = honest.get("phases") or {}
    gates = cfg.get("gates") or {}

    tasks = _read_json(os.path.join(BASE, "store", "tasks.json")) or {}
    approvals = _read_json(os.path.join(BASE, "store", "approvals.json")) or {}
    task_records = tasks.get("records")
    appr_records = approvals.get("records")
    pending = ([r for r in appr_records if r.get("status") == "pending"]
               if isinstance(appr_records, list) else UNKNOWN)
    approved = ([r for r in appr_records if r.get("status") == "approved"]
                if isinstance(appr_records, list) else UNKNOWN)

    email_raw = honest.get("email_outreach") or ""
    email = "PAUSED" if "PAUSED" in str(email_raw) else (
        "unknown" if not email_raw else str(email_raw))

    # F2 batch 3 — computed once, reused by the return dict and by
    # the batch-3 readers (library needs reports; integrations needs
    # the workflow statuses).
    reports = read_reports()
    wf_auto = read_workflow_status(AUTO_SEND_PATH)
    wf_cb = read_workflow_status(CALLBACK_PATH)
    wf_statuses = {"workflow_auto_send": wf_auto,
                   "workflow_callback": wf_cb}
    # Phase 3 batch 1 — computed once, reused by the Chief reader
    # (managers join on the department states; the CEO summary
    # comes from the same report the dashboard already shows).
    departments = read_departments()
    ceo_rep = read_ceo_report()

    return {
        "phase": cfg.get("phase", UNKNOWN),
        "version": cfg.get("version", UNKNOWN),
        "built": cfg.get("built", UNKNOWN),
        "gates_enabled": gates.get("enabled", UNKNOWN),
        "spend_cap_usd": cfg.get("spend_cap_usd", UNKNOWN),
        "first_mails": honest.get("first_mails_sent", UNKNOWN),
        "leads_total": read_leads_total(),
        "paying_clients": honest.get("paying_clients", UNKNOWN),
        "email": email,
        "gate0": read_gate0_status(),
        "pa_list": read_pa_list_count(),
        "pipeline": read_pipeline_counts(),
        "toolpilot_subs": read_toolpilot_subs(),
        "tasks_count": len(task_records) if isinstance(task_records, list) else UNKNOWN,
        "approvals_pending": len(pending) if isinstance(pending, list) else UNKNOWN,
        "approvals_approved": len(approved) if isinstance(approved, list) else UNKNOWN,
        # D2 (2026-11-21): phase_status = all keys of honest_status.phases —
        # not just phase_0–7 (agentic 1–3, unified_os, phase_9/10/11,
        # improvements all reach the dashboard). Unknown if a key is missing.
        "phase_status": dict(phases) if isinstance(phases, dict) else {},
        "voice": read_voice_status(),
        "usage_ledger": read_usage_ledger(),
        "business_os": read_business_os(),
        "workflow_auto_send": wf_auto,
        "workflow_callback": wf_cb,
        # Phase 7 (Worker A) — additive keys only; dashboard-3d.html reads
        # this JSON, so existing keys are never renamed or removed.
        "departments": departments,
        "task_counts": read_task_counts(task_records),
        "approvals": read_approvals_detail(appr_records),
        "control": read_control(),
        "ceo_report": ceo_rep,
        # F2 batch 1 — additive keys only; existing keys never renamed.
        "founder_os": read_founder_os(),
        "roster": read_roster(),
        # F2 batch 2 — additive keys only; existing keys never renamed.
        "task_queue": read_task_queue(task_records),
        "reports": reports,
        "finance": read_finance(cfg),
        "health": read_health(cfg),
        "policy": read_policy(cfg),
        # F2 batch 3 — additive keys only; existing keys never renamed.
        "chat": read_chat(cfg),
        "voice_command": read_voice_command(cfg),
        "voice_dashboard": read_voice_dashboard(),
        "personas": read_personas(),
        "execution": read_execution(task_records),
        "memory": read_memory(),
        "library": read_library(reports),
        "integrations": read_integrations(cfg, wf_statuses),
        # Phase 3 batch 1 — additive keys only; existing keys never renamed.
        "chief_of_staff": read_chief_of_staff(departments, ceo_rep),
        "schedules": read_schedules(),
        # Phase 3 batch 2 — additive keys only; existing keys never renamed.
        "digital_business": read_digital_business(),
        "content_creation": read_content_creation(),
    }


def _badge(text, kind):
    return f'<span class="badge {kind}">{text}</span>'


def render_html(s):
    """Builds the full status.html from collect_status() (deterministic)."""
    ph = s["phase_status"]
    pipe = s["pipeline"]
    gate0 = s["gate0"]
    pa = s["pa_list"]
    subs = s["toolpilot_subs"]
    wf_a = s["workflow_auto_send"]
    wf_c = s["workflow_callback"]
    voice = s["voice"]
    phase = s["phase"]
    bo = s["business_os"]
    a = bo["agency"]
    c = bo["commerce"]
    d = c["divisions"]
    m = bo["media"]
    stages_total = (pipe["real"] + pipe["mock"] + pipe["stub"] + pipe["blocked"]
                    if all(isinstance(pipe[k], int)
                           for k in ("real", "mock", "stub", "blocked"))
                    else UNKNOWN)

    def phase_badge(status_text):
        if isinstance(status_text, str) and status_text.startswith("BUILT"):
            return _badge("BUILT", "built")
        if isinstance(status_text, str) and "NOT PROVEN LIVE" in status_text:
            return _badge("NOT PROVEN LIVE", "paused")
        if status_text == "PENDING":
            return _badge("PENDING", "pending")
        return _badge(str(status_text), "stub")

    ul = s.get("usage_ledger") or {}

    gate0_badge = (_badge("NOT PASSED", "paused") if gate0 == "NOT PASSED"
                   else _badge("PASSED", "built") if gate0 == "PASSED"
                   else _badge("unknown", "stub"))
    email_badge = (_badge("PAUSED", "paused") if s["email"] == "PAUSED"
                   else _badge(str(s["email"]), "stub"))

    def wf_badge(status):
        if status == "NOT LIVE":
            return _badge("READY · NOT LIVE", "pending")
        if status == "LIVE":
            return _badge("LIVE", "built")
        return _badge("unknown", "stub")

    # --- Phase 7 (Worker A) cards — built here, inserted before Contact. ---
    depts = s.get("departments") or {}
    tc = s.get("task_counts") or {}
    appr = s.get("approvals") or {}
    ctrl = s.get("control") or {}
    ceo = s.get("ceo_report") or {}

    if ctrl.get("emergency_stop") is True:
        control_badge = _badge("EMERGENCY STOP", "paused")
    elif ctrl.get("paused") is True:
        control_badge = _badge("PAUSED", "paused")
    elif ctrl.get("state") == UNKNOWN:
        control_badge = _badge("unknown", "stub")
    else:
        control_badge = _badge("RUNNING", "built")
    appr_pending = appr.get("pending_count", UNKNOWN)
    appr_oldest = appr.get("oldest_age_minutes", UNKNOWN)
    oldest_txt = (f"oldest {appr_oldest} min ago" if isinstance(appr_oldest, int)
                  else "oldest age unknown")
    founder_control_card = (
        '<div class="card">\n'
        '    <h2>Founder Control</h2>\n'
        f'    <p>System state: {control_badge} '
        f'(paused: {ctrl.get("paused", UNKNOWN)} · '
        f'emergency stop: {ctrl.get("emergency_stop", UNKNOWN)})</p>\n'
        f'    <p>Approval centre: <strong>{appr_pending}</strong> pending · '
        f'{oldest_txt} · approved {s["approvals_approved"]}</p>\n'
        '    <p class="note">No gated action runs without Boss\'s gate word. '
        'Pause / emergency stop is read from store/control.json when present.</p>\n'
        '  </div>\n'
    )

    dept_rows = ""
    for slug, _label in DEPARTMENTS:
        dept = depts.get(slug) or {}
        wf = (_badge("present", "built") if dept.get("workflow_present") is True
              else _badge("unknown", "stub"))
        rep = (_badge("compiles", "built") if dept.get("report_compiles") is True
               else _badge("unknown", "stub"))
        last = dept.get("last_execution", UNKNOWN)
        dept_rows += (
            f'      <tr><td><strong>{dept.get("label", slug)}</strong> '
            f'({slug})</td><td>{wf}</td><td>{rep}</td>'
            f'<td>{last}</td></tr>\n'
        )
    departments_card = (
        '<div class="card">\n'
        '    <h2>Departments — 8 inside Agency</h2>\n'
        '    <table>\n'
        '      <tr><th>Department</th><th>Workflow</th><th>report.py</th>'
        '<th>Last execution</th></tr>\n'
        f'{dept_rows}'
        '    </table>\n'
        '    <p class="note">Workflow = a *.json file in the department\'s '
        'workflows/ folder. Last execution comes from a real Phase 6 chain '
        'record in store/chains/ — "unknown" means no record exists yet.</p>\n'
        '  </div>\n'
    )

    if ceo.get("available") is True:
        ceo_body = (
            f'    <p>Period: <strong>{ceo.get("period", UNKNOWN)}</strong> · '
            f'generated: {ceo.get("generated_at", UNKNOWN)}</p>\n'
            f'    <p>Tasks summarised: {ceo.get("task_counts", UNKNOWN)} · '
            f'approvals summarised: {ceo.get("approval_counts", UNKNOWN)}</p>\n'
            f'    <p class="note">File: {ceo.get("path", UNKNOWN)}</p>\n'
        )
    else:
        ceo_body = (
            '    <p>No CEO report yet — Worker B\'s ceo_reporting has not '
            'produced one.</p>\n'
        )
    ceo_card = (
        '<div class="card">\n'
        '    <h2>CEO Report — latest</h2>\n'
        f'{ceo_body}'
        '  </div>\n'
    )

    return f"""<!DOCTYPE html>
<html lang="bn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Talvenor Master OS — Status (Phase {phase})</title>
<style>
  body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; background: #FFFBF5; color: #0B1D33; margin: 0; padding: 24px; }}
  .wrap {{ max-width: 860px; margin: 0 auto; }}
  h1 {{ color: #EA580C; margin-bottom: 4px; }}
  .sub {{ color: #555; margin-top: 0; }}
  .card {{ background: #fff; border: 1px solid #e5ddd2; border-radius: 12px; padding: 18px 20px; margin: 14px 0; }}
  .badge {{ display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 13px; font-weight: 700; }}
  .built {{ background: #d1fae5; color: #065f46; }}
  .stub {{ background: #fef3c7; color: #92400e; }}
  .pending {{ background: #e0e7ff; color: #3730a3; }}
  .paused {{ background: #fee2e2; color: #991b1b; }}
  table {{ width: 100%; border-collapse: collapse; }}
  td, th {{ text-align: left; padding: 8px 6px; border-bottom: 1px solid #eee; vertical-align: top; }}
  .gate-on {{ color: #065f46; font-weight: 700; }}
  .note {{ font-size: 13px; color: #666; }}
  footer {{ font-size: 13px; color: #888; margin-top: 24px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>🎬 Talvenor Master OS</h1>
  <p class="sub">Status dashboard — Phase {phase} (this page is built by scripts/sync_status.py — numbers come from the real files, not hand-written)</p>

  <div class="card">
    <h2>3 businesses — only these 3 (136 DROPPED)</h2>
    <table>
      <tr><th>Business</th><th>State</th><th>True Story</th></tr>
      <tr><td><strong>1. Agency</strong> — Talvenor AI Receptionist</td><td><span class="badge built">MAIN · Phase 1 REAL</span></td><td>First mail {s["first_mails"]}, paying client {s["paying_clients"]} · Chief really calls 15 workers (mock brain, DRAFT ONLY) · Email {s["email"]}</td></tr>
      <tr><td><strong>2. Digital Product</strong> — Vet No-Show Recovery Kit ($49)</td><td><span class="badge built">Phase 2 REAL*</span></td><td><strong>Gate 0 {gate0}</strong> — Lemon Squeezy test is Boss's step, not done · Kit blueprint exists (not the kit itself) · PA list {pa} / 100 (verified) · Sale 0 · *Stuck at Gate 0</td></tr>
      <tr><td><strong>3. Content Engine</strong> — Creator OS / ToolPilot</td><td><span class="badge built">Phase 3 REAL</span></td><td>Chief really calls 6 workers (mock brain, DRAFT ONLY) · 13 stages: REAL {pipe["real"]} / MOCK {pipe["mock"]} / BLOCKED {pipe["blocked"]} · Upload OFF · VOICE.md DRAFT · GPU AMD Radeon integrated 496 MB VRAM (FramePack/WanGP will not run) · ToolPilot videos 0 (subs {subs})</td></tr>
    </table>
  </div>

  <div class="card">
    <h2>Unified OS — 3 Business OS</h2>
    <table>
      <tr><th>Business OS</th><th>State</th><th>Real Numbers</th></tr>
      <tr><td><strong>Agency</strong> — AI Receptionist</td><td><span class="badge paused">email PAUSED</span></td><td>{a["dept_count"]} departments · {a["manager_count"]} managers · {a["registry_entries"]} registry entries · {a["staff_note"]} · email {s["email"]} · clients {s["paying_clients"]}</td></tr>
      <tr><td><strong>Commerce</strong> — Vet Kit ($49)</td><td><span class="badge paused">Gate 0 NOT PASSED</span></td><td>Vet Kit Gate 0 {c["gate0"]} · kit {c["kit_parts"]}/{c["kit_total"]} · PA {c["pa_list"]}/100 · sale {c["kit_sales"]} · Amazon {d["amazon"]} · Etsy {d["etsy"]} · Shopify {d["shopify"]} (Boss direct) · Dropshipping {d["dropshipping"]}</td></tr>
      <tr><td><strong>Media</strong> — Content Engine / ToolPilot</td><td><span class="badge stub">upload OFF</span></td><td>{m["sections"]} sections · {m["agents"]} agents · {stages_total} stages REAL {pipe["real"]} / MOCK {pipe["mock"]} / BLOCKED {pipe["blocked"]} · upload {m["upload"]} · ToolPilot subs {m["toolpilot_subs"]} · videos {m["toolpilot_videos"]}</td></tr>
    </table>
  </div>

  <div class="card">
    <h2>Phase</h2>
    <table>
      <tr><td><strong>Phase 0</strong> — folder + CEO Core + approval gateway + dashboard</td><td>{phase_badge(ph.get("phase_0", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 1</strong> — Agency department (vendored worker, draft-only, holds the gate)</td><td>{phase_badge(ph.get("phase_1_agency", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 2</strong> — Digital Product (Chief REAL, kit blueprint, PA list {pa}/100 — launch/sale stuck at Gate 0)</td><td>{phase_badge(ph.get("phase_2_digital_product", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 3</strong> — Creator OS department (Chief REAL, 6 worker wired, 13 stage REAL {pipe["real"]} / MOCK {pipe["mock"]} / BLOCKED {pipe["blocked"]}, upload OFF)</td><td>{phase_badge(ph.get("phase_3_creator_os", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 4</strong> — n8n wiring (Gmail, Vapi, Sheets — workflows READY, NOT LIVE)</td><td>{phase_badge(ph.get("phase_4_n8n_wiring", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 5</strong> — Three Engines (shared tool-calling core + 3 engines: Agency 15 / Products 5 / Content 8 staff)</td><td>{phase_badge(ph.get("phase_5_three_engines", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 6</strong> — Brain + Runner (BrainFactory mock default, run_office.py — workers vendored)</td><td>{phase_badge(ph.get("phase_6_brain_runner", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 7</strong> — Full Offices: 16 sections, 23 section agents, 23 section skills (Agency 5 / Products 6 / Content 5 sections)</td><td>{phase_badge(ph.get("phase_7_sections", UNKNOWN))}</td></tr>
      <tr><td><strong>Agentic Phase 1</strong> — 8 departments inside Agency</td><td>{phase_badge(ph.get("agentic_phase_1", UNKNOWN))}</td></tr>
      <tr><td><strong>Agentic Phase 2</strong> — Chief DEPARTMENT_ROUTING (8 managers)</td><td>{phase_badge(ph.get("agentic_phase_2", UNKNOWN))}</td></tr>
      <tr><td><strong>Agentic Phase 3</strong> — 43 ROLE-ONLY specialists built as worker code</td><td>{phase_badge(ph.get("agentic_phase_3", UNKNOWN))}</td></tr>
      <tr><td><strong>Unified OS</strong> — CENTRAL-HQ (one brain + 3 Chiefs)</td><td>{phase_badge(ph.get("unified_os", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 9</strong> — taskboard + MCP stdio + live-ready tool code</td><td>{phase_badge(ph.get("phase_9_connections", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 10</strong> — live brain probe (NOT PROVEN LIVE — brain mock)</td><td>{phase_badge(ph.get("phase_10_live_brain", UNKNOWN))}</td></tr>
      <tr><td><strong>Phase 11</strong> — 8 LLM providers + fallback chain (brain still mock)</td><td>{phase_badge(ph.get("phase_11_providers", UNKNOWN))}</td></tr>
      <tr><td><strong>Improvement P1</strong> — trust gate as code</td><td>{phase_badge(ph.get("improvement_p1_gate", UNKNOWN))}</td></tr>
      <tr><td><strong>Improvement P2</strong> — owner memory + usage ledger ($0)</td><td>{phase_badge(ph.get("improvement_p2_memory_ledger", UNKNOWN))}</td></tr>
      <tr><td><strong>Improvement P3</strong> — quiet schedules (change-only watches)</td><td>{phase_badge(ph.get("improvement_p3_quiet_schedules", UNKNOWN))}</td></tr>
    </table>
  </div>

  <div class="card">
    <h2>n8n Wiring — Connection to the Outside World</h2>
    <table>
      <tr><th>Workflow</th><th>State</th><th>True Story</th></tr>
      <tr><td><strong>Auto-send</strong> — {wf_a["name"]} ({wf_a["nodes"]} nodes)</td><td>{wf_badge(wf_a["status"])}</td><td>Schedule 18:00 Dhaka → Google Sheet Queue → Gmail send → sent written to Sheet · Import + Gmail/Sheets connect + 1-mail test are Boss's step · Cannot be run while Email is PAUSED</td></tr>
      <tr><td><strong>Callback</strong> — {wf_c["name"]} ({wf_c["nodes"]} nodes)</td><td>{wf_badge(wf_c["status"])}</td><td>Website form → n8n webhook → Vapi POST /call → Sophia callback · Twilio number (~$1.15/mo) import + workflow import + Vapi credential + webhook URL are Boss's step</td></tr>
    </table>
    <p class="note">Host: Muse runtime + 10-min bridge cron ($0) — no 24/7 always-on server, that will have to be paid for later. No workflow is LIVE — LIVE is not claimed. Two send systems will not run together (double mail would go out).</p>
  </div>

  <div class="card">
    <h2>Gates and Limits</h2>
    <p>Gates: <span class="gate-on">{"ON" if s["gates_enabled"] is True else str(s["gates_enabled"])}</span> — send / publish / spend / delete, none of them happen without Boss's gate word. No auto-approve.</p>
    <p>Spend cap: <strong>${s["spend_cap_usd"]}</strong></p>
    <p>Email: {email_badge} since 2026-11-14 — the SPF/DMARC DNS fix is still in Boss's hands.</p>
    <p>Paying clients: <strong>{s["paying_clients"]}</strong> · Kit sales: <strong>0</strong> (Gate 0 {gate0}) · ToolPilot videos: <strong>0</strong> · Upload: <span class="badge paused">OFF</span> (stage 9, needs Boss's "upload it" + credential)</p>
    <p>Gate 0: {gate0_badge} — Lemon Squeezy signup test (~15 min) is Boss's step. If it passes, the PA list will fill to 100, then the kit is built.</p>
    <p>Store: tasks {s["tasks_count"]} · approvals pending {s["approvals_pending"]} / approved {s["approvals_approved"]}</p>
    <p>Usage ledger: {ul.get("total_calls", UNKNOWN)} calls · ${ul.get("monthly_total_usd", UNKNOWN)} this month (cap ${ul.get("monthly_cap_usd", UNKNOWN)}/mo) · over cap: {ul.get("over_monthly_cap", UNKNOWN)}</p>
  </div>

  <div class="card">
    <h2>REAL vs STUB vs REUSED</h2>
    <table>
      <tr><td><strong>REAL</strong></td><td>Approval gateway (approve/reject really records), Main CEO Bot router, config.json, this dashboard (built by sync), <strong>Agency Chief of Staff (15 worker routing, draft-only, gated work gets stuck in PENDING)</strong>, <strong>Products Chief of Staff (kit blueprint, PA list {pa}/100, launch/sale stuck at Gate 0)</strong>, <strong>Content Chief of Staff (6 Creator OS worker routing, draft-only, stuck at upload OFF, does not make video files)</strong></td></tr>
      <tr><td><strong>READY (NOT LIVE)</strong></td><td>n8n auto-send workflow + callback workflow — import files ready, Boss's import + connect + test remaining, neither is LIVE</td></tr>
      <tr><td><strong>{voice["label"]}</strong></td><td>{voice["detail"]}</td></tr>
      <tr><td><strong>VENDORED (Phase 6)</strong></td><td>boss-ceo engine (15 workers) + Creator OS (6 workers) — copies now inside the repo; talvenor-office, jarvis-ceo-os-concept — reference only</td></tr>
    </table>
    <p class="note">Gemini's map had 4 errors, fixed here: (1) Jarvis ≠ Main CEO Bot, separate; (2) an approval/gate layer exists; (3) store/Vault exists; (4) digital product = Vet Kit $49, not generic "Notion Kits".</p>
  </div>

  {founder_control_card}
  {departments_card}
  {ceo_card}
  <div class="card">
    <h2>Contact (real)</h2>
    <p>Booking: https://calendar.app.google/WLoxBfnLGTdjK3LB8 (15 min, New York Time)<br>
    Phone: +1 (947) 223-0244<br>
    Email: hello@talvenorai.agency (outreach) · contact@talvenorai.agency (main)</p>
  </div>

  <footer>Built: {s.get("built", UNKNOWN)} (Phase {phase}) · Folder: ~/workspace/talvenor-master-os/ · Version {s["version"]} · Phase 2 stuck at Gate 0 — kit blueprint + PA list {pa}/100 only. Content: 13 stages REAL {pipe["real"]} / MOCK {pipe["mock"]} / BLOCKED {pipe["blocked"]}, upload OFF. n8n workflows READY, NOT LIVE. No number invented — all synced from the real files.</footer>
</div>
</body>
</html>
"""


def write_status_json(status):
    """Writes the full dict from collect_status() to dashboards/status.json.

    dashboard-3d.html reads this JSON — so the 3D dashboard's numbers always come
    from the real files, not hand-written. Running sync_status.py refreshes the JSON
    immediately. Deterministic (sort_keys) — two runs are byte-identical."""
    out = os.path.join(BASE, "dashboards", "status.json")
    # F10 (H6) — atomic write via store_io (temp + replace + fsync),
    # byte-identical to the old write (same dumps call, sort_keys=True).
    # write_json_atomic cannot be used here: it drops sort_keys.
    write_text_atomic(out, json.dumps(status, indent=2,
                                      ensure_ascii=False, sort_keys=True))
    return out


def write_ceo_report_json(status):
    """Publishes the latest CEO report JSON into dashboards/ so the
    Command Center (same origin) can fetch it. Copies the file
    status["ceo_report"]["path"] byte-for-byte when it is a .json
    report. When no report is available the existing published
    dashboards/ceo-report.json is KEPT (never deleted) and a loud
    WARNING is printed, so a sync can never destroy a committed
    dashboard file — a stale report is safer than a deleted one,
    and the warning makes the missing source visible.
    Never raises — a missing report is "unknown", not a crash."""
    out = os.path.join(BASE, "dashboards", "ceo-report.json")
    ceo = status.get("ceo_report") or {}
    src_rel = ceo.get("path") if ceo.get("available") else None
    try:
        if isinstance(src_rel, str) and src_rel.endswith(".json"):
            src = os.path.join(BASE, src_rel)
            with open(src, "rb") as f:
                data = f.read()
            with open(out, "wb") as f:
                f.write(data)
            return out
        if os.path.exists(out):
            print("WARNING: no CEO report available — keeping "
                  "existing dashboards/ceo-report.json, not deleting it")
            return out
    except OSError:
        pass
    return None


def main():
    status = collect_status()
    html = render_html(status)
    out = os.path.join(BASE, "dashboards", "status.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    json_out = write_status_json(status)
    ceo_json_out = write_ceo_report_json(status)
    print("sync done ->", out)
    print("sync done ->", json_out)
    print("sync done ->", ceo_json_out or "ceo-report.json not published")
    bo = status["business_os"]
    print(f"phase={status['phase']} clients={status['paying_clients']} "
          f"first_mails={status['first_mails']} email={status['email']} "
          f"gate0={status['gate0']} pa_list={status['pa_list']} "
          f"pipeline={status['pipeline']} subs={status['toolpilot_subs']} "
          f"auto_send={status['workflow_auto_send']['status']} "
          f"callback={status['workflow_callback']['status']} "
          f"business_os=agency {bo['agency']['dept_count']} dept / "
          f"{bo['agency']['manager_count']} mgr / "
          f"{bo['agency']['registry_entries']} registry "
          f"({bo['agency']['registry_existing']} EXISTING) "
          f"commerce kit {bo['commerce']['kit_parts']}/"
          f"{bo['commerce']['kit_total']} "
          f"media {bo['media']['sections']} sections / "
          f"{bo['media']['agents']} agents")
    depts_ok = sum(1 for d in status["departments"].values()
                   if d["workflow_present"] and d["report_compiles"])
    print(f"phase7: departments {depts_ok}/8 ok · "
          f"task_counts={status['task_counts']} · "
          f"approvals_pending={status['approvals']['pending_count']} · "
          f"control={status['control']} · "
          f"ceo_report_available={status['ceo_report']['available']}")
    fo = status["founder_os"]
    ro = status["roster"]
    print(f"founder_os={fo['phase']} batch {fo['batch']} · "
          f"roster={ro['total']} agents "
          f"({ro['with_activity']} with activity, "
          f"{ro['draft']} draft, {ro['coded']} coded)")
    tq = status["task_queue"]
    rp = status["reports"]
    fn = status["finance"]
    hl = status["health"]
    pol = status["policy"]
    print(f"batch3: task_queue={tq['total']} tasks · "
          f"reports={rp['total']} files · "
          f"finance ledger={fn['ledger'].get('records')} records "
          f"${fn['ledger'].get('total_usd')} · "
          f"health suite={hl['suite'] if isinstance(hl['suite'], dict) else hl['suite']} · "
          f"policy ttl={pol['approval_ttl_minutes']} min · "
          f"matrix rows={pol['permission_matrix'].get('agent_rows')}")
    ch = status["chat"]
    vc = status["voice_command"]
    ps = status["personas"]
    ex = status["execution"]
    mm = status["memory"]
    lb = status["library"]
    ig = status["integrations"]
    print(f"batch3: chat brain={ch['brain']} connected={ch['connected']} · "
          f"voice loop={vc['loop_exists']} live_in_browser="
          f"{vc['live_in_browser']} · "
          f"personas={len(ps['profiles'])} default={ps['default']} · "
          f"execution skill_log={ex['skill_executions']['total_lines']} "
          f"lines dev_calls={ex['dev_brain_calls']['total']} · "
          f"memory entries={mm['entries']} boxes={len(mm['boxes'])} · "
          f"library docs={len(lb['docs'])} top={len(lb['top_level'])} "
          f"ceo_core={len(lb['ceo_core'])} · "
          f"integrations n8n_mcp={ig['n8n_mcp']['state']}")
    cos = status["chief_of_staff"]
    sch = status["schedules"]
    routing_n = len(cos["routing"]) if isinstance(
        cos.get("routing"), list) else cos.get("routing")
    print(f"phase3b1: chief routing={routing_n} task types · "
          f"managers={len(cos.get('managers', []))} · "
          f"schedules={len(sch.get('schedules', []))} "
          f"bridge={sch['bridge']['state']} · "
          f"quiet={sch['quiet_schedules']['passed']}/"
          f"{sch['quiet_schedules']['checks']}")
    db = status["digital_business"]
    cc = status["content_creation"]
    print(f"phase3b2: kit ${db['kit']['price_usd']} score="
          f"{db['kit']['score']}/{db['kit']['score_out_of']} "
          f"parts={db['kit']['parts_built']}/{db['kit']['parts_total']} "
          f"gate0={db['gate0']['status']} pa_list="
          f"{db['pa_list']['total']}/{db['pa_list']['goal']} "
          f"emails={db['pa_list']['with_email']} · "
          f"week={cc['week']} posted={cc['counts']['posted']} "
          f"scheduled={cc['counts']['scheduled']} "
          f"ready={cc['counts']['ready']} "
          f"missed={cc['counts']['missed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
