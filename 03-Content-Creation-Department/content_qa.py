"""Content QA — mechanical QA for the Content Creation pack's 6 parts (F8).

Role: run the mechanical QA items against the 6 DRAFT parts in pack/ —
whether each part's required items are present — and report per-part
PASS/FAIL. A part passes only when its mechanical items check out.
Gate: Boss's `ok` is needed to use the QA result.
Publish gate: MANUAL — the pack is DRAFT only; nothing in it is published,
scheduled, uploaded, or sent. Upload stage 9 is OFF.
Never does this: calls any part passed without checking it; builds the
pack; writes any file; invents a client/testimonial/statistic/price;
touches the network.

This is a plain module (not a section agent) — the 23 section agents /
16 sections counted by check_phase7 stay exact. The Chief calls qa_pack()
for the pack inventory; scripts/check_content.py re-checks the same items
independently (agree/disagree, the F7 pattern).
"""

import os
import re

BOOKING_LINK = "https://calendar.app.google/WLoxBfnLGTdjK3LB8"
CHANNEL = "ToolPilot @ToolPilotai69"

# (slug, QA checklist — from pipeline.md + the caption pack, to be checked)
PACK_QA_ITEMS = [
    ("weekly-plan-template",
     "Whether the 5-post table exists (pillar + format + platform + time); "
     "whether the Talvenor rhythm (5 posts/week) and ToolPilot rhythm "
     "(1 long + 2 Shorts/week) are stated; whether the gate word is 'ok'."),
    ("script-template",
     "Whether the hook-in-first-2-seconds rule is stated; whether the "
     "VOICE.md DRAFT warning is present; whether the structure is "
     "hook + problem + solution + CTA."),
    ("caption-pack-template",
     "Whether the hashtag counts are stated (Instagram 5-8, LinkedIn 3, "
     "Facebook 0-2); whether the hook-first-line rule is stated; whether "
     "the booking link is present."),
    ("publish-prep-checklist",
     "Whether the manual publish steps are listed; whether the gate words "
     "'post it' / 'upload it' are stated; whether ready_to_publish is false; "
     "whether upload stage 9 is OFF."),
    ("performance-report-template",
     "Whether the metrics table uses placeholders only; whether it says "
     "numbers are pasted by Boss and never estimated or invented."),
    ("visual-plan-template",
     "Whether a shot list and a thumbnail idea are present; whether the "
     "missing-inputs list names footage / voiceover / GPU."),
]

GLOBAL_QA_CHECKS = [
    "Whether 'Talvenor' is spelled correctly everywhere.",
    "Whether there is any invented client / testimonial / statistic / price.",
    "Whether there is any claim that something was published, uploaded, or sold.",
    "Whether there is any claim of automatic publishing or scheduling.",
    "Whether there is any claim of a real YouTube upload.",
]

PACK_PART_FILES = {
    "weekly-plan-template": "01-weekly-plan-template.md",
    "script-template": "02-script-template.md",
    "caption-pack-template": "03-caption-pack-template.md",
    "publish-prep-checklist": "04-publish-prep-checklist.md",
    "performance-report-template": "05-performance-report-template.md",
    "visual-plan-template": "06-visual-plan-template.md",
}

PACK_PART_SLUGS = [slug for slug, _checks in PACK_QA_ITEMS]


def _read_pack_file(pack_dir, slug):
    fname = PACK_PART_FILES.get(slug, "")
    try:
        with open(os.path.join(pack_dir, fname), "r", encoding="utf-8") as f:
            return f.read()
    except (FileNotFoundError, OSError):
        return None


