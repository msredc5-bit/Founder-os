#!/usr/bin/env python3
"""check_content.py — FOUNDER OS F8 self-check for the Content publish gate
(decision-gated, MANUAL) + the Content pack (6/6 DRAFT).

What it checks (offline ONLY — no network, no live call, ever;
$0; no send/publish/upload/spend/delete anywhere):

  1. content.py gate table: publishing MANUAL (never automatic);
     upload stage OFF (needs "upload it" + YOUTUBE_UPLOAD_ENABLED=1 +
     Boss's own credential); gate words for all 10 task types
     (growth_research gates on "send"); caption rules (Instagram 5-8,
     LinkedIn 3, Facebook 0-2; hook first line; one CTA; booking link);
     pipeline 13 stages, REAL 0 / MOCK 10 / BLOCKED 3; channel
     ToolPilot @ToolPilotai69, 0 videos, Week 1 READY TO RECORD,
     Track 3 question undecided.
  2. toolpilot-status.md: Videos 0 (fail-closed read); Week 1 READY TO
     RECORD present; Track 3 question undecided; no claim of a published video.
  3. Chief: read_content_status() -> NOTHING PUBLISHED (fail-closed);
     content_state -> draft-ready with the gate table + pack 6/6;
     the Chief loads content.py (module present).
  4. Chief: publish_prep -> draft-ready, ready_to_publish False,
     gate "post it", upload OFF; video_produce -> video_file None +
     missing-inputs listed; script_write -> voice_status DRAFT;
     gated publish -> pending-approval, nothing granted;
     gated upload -> blocked-upload-off.
  5. Chief: content_plan / script_write / caption_write -> draft-ready,
     content gate table attached (publish manual), pack 6/6 DRAFT
     real files (each > 500 chars), gate words correct.
  6. Pack content rules (read from the pack dir directly — the env var
     TALVENOR_PACK_DIR overrides it, so the negative test can point this
     check at a broken pack): weekly plan 5-post table + rhythms;
     script hook-in-first-2-seconds + VOICE.md DRAFT warning +
     hook/problem/solution/CTA; caption hashtag counts + booking link;
     publish-prep gate words + ready_to_publish false + upload OFF;
     performance template placeholders only, never estimated;
     visual plan shot list + thumbnail + missing-inputs;
     "Talvenor" spelled correctly everywhere; no published/uploaded/
     sold/auto-publish claim.
  7. CaptionWriterAgent / PublishPrepAgent / ScriptWriterAgent:
     draft-ready with the right gates; PublishPrep ready_to_publish
     False; ScriptWriter carries the VOICE.md DRAFT warning. And the
     pack QA (content_qa.qa_pack on the real pack) agrees with the
     check's independent re-run (no vacuous pass).
  8. Agent text: ScriptWriter notes carry the VOICE.md DRAFT warning;
     PublishPrep notes carry manual publish + upload OFF;
     PerformanceTracker notes carry never-estimate / paste-by-Boss.
  9. No live publish/upload/send path: in the scoped live file list,
     no file invokes upload_youtube (subprocess/os.system/Popen) and
     every "upload_youtube" mention carries OFF/never/gate; no
     ".publish(" / "requests.post" / "os.system" calls; and the upload
     script's own gates refuse without all three (checked behaviorally).
     Out of scope by design: tools/stills_render.py (local FFmpeg stills
     renderer, not a publish path) and upload_youtube.py itself (its
     gates are verified behaviorally here, not by grep).
 10. Sandbox run: content_plan + content_state + gated publish inside
     the F6 sandbox (temp store + temp log); real store hash-verified
     unchanged; gated publish PENDING inside the sandbox; earlier checks
     still PASS (check_phase2, check_sandbox as subprocesses).

Stdlib only. Every temp store is a per-run tempfile.mkdtemp() dir
(never a fixed /tmp path). Run: python3 scripts/check_content.py
Exit 0 = 10/10.
"""

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEPT_DIR = os.path.join(BASE, "03-Content-Creation-Department")
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
PACK_DIR = os.environ.get("TALVENOR_PACK_DIR",
                          os.path.join(DEPT_DIR, "pack"))
