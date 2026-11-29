"""F8 tests — Content workers: publish gate (manual / upload OFF) +
the DRAFT content pack, 6/6 (FOUNDER OS F8, 2026-11-28).

All tests use temp stores / temp files only (conftest rules): no
real store/, no real logs/, no network, no live LLM calls, no
send/publish/spend/delete. $0 everywhere.

One test pins the LIVE state (test_real_toolpilot_status_is_zero_videos):
ToolPilot has 0 videos today. When Boss publishes a video, that
test must be updated to the new state — it is a state pin, not a
forever-truth.
"""

import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPT_DIR = REPO_ROOT / "03-Content-Creation-Department"
sys.path.insert(0, str(DEPT_DIR))

import content  # noqa: E402
import content_qa  # noqa: E402
import chief_of_staff_content as chief  # noqa: E402


def _load_agent(rel_path, module_name):
    spec = importlib.util.spec_from_file_location(
        module_name, os.path.join(str(DEPT_DIR), rel_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tmp_paths(tmp_path):
    return (str(tmp_path / "tasks.json"),
            str(tmp_path / "approvals.json"))


PACK_DIR = DEPT_DIR / "pack"


@pytest.fixture(scope="module", autouse=True)
def _release_content_src_package():
    """Evict the Content `src` package after this module's tests.

    The Content Chief imports the vendored `src.creator_workers`
    package (03-.../engine/workers/src); the Agency Chief imports
    `src.contracts` (01-.../engine/workers/src) — two different
    top-level packages both named `src`. Whichever is imported
    first wins sys.modules['src'] (the section agents already
    handle this at call time — see _load_worker). Without this
    teardown the Agency Chief's later `from src.contracts...`
    fails with ModuleNotFoundError when the Content Chief was
    imported first (proven: test_scenarios TestScenarioC failed
    in the full suite but passed alone, and failed again when run
    right after this file). The teardown runs after the last test
    in this module, so this file's own tests are unaffected; the
    Content Chief keeps working because it holds direct references
    to the worker classes it imported. It also removes the two
    Content-only sys.path entries, restoring the pre-F8 state for
    the tests that run after this file.
    """
    yield
    for name in [n for n in list(sys.modules)
                 if n == "src" or n.startswith("src.")]:
        del sys.modules[name]
    workers_dir = os.path.normpath(
        os.path.join(str(DEPT_DIR), "engine", "workers"))
    dept_dir = os.path.normpath(str(DEPT_DIR))
    sys.path[:] = [p for p in sys.path
                   if os.path.normpath(p) not in (workers_dir, dept_dir)]


PACK_PART_FILES = {
    "weekly-plan-template": "01-weekly-plan-template.md",
    "script-template": "02-script-template.md",
    "caption-pack-template": "03-caption-pack-template.md",
    "publish-prep-checklist": "04-publish-prep-checklist.md",
    "performance-report-template": "05-performance-report-template.md",
    "visual-plan-template": "06-visual-plan-template.md",
}
BOOKING_LINK = "https://calendar.app.google/WLoxBfnLGTdjK3LB8"


# ---------------------------------------------------------------- gate table

class TestContentGateTable:
    def test_publish_is_manual_never_auto(self):
        pub = content.publish_state()
        assert pub["mode"] == "manual"
        assert pub["auto_publish"] is False
        assert pub["auto_schedule"] is False
        assert pub["gate_words"]["post"] == "post it"
        assert pub["gate_words"]["upload"] == "upload it"

    def test_upload_is_off_triple_gated(self):
        up = content.upload_state()
        assert up["stage"] == "OFF"
        assert up["requires"] == [
            "Boss's 'upload it'", "YOUTUBE_UPLOAD_ENABLED=1",
            "Boss's own YouTube credential (OAuth)"]
        assert up["upload_script_runs"] is False

    def test_caption_rules_match_platform_policy(self):
        rules = content.caption_rules()
        assert rules["hashtags"]["instagram"] == (5, 8)
        assert rules["hashtags"]["linkedin"] == (3, 3)
        assert rules["hashtags"]["facebook"] == (0, 2)
        assert rules["hook"] == "first line is the hook"
        assert rules["booking_link"] == BOOKING_LINK

    def test_pipeline_is_zero_real_ten_mock_three_blocked(self):
        pipe = content.pipeline_status()
        assert pipe["counts"] == {"real": 0, "mock": 10, "blocked": 3}
        assert len(pipe["stages"]) == 13
        assert content.CHANNEL["videos"] == 0
        assert content.CHANNEL["handle"] == "@ToolPilotai69"


# ---------------------------------------------------------------- rule

class TestContentRule:
    def test_rule_needs_boss_gate_word_and_never_auto(self):
        assert "Boss posts" in content.PUBLISH_RULE
        assert "never publishes" in content.PUBLISH_RULE

    def test_definition_is_manual_off_and_pack_draft(self):
        d = content.content_definition()
        assert d["publish"]["mode"] == "manual"
        assert d["upload"]["stage"] == "OFF"
        assert d["pack"]["status"] == "DRAFT"
        assert d["pack"]["parts"] == content.PACK_PARTS
        assert d["channel"]["videos"] == 0

    def test_next_steps_are_boss_steps_only(self):
        steps = content.next_steps()
        assert len(steps) == 5
        assert steps[0].startswith("1. Boss corrects")
        assert "Boss posts" in " ".join(steps)


# ---------------------------------------------------------------- fail-closed

class TestContentFailClosed:
    def test_missing_status_file_is_zero_videos(self, tmp_path):
        missing = str(tmp_path / "toolpilot-status.md")
        st = content.read_toolpilot_status(missing)
        assert st["videos"] == 0
        assert st["status"] == "UNKNOWN"

    def test_no_videos_line_is_zero_videos(self, tmp_path):
        p = tmp_path / "toolpilot-status.md"
        p.write_text("# ToolPilot\n\nNo Videos line here.\n", encoding="utf-8")
        st = content.read_toolpilot_status(str(p))
        assert st["videos"] == 0

    def test_zero_videos_line_is_nothing_published(self, tmp_path):
        # Positive control: the success path really runs — a Videos: 0
        # line is read as NOTHING PUBLISHED (this is how today's state
        # is recorded; a future video changes the line, not the reader).
        p = tmp_path / "toolpilot-status.md"
        p.write_text("Videos: **0** — no video yet.\n", encoding="utf-8")
        st = content.read_toolpilot_status(str(p))
        assert st["videos"] == 0
        assert st["status"] == "NOTHING PUBLISHED"

    def test_real_toolpilot_status_is_zero_videos(self):
        # State pin: ToolPilot has 0 videos today (nothing published).
        # Update this test when Boss publishes a video.
        assert chief.read_content_status()["videos"] == 0
        assert chief.read_content_status()["status"] == "NOTHING PUBLISHED"
        assert content.read_toolpilot_status(
            str(DEPT_DIR / "toolpilot-status.md"))["status"] == "NOTHING PUBLISHED"


# ---------------------------------------------------------------- Chief: pack

class TestChiefPack:
    def test_content_state_draft_ready_pack_6_of_6(self, tmp_path):
        tasks_p, appr_p = _tmp_paths(tmp_path)
        r = chief.handle_task({"type": "content_state", "title": "t"},
                              tasks_path=tasks_p, approvals_path=appr_p)
        out = r["output"]
        assert r["status"] == "draft-ready"
        assert out["publish"]["mode"] == "manual"
        assert out["upload"]["stage"] == "OFF"
        assert out["pack"]["present"] == 6
        assert out["pack"]["status"] == "DRAFT"
        assert out["pack_qa"]["parts_built"] == 6
        assert all(v == "PASS"
                   for v in out["pack_qa"]["per_part"].values())
        assert out["toolpilot"]["status"] == "NOTHING PUBLISHED"
        assert r["draft_only"] is True and r["gate"] == "ok"

    def test_plan_weekly_carries_gate_table_and_pack(self, tmp_path):
        tasks_p, appr_p = _tmp_paths(tmp_path)
        r = chief.handle_task({"type": "plan_weekly", "title": "t"},
                              tasks_path=tasks_p, approvals_path=appr_p)
        assert r["status"] == "draft-ready"
        assert r["content"]["publish"]["mode"] == "manual"
        assert r["content"]["upload"]["stage"] == "OFF"
        assert r["pack"]["present"] == 6

    def test_gated_publish_is_pending_nothing_granted(self, tmp_path):
        tasks_p, appr_p = _tmp_paths(tmp_path)
        r = chief.handle_task(
            {"type": "content_plan", "title": "t",
             "gated_action": "publish"},
            tasks_path=tasks_p, approvals_path=appr_p)
        assert r["status"] == "pending-approval"
        with open(appr_p, encoding="utf-8") as f:
            appr = json.load(f)
        assert all(x["status"] != "approved" for x in appr["records"])

    def test_gated_upload_is_blocked_upload_off(self, tmp_path):
        tasks_p, appr_p = _tmp_paths(tmp_path)
        r = chief.handle_task(
            {"type": "content_plan", "title": "t",
             "gated_action": "upload"},
            tasks_path=tasks_p, approvals_path=appr_p)
        assert r["status"] == "blocked-upload-off"
        assert r["upload_stage"].startswith("OFF")


# ---------------------------------------------------------------- agents

class TestContentAgents:
    def test_caption_writer_draft_ready_posts_nowhere(self, tmp_path):
        cw = _load_agent("sections/publish/agents/caption_writer.py",
                         "test_f8_caption_writer")
        _t, appr_p = _tmp_paths(tmp_path)
        r = cw.CaptionWriterAgent().run(
            {"type": "caption_write", "title": "t"},
            brain=None, approvals_path=appr_p)
        assert r["status"] == "draft-ready"
        assert r["gate"] == "ok"
        assert "posts on no platform" in r["notes"]

    def test_script_writer_draft_ready_voice_draft(self, tmp_path):
        sw = _load_agent("sections/produce/agents/script_writer.py",
                         "test_f8_script_writer")
        _t, appr_p = _tmp_paths(tmp_path)
        r = sw.ScriptWriterAgent().run(
            {"type": "script_write", "title": "t"},
            brain=None, approvals_path=appr_p)
        assert r["status"] == "draft-ready"
        assert "DRAFT" in r["voice_status"]
        assert "VOICE.md" in r["notes"]

    def test_publish_prep_draft_ready_not_ready_to_publish(self, tmp_path):
        pp = _load_agent("sections/publish/agents/publish_prep.py",
                         "test_f8_publish_prep")
        _t, appr_p = _tmp_paths(tmp_path)
        r = pp.PublishPrepAgent().run(
            {"type": "publish_prep", "title": "t"},
            brain=None, approvals_path=appr_p)
        assert r["status"] == "draft-ready"
        assert r["ready_to_publish"] is False
        assert "ready_to_publish=False" in r["notes"]
        assert "OFF" in r["notes"]


# ---------------------------------------------------------------- pack content

class TestPackContent:
    def test_pack_qa_passes_6_of_6_real_files(self):
        qa = content_qa.qa_pack(str(PACK_DIR))
        assert qa["parts_built"] == 6
        assert all(v == "PASS" for v in qa["per_part"].values())
        assert qa["global"] == "PASS"

    def test_weekly_plan_template_five_post_week(self):
        text = (PACK_DIR / "01-weekly-plan-template.md").read_text(
            encoding="utf-8")
        assert "The 5-post week" in text
        assert "Time (Dhaka)" in text

    def test_script_template_hook_first_and_transliteration(self):
        text = (PACK_DIR / "02-script-template.md").read_text(
            encoding="utf-8")
        assert "Hook — in the first 2 seconds" in text
        assert "transliteration under each English line" in text

    def test_caption_template_hashtag_rules_and_booking_link(self):
        text = (PACK_DIR / "03-caption-pack-template.md").read_text(
            encoding="utf-8")
        assert "Instagram 5-8, LinkedIn 3, Facebook 0-2" in text
        assert BOOKING_LINK in text

    def test_publish_prep_checklist_gate_words_and_never_estimate(self):
        text = (PACK_DIR / "04-publish-prep-checklist.md").read_text(
            encoding="utf-8")
        assert '"post it"' in text and '"upload it"' in text
        assert "never estimated" in text.lower()
        assert "pasted by Boss" in text

    def test_talvenor_spelled_correctly_everywhere(self):
        all_pack = ""
        for fname in list(PACK_PART_FILES.values()) + ["README.md"]:
            all_pack += (PACK_DIR / fname).read_text(encoding="utf-8") + "\n"
        variants = sorted(set(re.findall(r"(?i)talven\w*", all_pack)))
        assert variants == ["Talvenor"]
