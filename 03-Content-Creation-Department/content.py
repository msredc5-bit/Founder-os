"""Content publish gate — decision-gated publish/upload state for the Content
Creation department (F8).

The publish gate, defined in code (2026-11-28, F8 — mirrors F7's gate0.py):
  - Publishing is MANUAL. Boss posts/uploads himself, one asset at a time,
    on his gate word ("post it" to post, "upload it" to upload). This system
    never publishes, schedules, uploads, sends, spends, or deletes — it only
    makes DRAFTs and holds gated work at the approval gate.
  - Upload stage 9 is OFF by default. It needs ALL THREE: Boss's "upload it"
    + YOUTUBE_UPLOAD_ENABLED=1 + Boss's own YouTube credential (OAuth).
    This Chief never runs upload_youtube.py.
  - Caption rules (standing, from the caption pack): hook first line, one
    CTA, hashtags Instagram 5-8, LinkedIn 3, Facebook 0-2; booking link
    https://calendar.app.google/WLoxBfnLGTdjK3LB8.
  - Pipeline: 13 stages, REAL 0, MOCK 10, BLOCKED 3 (stages 4, 5, 9).
    REAL 0 is the truth — no stage gives a real finished output yet;
    everything is a mock scaffold or blocked on Boss's step.
  - Channel: ToolPilot @ToolPilotai69 — 0 videos, 0 subscribers, 0 watch
    hours; Week 1 READY TO RECORD (Boss's OBS recording pending); the
    Track 3 question (ToolPilot or a brand-new channel?) is OPEN since
    2026-11-12 — this module makes no decision on it.
  - VOICE.md is DRAFT — no script is final until Boss corrects it.

No execution path: stdlib only, no send/publish/upload/spend/delete, no
network, no file writes. This module only describes the gate; it never acts.
"""

import os

# --- publish state (canonical — the Chief + agents + checks read this) -----
# publish_mode: "manual" (Boss posts himself, one asset at a time, on his
# gate word). There is no automatic mode — nothing in this repo may set one.
PUBLISH_MODE = "manual"

# upload_stage: "OFF" (default). Needs ALL THREE to turn on: Boss's
# "upload it" + YOUTUBE_UPLOAD_ENABLED=1 + Boss's own YouTube credential.
UPLOAD_STAGE = "OFF"

PUBLISH_RULE = (
    "Publishing is MANUAL: Boss posts/uploads himself, one asset at a time, "
    "on his gate word ('post it' to post, 'upload it' to upload). This "
    "system never publishes, schedules, uploads, sends, spends, or deletes."
)

UPLOAD_RULE = (
    "Upload stage 9 is OFF by default. It needs ALL THREE: Boss's 'upload it' "
    "+ YOUTUBE_UPLOAD_ENABLED=1 + Boss's own YouTube credential (OAuth). "
    "This Chief never runs upload_youtube.py."
)

# --- gate words per task type (from the Chief's ROUTING + SECTION_ROUTING --
# and the section agents' own `gate` attributes, verified 2026-11-28) -------
# Note: growth_research gates on "send" (GrowthAgent.gate) — its gated
# action is held at the approval gate, never executed.
GATE_WORDS = {
    "content_plan": "ok",
    "script_write": "ok",
    "video_produce": "ok",
    "caption_write": "ok",
    "publish_prep": "post it",
    "performance_track": "ok",
    "plan_weekly": "ok",
    "performance_analyze": "ok",
    "growth_research": "send",
    "repurpose_plan": "ok",
}

# --- caption rules (standing, from the caption pack + caption-writer skill) --
CAPTION_RULES = {
    "hook": "first line is the hook",
    "cta": "one clear call to action",
    "hashtags": {"instagram": (5, 8), "linkedin": (3, 3), "facebook": (0, 2)},
    "booking_link": "https://calendar.app.google/WLoxBfnLGTdjK3LB8",
    "brand_line": "Never miss a call. Never lose a job.",
    "never": ("no invented clients, stats, testimonials, prices, guarantees; "
              "no dental/medical/patient-health targeting"),
}