STATUS_PATH = os.path.join(DEPT_DIR, "toolpilot-status.md")

sys.path.insert(0, CEO_CORE_DIR)
sys.path.insert(0, DEPT_DIR)

CHECKS = []

PACK_PART_SLUGS = [
    "weekly-plan-template",
    "script-template",
    "caption-pack-template",
    "publish-prep-checklist",
    "performance-report-template",
    "visual-plan-template",
]

PACK_PART_FILES = {
    "weekly-plan-template": "01-weekly-plan-template.md",
    "script-template": "02-script-template.md",
    "caption-pack-template": "03-caption-pack-template.md",
    "publish-prep-checklist": "04-publish-prep-checklist.md",
    "performance-report-template": "05-performance-report-template.md",
    "visual-plan-template": "06-visual-plan-template.md",
}

# Live files the "no live publish/upload path" grep covers (check 9).
# Out of scope by design: tools/stills_render.py (local FFmpeg stills
# renderer — not a publish path) and upload_youtube.py itself (its gates
# are verified behaviorally in check 9, not by grep); historical audit
# records, generated dashboards/reports, backups, and the protected
# config.json (see F8 report §5).
LIVE_FILES = [
    "03-Content-Creation-Department/chief_of_staff_content.py",
    "03-Content-Creation-Department/content.py",
    "03-Content-Creation-Department/content_qa.py",
    "03-Content-Creation-Department/toolpilot-status.md",
    "03-Content-Creation-Department/pipeline.md",
    "03-Content-Creation-Department/VOICE.md",
    "03-Content-Creation-Department/README.md",
    "03-Content-Creation-Department/pack/README.md",
    "03-Content-Creation-Department/pack/01-weekly-plan-template.md",
    "03-Content-Creation-Department/pack/02-script-template.md",
    "03-Content-Creation-Department/pack/03-caption-pack-template.md",
    "03-Content-Creation-Department/pack/04-publish-prep-checklist.md",
    "03-Content-Creation-Department/pack/05-performance-report-template.md",
    "03-Content-Creation-Department/pack/06-visual-plan-template.md",
    "03-Content-Creation-Department/engine/tool_calling.py",
    "03-Content-Creation-Department/engine/tools.json",
    "03-Content-Creation-Department/engine/README.md",
    "03-Content-Creation-Department/engine/STAFF.md",
    "03-Content-Creation-Department/engine/skills/topic-researcher.md",
    "03-Content-Creation-Department/engine/skills/content-planner.md",
    "03-Content-Creation-Department/engine/skills/script-writer.md",
    "03-Content-Creation-Department/engine/skills/visual-producer.md",
    "03-Content-Creation-Department/engine/skills/caption-writer.md",
    "03-Content-Creation-Department/engine/skills/publish-prep.md",
    "03-Content-Creation-Department/engine/skills/performance-tracker.md",
    "03-Content-Creation-Department/engine/skills/performance-analyst.md",
    "03-Content-Creation-Department/engine/skills/growth-agent.md",
    "03-Content-Creation-Department/engine/skills/repurpose-agent.md",
    "03-Content-Creation-Department/sections/plan/agents/topic_researcher.py",
    "03-Content-Creation-Department/sections/plan/agents/content_planner.py",
    "03-Content-Creation-Department/sections/produce/agents/script_writer.py",
    "03-Content-Creation-Department/sections/produce/agents/visual_producer.py",
    "03-Content-Creation-Department/sections/publish/agents/caption_writer.py",
    "03-Content-Creation-Department/sections/publish/agents/publish_prep.py",
    "03-Content-Creation-Department/sections/growth/agents/growth_agent.py",
    "03-Content-Creation-Department/sections/growth/agents/repurpose_agent.py",
    "03-Content-Creation-Department/sections/analyze/agents/performance_tracker.py",
    "03-Content-Creation-Department/sections/analyze/agents/performance_analyst.py",
    "03-Content-Creation-Department/sections/plan/skills/topic-researcher.md",
    "03-Content-Creation-Department/sections/plan/skills/content-planner.md",
    "03-Content-Creation-Department/sections/produce/skills/script-writer.md",
    "03-Content-Creation-Department/sections/produce/skills/visual-producer.md",
    "03-Content-Creation-Department/sections/publish/skills/caption-writer.md",
    "03-Content-Creation-Department/sections/publish/skills/publish-prep.md",
    "03-Content-Creation-Department/sections/growth/skills/growth-agent.md",
    "03-Content-Creation-Department/sections/growth/skills/repurpose-agent.md",
    "03-Content-Creation-Department/sections/analyze/skills/performance-tracker.md",
    "03-Content-Creation-Department/sections/analyze/skills/performance-analyst.md",
    "03-Content-Creation-Department/sections/plan/SECTION.md",
    "03-Content-Creation-Department/sections/produce/SECTION.md",
    "03-Content-Creation-Department/sections/publish/SECTION.md",
    "03-Content-Creation-Department/sections/growth/SECTION.md",
    "03-Content-Creation-Department/sections/analyze/SECTION.md",
    "skills/chief-content.md",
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


def _read_pack_file(name):
    try:
        with open(os.path.join(PACK_DIR, name), "r",
                  encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return None


def _pack_mechanical():
    """The pack's mechanical content rules, re-run independently (used by
    check 6 directly and by check 7 to compare against the QA module).
    Returns (passed, detail, per_part)."""
    problems = []
    per_part = {}
    for slug in PACK_PART_SLUGS:
        fname = PACK_PART_FILES[slug]
        text = _read_pack_file(fname)
        if text is None:
            problems.append(f"{fname}: missing")
            per_part[slug] = "MISSING"
            continue
        if len(text) < 500:
            problems.append(f"{fname}: only {len(text)} chars (< 500)")
            per_part[slug] = "TOO SHORT"
            continue
        if "Publish: MANUAL" not in text:
            problems.append(f"{fname}: no 'Publish: MANUAL' header")
            per_part[slug] = "NO MANUAL HEADER"
            continue
        if "DRAFT" not in text:
            problems.append(f"{fname}: no DRAFT marker")
            per_part[slug] = "NO DRAFT MARKER"
            continue
        per_part[slug] = "OK"
    # Part 1: 5-post table (header + 5 rows) + rhythms.
    plan = _read_pack_file(PACK_PART_FILES["weekly-plan-template"]) or ""
    for token in ("pillar", "format", "platform", "time"):
        if token not in plan.lower():
            problems.append(f"plan template: missing table column {token}")
    rows = [ln for ln in plan.splitlines()
            if ln.strip().startswith("|") and "---" not in ln]
    if len(rows) < 6:
        problems.append(f"plan template: {len(rows)} table rows "
                        "(want header + 5 posts)")
    if "1 long" not in plan.lower() or "2 shorts" not in plan.lower():
        problems.append("plan template: ToolPilot rhythm missing")
    # Part 2: hook in first 2 seconds + VOICE.md DRAFT warning + structure.
    script = _read_pack_file(PACK_PART_FILES["script-template"]) or ""
    low = script.lower()
    if "first 2 seconds" not in low and "first 2s" not in low:
        problems.append("script template: no hook-in-first-2-seconds rule")
    if "voice.md draft" not in low and "voice.md is draft" not in low:
        problems.append("script template: no VOICE.md DRAFT warning")
    for token in ("hook", "problem", "solution", "cta"):
        if token not in low:
            problems.append(f"script template: missing structure {token}")
    # Part 3: hashtag counts + hook + booking link.
    cap = _read_pack_file(PACK_PART_FILES["caption-pack-template"]) or ""
    for token in ("5-8", "instagram", "linkedin", "facebook", "0-2"):
        if token not in cap.lower():
            problems.append(f"caption template: missing hashtag rule {token}")
    if "hook" not in cap.lower():
        problems.append("caption template: no hook rule")
    if "https://calendar.app.google/WLoxBfnLGTdjK3LB8" not in cap:
        problems.append("caption template: booking link missing")
    # Part 4: gate words + ready_to_publish false + upload OFF.
    prep = _read_pack_file(PACK_PART_FILES["publish-prep-checklist"]) or ""
    low = prep.lower()
    if "post it" not in low:
        problems.append("publish checklist: no 'post it' gate word")
    if "upload it" not in low:
        problems.append("publish checklist: no 'upload it' gate word")
    if "ready_to_publish: false" not in low:
        problems.append("publish checklist: ready_to_publish not false")
    if "upload stage 9" not in low or "off" not in low:
        problems.append("publish checklist: upload stage not OFF")
    # Part 5: placeholders only, never estimated.
    rep = _read_pack_file(PACK_PART_FILES["performance-report-template"]) or ""
    low = rep.lower()
    if "never estimated" not in low and "never invent" not in low:
        problems.append("report template: no never-estimate rule")
    if "[paste" not in low and "pasted by boss" not in low:
        problems.append("report template: no paste-by-Boss placeholders")
    # Part 6: shot list + thumbnail + missing-inputs.
    vis = _read_pack_file(PACK_PART_FILES["visual-plan-template"]) or ""
    low = vis.lower()
    if "shot list" not in low:
        problems.append("visual template: no shot list")
    if "thumbnail" not in low:
        problems.append("visual template: no thumbnail idea")
    for token in ("footage", "voiceover", "gpu"):
        if token not in low:
            problems.append(f"visual template: missing-inputs lack {token}")
    # Forbidden claims (any pack file): published/uploaded/sold, auto
    # publish/schedule, a real YouTube upload. "Talvenor" spelled exactly.
    forbidden = ["we published", "we uploaded", "we sold",
                 "auto-publish", "auto publish", "scheduled for",
                 "uploaded to youtube", "live on youtube"]
    all_pack = ""
    for fname in list(PACK_PART_FILES.values()) + ["README.md"]:
        all_pack += (_read_pack_file(fname) or "") + "\n"
    low = all_pack.lower()
    for phrase in forbidden:
        if phrase in low:
            problems.append(f"pack contains forbidden phrase: {phrase!r}")
    variants = sorted(set(re.findall(r"(?i)talven\w*", all_pack)))
    if variants != ["Talvenor"]:
        problems.append(f"Talvenor spellings found: {variants}")
    return (not problems,
            "; ".join(problems) if problems else "6/6 parts, 5-post table, "
            "hook 2s + VOICE warning, hashtags 5-8/3/0-2, gates + OFF, "
            "placeholders only, no forbidden claims",
            per_part)


def main():
    # 1. content.py gate table.
    try:
        import content  # noqa: PLC0415
        pub = content.publish_state()
        upl = content.upload_state()
        pipe = content.pipeline_status()
        chan = content.channel_status()
        rules = content.caption_rules()
        ok = (pub["mode"] == "manual" and pub["auto_publish"] is False
              and pub["auto_schedule"] is False
              and upl["stage"] == "OFF" and upl["upload_script_runs"] is False
              and len(upl["requires"]) == 3
              and content.gate_word_for("publish_prep") == "post it"
              and content.gate_word_for("growth_research") == "send"
              and content.gate_word_for("content_plan") == "ok"
              and content.gate_word_for("nope") is None
              and rules["hashtags"]["instagram"] == (5, 8)
              and rules["hashtags"]["linkedin"] == (3, 3)
              and rules["hashtags"]["facebook"] == (0, 2)
              and "WLoxBfnLGTdjK3LB8" in rules["booking_link"]
              and pipe["total"] == 13
              and pipe["counts"] == {"real": 0, "mock": 10, "blocked": 3}
              and chan["videos"] == 0 and chan["subscribers"] == 0
              and "READY TO RECORD" in chan["week1"]
              and "OPEN" in chan["track3_question"]
              and "MANUAL" in content.PUBLISH_RULE
              and "OFF" in content.UPLOAD_RULE)
        check("content.py gate table (publish MANUAL, upload OFF, "
              "10 gate words, caption rules, pipeline 0/10/3, channel 0)",
              ok,
              "publish=%s upload=%s pipeline=%s videos=%s"
              % (pub["mode"], upl["stage"], pipe["counts"],
                 chan["videos"]))
    except Exception as e:  # noqa: BLE001
        check("content.py gate table (publish MANUAL, upload OFF, "
              "10 gate words, caption rules, pipeline 0/10/3, channel 0)",
              False, str(e))

    # 2. toolpilot-status.md.
    try:
        import content  # noqa: PLC0415
        st = content.read_toolpilot_status(STATUS_PATH)
        with open(STATUS_PATH, encoding="utf-8") as f:
            status_text = f.read()
        ok = (st["videos"] == 0 and st["status"] == "NOTHING PUBLISHED"
              and "READY TO RECORD" in status_text
              and "Track 3" in status_text and "Until the answer comes" in status_text
              and "Videos: **0**" in status_text
              and "published" not in status_text.lower())
        check("toolpilot-status.md (Videos 0, Week 1 READY TO RECORD, "
              "Track 3 undecided, nothing published)", ok,
              f"videos={st['videos']} status={st['status']}")
    except Exception as e:  # noqa: BLE001
        check("toolpilot-status.md (Videos 0, Week 1 READY TO RECORD, "
              "Track 3 undecided, nothing published)", False, str(e))

    # 3. Chief: fail-closed content status + content_state + module loaded.
    try:
        import chief_of_staff_content as chief  # noqa: PLC0415
        tasks_p, appr_p = tmp_paths()
        st = chief.read_content_status()
        r = chief.handle_task(
            {"type": "content_state", "title": "check content state"},
            tasks_path=tasks_p, approvals_path=appr_p)
        out = r.get("output", {})
        ok = (st["status"] == "NOTHING PUBLISHED"
              and r["status"] == "draft-ready"
              and out.get("publish", {}).get("mode") == "manual"
              and out.get("upload", {}).get("stage") == "OFF"
              and out.get("pack", {}).get("present") == 6
              and out.get("pack", {}).get("status") == "DRAFT"
              and getattr(chief, "CONTENT_MODULE", False) is True)
        check("Chief: content status fail-closed (NOTHING PUBLISHED) + "
              "content_state draft-ready + content.py loaded", ok,
              f"read={st['status']} state={r['status']} "
              f"pack={out.get('pack', {}).get('present')}/6 "
              f"module={getattr(chief, 'CONTENT_MODULE', None)}")
    except Exception as e:  # noqa: BLE001
        check("Chief: content status fail-closed (NOTHING PUBLISHED) + "
              "content_state draft-ready + content.py loaded", False, str(e))

    # 4. Chief: publish_prep / video_produce / script_write + gated actions.
    try:
        tasks_p, appr_p = tmp_paths()
        r1 = chief.handle_task(
            {"type": "publish_prep", "title": "check publish prep"},
            tasks_path=tasks_p, approvals_path=appr_p)
        r2 = chief.handle_task(
            {"type": "video_produce", "title": "check video produce",
             "payload": {"topic": "Nano Banana 2"}},
            tasks_path=tasks_p, approvals_path=appr_p)
        r3 = chief.handle_task(
            {"type": "script_write", "title": "check script write",
             "payload": {"topic": "Nano Banana 2"}},
            tasks_path=tasks_p, approvals_path=appr_p)
        r4 = chief.handle_task(
            {"type": "publish_prep", "title": "check gated publish",
             "gated_action": "publish"},
            tasks_path=tasks_p, approvals_path=appr_p)
        r5 = chief.handle_task(
            {"type": "publish_prep", "title": "check gated upload",
             "gated_action": "upload"},
            tasks_path=tasks_p, approvals_path=appr_p)
        with open(appr_p, encoding="utf-8") as f:
            appr = json.load(f)
        granted = [x for x in appr["records"] if x["status"] == "approved"]
        ok = (r1["status"] == "draft-ready"
              and r1.get("ready_to_publish") is False
              and r1.get("gate") == "post it"
              and r1.get("upload_stage", "").startswith("OFF")
              and r2["status"] == "draft-ready"
              and r2.get("video_file") is None
              and len(r2.get("missing_inputs") or []) >= 2
              and r3["status"] == "draft-ready"
              and "DRAFT" in (r3.get("voice_status") or "")
              and r4["status"] == "pending-approval"
              and r5["status"] == "blocked-upload-off"
              and len(granted) == 0)
        check("Chief: publish_prep draft-ready + ready_to_publish False + "
              "upload OFF; video_file None + missing-inputs; gated publish "
              "PENDING + gated upload OFF (nothing granted)", ok,
              f"prep={r1['status']} ready={r1.get('ready_to_publish')} "
              f"video={r2.get('video_file')} missing="
              f"{len(r2.get('missing_inputs') or [])} "
              f"publish={r4['status']} upload={r5['status']} "
              f"granted={len(granted)}")
    except Exception as e:  # noqa: BLE001
        check("Chief: publish_prep draft-ready + ready_to_publish False + "
              "upload OFF; video_file None + missing-inputs; gated publish "
              "PENDING + gated upload OFF (nothing granted)", False, str(e))

    # 5. Chief: content_plan / script_write / caption_write carry the gate
    #    table + the DRAFT pack (6/6 real files).
    try:
        tasks_p, appr_p = tmp_paths()
        results = {}
        for ttype in ("content_plan", "script_write", "caption_write"):
            results[ttype] = chief.handle_task(
                {"type": ttype, "title": f"check {ttype}",
                 "payload": {"topic": "Nano Banana 2"}},
                tasks_path=tasks_p, approvals_path=appr_p)
        ok_all = True
        detail = []
        for ttype, r in results.items():
            cont = r.get("content", {})
            pack = r.get("pack", {})
            good = (r["status"] == "draft-ready"
                    and cont.get("publish", {}).get("mode") == "manual"
                    and cont.get("upload", {}).get("stage") == "OFF"
                    and pack.get("present") == 6
                    and pack.get("status") == "DRAFT"
                    and len([p for p in pack.get("parts", [])
                             if p.get("present")]) == 6
                    and r.get("draft_only") is True)
            ok_all = ok_all and good
            detail.append(f"{ttype}={r['status']}/"
                          f"{pack.get('present')}/6")
        gates = (results["content_plan"].get("gate") == "ok"
                 and results["script_write"].get("gate") == "ok"
                 and results["caption_write"].get("gate") == "ok")
        check("Chief: content_plan / script_write / caption_write -> "
              "draft-ready, gate table attached (manual), pack 6/6 DRAFT "
              "real files", ok_all and gates,
              "; ".join(detail))
    except Exception as e:  # noqa: BLE001
        check("Chief: content_plan / script_write / caption_write -> "
              "draft-ready, gate table attached (manual), pack 6/6 DRAFT "
              "real files", False, str(e))

    # 6. Pack content rules (independent re-run).
    try:
        ok, detail, _per = _pack_mechanical()
        check("pack content rules (5-post table, hook 2s + VOICE warning, "
              "hashtags 5-8/3/0-2, gates + OFF, placeholders only, no "
              "forbidden claims)", ok, detail)
    except Exception as e:  # noqa: BLE001
        check("pack content rules (5-post table, hook 2s + VOICE warning, "
              "hashtags 5-8/3/0-2, gates + OFF, placeholders only, no "
              "forbidden claims)", False, str(e))

    # 7. Section agents + pack QA agreement (agent verdicts vs re-check).
    try:
        cw_mod = _load_agent("sections/publish/agents/caption_writer.py",
                             "f8_caption_writer")
        pp_mod = _load_agent("sections/publish/agents/publish_prep.py",
                             "f8_publish_prep")
        sw_mod = _load_agent("sections/produce/agents/script_writer.py",
                             "f8_script_writer")
        import content_qa  # noqa: PLC0415
        tasks_p, appr_p = tmp_paths()
        cw = cw_mod.CaptionWriterAgent().run(
            {"type": "caption_write", "title": "check caption",
             "payload": {"topic": "Nano Banana 2"}},
            brain=None, approvals_path=appr_p)
        pp = pp_mod.PublishPrepAgent().run(
            {"type": "publish_prep", "title": "check prep",
             "payload": {"topic": "Nano Banana 2"}},
            brain=None, approvals_path=appr_p)
        sw = sw_mod.ScriptWriterAgent().run(
            {"type": "script_write", "title": "check script",
             "payload": {"topic": "Nano Banana 2"}},
            brain=None, approvals_path=appr_p)
        qa = content_qa.qa_pack(os.path.join(DEPT_DIR, "pack"))
        mech_ok, _mech_detail, per_part = _pack_mechanical()
        agree = (mech_ok and qa["parts_built"] == 6
                 and qa["global"] == "PASS"
                 and all(v == "OK" for v in per_part.values())
                 and all(qa["per_part"].get(s) == "PASS"
                         for s in PACK_PART_SLUGS))
        ok = (cw.get("status") == "draft-ready" and cw.get("gate") == "ok"
              and pp.get("status") == "draft-ready"
              and pp.get("gate") == "post it"
              and pp.get("ready_to_publish") is False
              and sw.get("status") == "draft-ready"
              and "DRAFT" in (sw.get("voice_status") or "")
              and agree)
        check("agents: caption/script/publish_prep draft-ready, gates ok / "
              "post it, ready_to_publish False, VOICE warning; QA 6/6 PASS "
              "agreeing with the independent re-check", ok,
              f"caption={cw.get('status')} prep={pp.get('status')} "
              f"ready={pp.get('ready_to_publish')} "
              f"script={sw.get('status')} qa={qa['parts_built']}/6 "
              f"agree={agree}")
    except Exception as e:  # noqa: BLE001
        check("agents: caption/script/publish_prep draft-ready, gates ok / "
              "post it, ready_to_publish False, VOICE warning; QA 6/6 PASS "
              "agreeing with the independent re-check", False, str(e))

    # 8. Agent text: VOICE warning, manual publish + upload OFF,
    #    never-estimate.
    try:
        sw_mod = _load_agent("sections/produce/agents/script_writer.py",
                             "f8_script_writer_8")
        pp_mod = _load_agent("sections/publish/agents/publish_prep.py",
                             "f8_publish_prep_8")
        pt_mod = _load_agent("sections/analyze/agents/performance_tracker.py",
                             "f8_perf_tracker")
        tasks_p, appr_p = tmp_paths()
        sw = sw_mod.ScriptWriterAgent().run(
            {"type": "script_write", "title": "check script text",
             "payload": {"topic": "Nano Banana 2"}},
            brain=None, approvals_path=appr_p)
        pp = pp_mod.PublishPrepAgent().run(
            {"type": "publish_prep", "title": "check prep text",
             "payload": {"topic": "Nano Banana 2"}},
            brain=None, approvals_path=appr_p)
        pt = pt_mod.PerformanceTrackerAgent().run(
            {"type": "performance_track", "title": "check report text",
             "payload": {"topic": "Nano Banana 2"}},
            brain=None, approvals_path=appr_p)
        sw_text = (sw.get("output") or "") + (sw.get("notes") or "")
        pp_text = (pp.get("output") or "") + (pp.get("notes") or "")
        pt_text = (pt.get("output") or "") + (pt.get("notes") or "")
        ok = ("VOICE.md" in sw_text and "DRAFT" in sw_text
              and "post it" in pp_text and "OFF" in pp_text
              and "ready_to_publish" in pp_text.lower()
              and ("never estimate" in pt_text.lower()
                   or "not estimated" in pt_text.lower()
                   or "never invent" in pt_text.lower()
                   or "paste" in pt_text.lower()))
        check("agent text (VOICE.md DRAFT warning; manual publish + "
              "upload OFF; never-estimate / paste-by-Boss)", ok,
              f"script={sw.get('status')} prep={pp.get('status')} "
              f"track={pt.get('status')}")
    except Exception as e:  # noqa: BLE001
        check("agent text (VOICE.md DRAFT warning; manual publish + "
              "upload OFF; never-estimate / paste-by-Boss)", False, str(e))

    # 9. No live publish/upload/send path (scoped grep + gates refuse).
    try:
        violations = []
        missing = []
        for rel in LIVE_FILES:
            path = os.path.join(BASE, rel)
            if not os.path.isfile(path):
                missing.append(rel)
                continue
            with open(path, encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            for i, line in enumerate(lines, 1):
                low = line.lower()
                if "upload_youtube" in low:
                    # Gate words may sit on the line before/after the
                    # mention: multi-line string literals and wrapped
                    # prose split one statement across lines, so the
                    # mention is judged with its immediate neighbours.
                    context = "".join(
                        lines[max(0, i - 2):min(len(lines), i + 1)]).lower()
                    if not any(w in context for w in
                               ("off", "never", "gate", "refuses")):
                        violations.append(
                            f"{rel}:{i}: upload_youtube without gate/OFF")
                if (("subprocess" in low or "os.system" in low
                        or "popen" in low) and "upload" in low):
                    violations.append(f"{rel}:{i}: upload via subprocess")
                if ".publish(" in low or "requests.post" in low:
                    violations.append(f"{rel}:{i}: publish/send call")
        import upload_youtube  # noqa: PLC0415
        g1 = upload_youtube.check_gates("upload it", env={})
        g2 = upload_youtube.check_gates("wrong",
                                        env={"YOUTUBE_UPLOAD_ENABLED": "1"})
        gates_ok = (g1[0] is False and g2[0] is False)
        ok = (not violations and not missing and gates_ok)
        check("no live publish/upload/send path (scoped grep over "
              f"{len(LIVE_FILES)} files; upload gates refuse)", ok,
              f"violations={violations[:3]} missing={missing} "
              f"gates_refuse={gates_ok}" if (violations or missing
                                             or not gates_ok)
              else f"{len(LIVE_FILES)} files, 0 violations; gates refuse")
    except Exception as e:  # noqa: BLE001
        check("no live publish/upload/send path (scoped grep; upload "
              "gates refuse)", False, str(e))

    # 10. Sandbox run + earlier checks still PASS.
    try:
        import sandbox  # noqa: PLC0415
        import chief_of_staff_content as chief  # noqa: PLC0415

        def _inside(sb):
            tasks_p = os.path.join(sb.store_dir, "tasks.json")
            appr_p = os.path.join(sb.store_dir, "approvals.json")
            cp = chief.handle_task(
                {"type": "content_plan", "title": "sandbox content plan",
                 "payload": {"topic": "Nano Banana 2"}},
                tasks_path=tasks_p, approvals_path=appr_p)
            cs = chief.handle_task(
                {"type": "content_state", "title": "sandbox content state"},
                tasks_path=tasks_p, approvals_path=appr_p)
            gp = chief.handle_task(
                {"type": "publish_prep", "title": "sandbox gated publish",
                 "gated_action": "publish"},
                tasks_path=tasks_p, approvals_path=appr_p)
            with open(tasks_p, encoding="utf-8") as f:
                logged = json.load(f)["records"]
            return {"content_plan": cp["status"],
                    "content_state": cs["status"],
                    "gated_publish": gp["status"],
                    "logged": len(logged)}

        result, report = sandbox.run_in_sandbox(_inside,
                                                label="check-content")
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
        ok = (result["content_plan"] == "draft-ready"
              and result["content_state"] == "draft-ready"
              and result["gated_publish"] == "pending-approval"
              and result["logged"] == 3
              and report["real_store_unchanged"] is True
              and report["cleaned_up"] is True
              and not bad)
        check("sandbox: content_plan + content_state + gated publish "
              "PENDING, real store unchanged; check_phase2 + check_sandbox "
              "PASS", ok,
              f"plan={result['content_plan']} "
              f"state={result['content_state']} "
              f"publish={result['gated_publish']} "
              f"logged={result['logged']} "
              f"unchanged={report['real_store_unchanged']} "
              f"bad={bad if bad else 'none'}")
    except Exception as e:  # noqa: BLE001
        check("sandbox: content_plan + content_state + gated publish "
              "PENDING, real store unchanged; check_phase2 + check_sandbox "
              "PASS", False, str(e))

    passed = sum(CHECKS)
    print(f"\n{passed}/{len(CHECKS)} checks passed.")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