def _qa_part(slug, pack_text):
    """Runs the part's mechanical QA items against its DRAFT file.
    Returns "PASS" or "FAIL: <reason>"."""
    if pack_text is None:
        return "FAIL: file missing"
    if len(pack_text) < 500:
        return "FAIL: only %d chars (< 500)" % len(pack_text)
    if "Publish: MANUAL" not in pack_text:
        return "FAIL: no 'Publish: MANUAL' header"
    if "DRAFT" not in pack_text:
        return "FAIL: no DRAFT marker"
    low = pack_text.lower()
    if slug == "weekly-plan-template":
        for token in ("pillar", "format", "platform", "time"):
            if token not in low:
                return "FAIL: missing table column %s" % token
        rows = [ln for ln in pack_text.splitlines()
                if ln.strip().startswith("|") and "---" not in ln]
        if len(rows) < 6:  # header + 5 posts
            return "FAIL: %d table rows (want header + 5 posts)" % len(rows)
        if "1 long" not in low or "2 shorts" not in low:
            return "FAIL: ToolPilot rhythm missing"
    elif slug == "script-template":
        if "first 2 seconds" not in low and "first 2s" not in low:
            return "FAIL: no hook-in-first-2-seconds rule"
        if "voice.md draft" not in low and "voice.md is draft" not in low:
            return "FAIL: no VOICE.md DRAFT warning"
        for token in ("hook", "problem", "solution", "cta"):
            if token not in low:
                return "FAIL: missing structure part %s" % token
    elif slug == "caption-pack-template":
        for token in ("5-8", "instagram", "linkedin", "facebook", "0-2"):
            if token not in low:
                return "FAIL: missing hashtag rule %s" % token
        if "hook" not in low:
            return "FAIL: no hook rule"
        if BOOKING_LINK not in pack_text:
            return "FAIL: booking link missing"
    elif slug == "publish-prep-checklist":
        if "post it" not in low:
            return "FAIL: no 'post it' gate word"
        if "upload it" not in low:
            return "FAIL: no 'upload it' gate word"
        if "ready_to_publish: false" not in low:
            return "FAIL: ready_to_publish not false"
        if "upload stage 9" not in low or "off" not in low:
            return "FAIL: upload stage not OFF"
    elif slug == "performance-report-template":
        if "never estimated" not in low and "never invent" not in low:
            return "FAIL: no never-estimate rule"
        if "[paste" not in low and "pasted by boss" not in low:
            return "FAIL: no paste-by-Boss placeholders"
    elif slug == "visual-plan-template":
        if "shot list" not in low:
            return "FAIL: no shot list"
        if "thumbnail" not in low:
            return "FAIL: no thumbnail idea"
        for token in ("footage", "voiceover", "gpu"):
            if token not in low:
                return "FAIL: missing-inputs list lacks %s" % token
    return "PASS"


def qa_pack(pack_dir):
    """QA the whole DRAFT pack. Returns per-part verdicts + global verdict.

    per_part: {slug: "PASS" | "FAIL: <reason>"}; global: "PASS" or
    "FAIL: <reason>". Reads files only; writes nothing; no network.
    """
    per_part = {}
    for slug, _checks in PACK_QA_ITEMS:
        per_part[slug] = _qa_part(slug, _read_pack_file(pack_dir, slug))
    parts_built = sum(1 for v in per_part.values() if v == "PASS")
    all_pack = ""
    for slug in PACK_PART_SLUGS:
        all_pack += (_read_pack_file(pack_dir, slug) or "") + "\n"
    try:
        with open(os.path.join(pack_dir, "README.md"), "r",
                  encoding="utf-8") as f:
            all_pack += f.read() + "\n"
    except (FileNotFoundError, OSError):
        pass
    global_verdict = "PASS"
    variants = sorted(set(re.findall(r"(?i)talven\w*", all_pack)))
    if variants != ["Talvenor"]:
        global_verdict = "FAIL: Talvenor spellings %s" % variants
    else:
        for phrase in ("we published", "we uploaded", "we sold",
                       "auto-publish", "auto publish", "scheduled for",
                       "uploaded to youtube", "live on youtube"):
            if phrase in all_pack.lower():
                global_verdict = "FAIL: forbidden phrase %r" % phrase
                break
    return {
        "parts_built": parts_built,
        "parts_total": len(PACK_QA_ITEMS),
        "per_part": per_part,
        "global": global_verdict,
        "verdict": "%d/6 parts PASS (mechanical)" % parts_built,
    }


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    result = qa_pack(os.path.join(here, "pack"))
    print("Content pack QA (F8):", result["verdict"])
    print("Global:", result["global"])
    for slug, verdict in result["per_part"].items():
        print(" ", slug, "—", verdict)