# --- pipeline: 13 stages (from pipeline.md — honest map, 2026-11-28) --------
# status: "mock" (scaffold draft), "blocked" (needs Boss's step / an input).
# No stage is "real" yet — REAL 0 is the truth.
PIPELINE_STAGES = [
    {"stage": "0a-niche", "name": "Niche finder", "status": "mock",
     "blocked_on": "nothing (skipped when the topic is known)"},
    {"stage": "0b-plan", "name": "Plan", "status": "mock",
     "blocked_on": "Boss's weekly hours"},
    {"stage": "1-research", "name": "Research", "status": "mock",
     "blocked_on": "nothing"},
    {"stage": "2a-concept", "name": "Concept", "status": "mock",
     "blocked_on": "nothing"},
    {"stage": "2b-script", "name": "Script", "status": "mock",
     "blocked_on": "VOICE.md correction (DRAFT — no script is final)"},
    {"stage": "3-visual-pack", "name": "Visual+Pack", "status": "mock",
     "blocked_on": "nothing"},
    {"stage": "4-video", "name": "Video", "status": "blocked",
     "blocked_on": "OBS recording / real footage (Week 1's 5 tests); "
                    "PC GPU name; or a paid video key (not under the $0 cap)"},
    {"stage": "5-edit", "name": "Edit", "status": "blocked",
     "blocked_on": "the video's transcript (comes once there is a video)"},
    {"stage": "6-caption-seo", "name": "Caption+SEO", "status": "mock",
     "blocked_on": "nothing"},
    {"stage": "7-publish-prep", "name": "Publish prep", "status": "mock",
     "blocked_on": "Boss's gate word: 'post it' to post, 'upload it' to upload"},
    {"stage": "8-report", "name": "Report", "status": "mock",
     "blocked_on": "no video published yet — metrics are 0"},
    {"stage": "9-upload", "name": "Upload", "status": "blocked",
     "blocked_on": "Boss's 'upload it' + YOUTUBE_UPLOAD_ENABLED=1 + "
                    "Boss's own YouTube credential (OAuth) — all three"},
    {"stage": "10-next-plan", "name": "Next plan", "status": "mock",
     "blocked_on": "no report yet (videos 0)"},
]

# --- channel (from toolpilot-status.md, 2026-11-16) -------------------------
CHANNEL = {
    "name": "ToolPilot",
    "handle": "@ToolPilotai69",
    "url": "https://www.youtube.com/@ToolPilotai69",
    "channel_id": "UCLGlqsDCLmcqis9pMCikC4Q",
    "niche": "AI Tools & Tutorials — faceless, screen recording + AI voiceover",
    "subscribers": 0,
    "watch_hours": 0,
    "videos": 0,
    "week1": "READY TO RECORD — \"Google's Nano Banana 2 Is Free - But Is "
             "It Good?\" (Boss's OBS recording pending; verdict "
             "[FILL AFTER TEST])",
    "rhythm": "1 long/week (Sat 10 AM ET) + 2 Shorts/week (Wed + Fri 9 AM ET)",
    "track3_question": "OPEN since 2026-11-12 — Track 3 = ToolPilot, or a "
                       "brand-new channel? No decision made.",
}

# The pack's 6 parts (standing, reusable DRAFT artefacts — NOT live posts).
PACK_PARTS = [
    "weekly-plan-template",
    "script-template",
    "caption-pack-template",
    "publish-prep-checklist",
    "performance-report-template",
    "visual-plan-template",
]

PACK_FILES = {
    "weekly-plan-template": "01-weekly-plan-template.md",
    "script-template": "02-script-template.md",
    "caption-pack-template": "03-caption-pack-template.md",
    "publish-prep-checklist": "04-publish-prep-checklist.md",
    "performance-report-template": "05-performance-report-template.md",
    "visual-plan-template": "06-visual-plan-template.md",
}


def publish_state():
    """The publish state: manual, gate word per asset, never automatic."""
    return {
        "mode": PUBLISH_MODE,
        "rule": PUBLISH_RULE,
        "gate_words": {"post": "post it", "upload": "upload it"},
        "auto_publish": False,
        "auto_schedule": False,
    }


def upload_state():
    """The upload state: OFF by default, three requirements to turn on."""
    return {
        "stage": UPLOAD_STAGE,
        "rule": UPLOAD_RULE,
        "requires": ["Boss's 'upload it'", "YOUTUBE_UPLOAD_ENABLED=1",
                     "Boss's own YouTube credential (OAuth)"],
        "upload_script_runs": False,
    }


def gate_word_for(task_type):
    """The gate word for a task type, or None for an unknown type."""
    if not isinstance(task_type, str):
        return None
    return GATE_WORDS.get(task_type.strip())


def caption_rules():
    """The caption rules (a copy — callers cannot mutate the module's)."""
    rules = dict(CAPTION_RULES)
    rules["hashtags"] = {k: tuple(v) for k, v in CAPTION_RULES["hashtags"].items()}
    return rules


def pipeline_status():
    """The 13 pipeline stages + the honest REAL/MOCK/BLOCKED count."""
    stages = [dict(s) for s in PIPELINE_STAGES]
    counts = {"real": 0, "mock": 0, "blocked": 0}
    for s in stages:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    return {"stages": stages, "counts": counts, "total": len(stages)}


def channel_status():
    """The channel state (a copy — callers cannot mutate the module's)."""
    return dict(CHANNEL)


def pack_inventory(pack_dir):
    """The DRAFT pack inventory: each part present (real file) or missing.

    pack_dir is the pack/ directory. Missing/unreadable dir -> all missing.
    """
    parts = []
    for part in PACK_PARTS:
        filename = PACK_FILES[part]
        path = os.path.join(pack_dir, filename) if pack_dir else filename
        try:
            present = os.path.isfile(path)
        except OSError:
            present = False
        parts.append({"part": part, "file": filename, "present": present})
    present = sum(1 for p in parts if p["present"])
    return {
        "parts": parts,
        "present": present,
        "total": len(parts),
        "status": "DRAFT",
        "note": "Standing DRAFT artefacts (templates + rules) — NOT live "
                "posts. Live weekly posts live outside the repo and are "
                "published only by Boss on his gate word.",
    }


def content_definition():
    """The publish gate, defined: rule + current state (manual, upload OFF)."""
    pipe = pipeline_status()
    return {
        "publish": publish_state(),
        "upload": upload_state(),
        "pipeline": {"total": pipe["total"], "counts": pipe["counts"]},
        "channel": {"name": CHANNEL["name"], "handle": CHANNEL["handle"],
                    "videos": CHANNEL["videos"],
                    "subscribers": CHANNEL["subscribers"],
                    "week1": CHANNEL["week1"],
                    "track3_question": CHANNEL["track3_question"]},
        "pack": {"parts": PACK_PARTS, "status": "DRAFT"},
        "source": "03-Content-Creation-Department/toolpilot-status.md",
    }


def next_steps():
    """The exact remaining steps (all need Boss — nothing here acts)."""
    return [
        "1. Boss corrects VOICE.md (DRAFT) — no script is final until then.",
        "2. Boss records Week 1 (OBS recording, Nano Banana 2's 5 tests) — "
        "the verdict is filled in only after seeing the real test.",
        "3. Boss answers the Track 3 question (ToolPilot or a brand-new "
        "channel?) — open since 2026-11-12.",
        "4. Boss posts/uploads himself, one asset at a time, on 'post it' / "
        "'upload it' — publishing stays manual until he approves otherwise.",
        "5. Boss pastes real platform numbers for the performance report — "
        "numbers are never estimated or invented.",
    ]


def read_toolpilot_status(status_path):
    """Fail-closed read of toolpilot-status.md: nothing is published until
    the file itself says otherwise. Missing/unreadable/no Videos line ->
    UNKNOWN, treated as 0 videos (nothing published)."""
    try:
        with open(status_path, "r", encoding="utf-8") as f:
            text = f.read()
    except (FileNotFoundError, OSError):
        return {"videos": 0, "status": "UNKNOWN", "source": status_path,
                "note": "toolpilot-status.md could not be read — fail-closed: "
                        "treated as 0 videos (nothing published)."}
    for line in text.splitlines():
        # Bullet or bold prefix ("- Videos:" / "**Videos:**") is stripped
        # before matching — the file is a Markdown list, not bare text.
        stripped = line.strip().lstrip("-* ").strip()
        if stripped.startswith("Videos:"):
            value = stripped[len("Videos:"):].strip().lstrip("*").strip()
            if value.startswith("0"):
                return {"videos": 0, "status": "NOTHING PUBLISHED",
                        "source": status_path,
                        "note": "toolpilot-status.md says Videos: 0 — "
                                "no video published yet."}
            return {"videos": value, "status": "CHECK",
                    "source": status_path,
                    "note": "toolpilot-status.md no longer says Videos: 0 — "
                            "verify against the real channel before trusting it."}
    return {"videos": 0, "status": "UNKNOWN", "source": status_path,
            "note": "No Videos line found in toolpilot-status.md — "
                    "fail-closed: treated as 0 videos."}


if __name__ == "__main__":
    print("Content publish gate (F8):", publish_state()["mode"])
    print("Upload stage:", upload_state()["stage"])
    print("Pipeline:", pipeline_status()["counts"])
    print("Channel:", CHANNEL["handle"], "- videos:", CHANNEL["videos"])
    print("Rule:", PUBLISH_RULE)
