"""FOUNDER OS Phase 3 batch 2 — Command Center tests (2026-11-27).

Real code under test (stdlib only, temp stores for the server,
read-only for the generated dashboard files — no network beyond
localhost, no live LLM calls, no send/publish/spend/delete/deploy,
$0):

  * scripts/taskboard_server.py — GET /api/approvals and
    POST /api/approvals/decide, both straight through the REAL
    approval gateway (ApprovalCentre). The gateway's own errors
    (wrong gate word, expired, already decided, unknown id) must
    surface as HTTP 400, never 500, never swallowed. Also
    GET /api/tasks (the Task Center live refresh).
  * dashboards/command-center.html — no-fake-data: the page fetches
    only status.json + ceo-report.json, never a store file, and
    contains no hardcoded metric literal (batch 1 + batch 2 sets).
    Module 19 has no edit controls; module 17 has no purchase
    action.
  * dashboards/status.json (generated) — founder_os F2 batch 5,
    roster counts consistent, draft count matches an independent
    recount of the [MOCK DRAFT] marker; batch-2 keys internally
    consistent and cross-checked against their NON-store sources
    (pricing.json, kit-outline.md, the Digital Product README,
    TALVENOR_PERMISSION_MATRIX.md, config.json, reports/ceo/,
    dashboards/health-record.json when present, the voice models
    directory); batch-3 keys (chat, voice_command, personas,
    execution, memory, library, integrations) internally
    consistent and cross-checked against their sources
    (config.json, voice/loop.py, personas.json, the library
    directories, the n8n workflow files). Phase 3 batch 1 keys
    (chief_of_staff, schedules) internally consistent and
    cross-checked against their NON-store sources
    (01-Agency-Department/chief_of_staff_agency.py, the agent
    registry, the departments key, the Phase 0 audit tally for the
    quiet schedules). Phase 3 batch 2 keys (digital_business,
    content_creation) internally consistent and cross-checked
    against their NON-store sources (the kit-outline.md, the kit
    final report 2026-11-12, gate0-status.md, the Phase 9
    migration plan, the Polar verification note, MEMORY.md, the
    PA vet-list CSV + README, the Digital Product README, the
    posts log, the weekly social files, the caption-pack and
    reel-factory skills). The store cross-checks
    (tasks.json, usage_ledger.json, schedules.json, memory.json,
    the execution logs) live in scripts/check_command_center.py
    — this file never reads the real store/ (conftest rule).
  * dashboards/ceo-report.json — byte-identical to the CEO report
    status.json points to.
  * dashboards/dashboard-3d.html — the dated fallback snapshot is
    banner-labelled; detail numbers are live placeholders.
"""
import csv
import glob
import json
import os
import re
import shutil
import sys
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import taskboard_server
from approval_centre import ApprovalCentre
from human_approval_gateway import APPROVAL_TTL_MINUTES

REPO_ROOT = Path(__file__).resolve().parents[1]
DASH = REPO_ROOT / "dashboards"


def _read(path):
    return Path(path).read_text(encoding="utf-8")


def _load_status():
    return json.loads(_read(DASH / "status.json"))


# ---------------------------------------------------------------- server
# FOUNDER OS F10 (H3b) — the fixture stands in for main(): it issues
# a fixed test token, and every decide call below sends it. Without
# the token the server must refuse with 401 (see the new tests).
TEST_TOKEN = "test-token-f10"


@pytest.fixture()
def approvals_server(tmp_path, monkeypatch):
    """Taskboard server on an ephemeral port, TEMP store only.

    The server module reads its paths once at import time, so the
    fixture patches the module attributes (not env vars) — each test
    gets its own temp store, and the real store/ is never touched.
    """
    tmp_appr = tmp_path / "approvals.json"
    tmp_tasks = tmp_path / "tasks.json"
    tmp_status = tmp_path / "status.json"
    tmp_tasks.write_text(json.dumps({"schema": "tasks-v1", "records": []}),
                         encoding="utf-8")
    tmp_status.write_text(json.dumps({"phase": 11}), encoding="utf-8")
    monkeypatch.setattr(taskboard_server, "APPROVALS_PATH", str(tmp_appr))
    monkeypatch.setattr(taskboard_server, "TASKS_PATH", str(tmp_tasks))
    monkeypatch.setattr(taskboard_server, "STATUS_PATH", str(tmp_status))
    monkeypatch.setattr(taskboard_server, "BOARDPAGE_PATH",
                        str(DASH / "taskboard.html"))
    monkeypatch.setattr(taskboard_server, "TASKBOARD_TOKEN", TEST_TOKEN)

    centre = ApprovalCentre(approvals_path=str(tmp_appr))
    rec_send = centre.request_approval("send", "test approval one", "Boss")
    rec_pub = centre.request_approval("publish", "test approval two", "Boss")
    server = ThreadingHTTPServer(("127.0.0.1", 0),
                                 taskboard_server.TaskboardHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    yield base, rec_send, rec_pub
    server.shutdown()
    server.server_close()


def _req(base, method, path, body=None, headers=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, resp.read().decode("utf-8"), dict(resp.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8"), dict(exc.headers)


def test_approvals_list_returns_seeded_pending(approvals_server):
    base, _rec1, _rec2 = approvals_server
    status, body, headers = _req(base, "GET", "/api/approvals")
    assert status == 200
    pending = json.loads(body)["pending"]
    assert len(pending) == 2
    assert all("allowed_gate_words" in r for r in pending)
    assert all("expires_in_minutes" in r for r in pending)
    assert headers.get("Access-Control-Allow-Origin") == \
        "http://localhost:8765"


def test_approve_wrong_gate_word_is_400_and_still_pending(approvals_server):
    base, rec1, _rec2 = approvals_server
    status, _b, _h = _req(base, "POST", "/api/approvals/decide",
                          {"id": rec1["id"], "decision": "approve",
                           "gate_word": "post it"},
                          headers={"X-Taskboard-Token": TEST_TOKEN})
    assert status == 400
    _s, body, _h = _req(base, "GET", "/api/approvals")
    assert any(r["id"] == rec1["id"]
               for r in json.loads(body)["pending"])


def test_approve_right_gate_word_decides(approvals_server):
    base, rec1, _rec2 = approvals_server
    status, body, _h = _req(base, "POST", "/api/approvals/decide",
                            {"id": rec1["id"], "decision": "approve",
                             "gate_word": "send"},
                            headers={"X-Taskboard-Token": TEST_TOKEN})
    assert status == 200
    data = json.loads(body)
    assert data["record"]["status"] == "approved"
    assert len(data["pending"]) == 1
    # Deciding the same id again is a client error, not a crash.
    status, _b, _h = _req(base, "POST", "/api/approvals/decide",
                          {"id": rec1["id"], "decision": "approve",
                           "gate_word": "send"},
                          headers={"X-Taskboard-Token": TEST_TOKEN})
    assert status == 400


def test_reject_needs_no_gate_word(approvals_server):
    base, rec1, rec2 = approvals_server
    status, body, _h = _req(base, "POST", "/api/approvals/decide",
                            {"id": rec2["id"], "decision": "reject"},
                            headers={"X-Taskboard-Token": TEST_TOKEN})
    assert status == 200
    data = json.loads(body)
    assert data["record"]["status"] == "rejected"
    # The other seeded approval is still pending.
    assert [r["id"] for r in data["pending"]] == [rec1["id"]]


def test_decide_unknown_id_is_400_not_500(approvals_server):
    base, _rec1, _rec2 = approvals_server
    status, _b, _h = _req(base, "POST", "/api/approvals/decide",
                          {"id": "no-such-id", "decision": "reject"},
                          headers={"X-Taskboard-Token": TEST_TOKEN})
    assert status == 400


def test_decide_bad_bodies_are_400(approvals_server):
    base, _rec1, rec2 = approvals_server
    for payload in ({"id": rec2["id"], "decision": "maybe"},
                    {"decision": "approve", "gate_word": "send"},
                    {"id": rec2["id"], "decision": "approve"}):
        status, _b, _h = _req(base, "POST", "/api/approvals/decide", payload,
                              headers={"X-Taskboard-Token": TEST_TOKEN})
        assert status == 400


def test_decide_without_token_is_401_and_still_pending(approvals_server):
    # FOUNDER OS F10 (H3b): no token -> 401, decision NOT applied.
    base, rec1, _rec2 = approvals_server
    status, _b, _h = _req(base, "POST", "/api/approvals/decide",
                          {"id": rec1["id"], "decision": "approve",
                           "gate_word": "send"})
    assert status == 401
    status, _b, _h = _req(base, "POST", "/api/approvals/decide",
                          {"id": rec1["id"], "decision": "reject"},
                          headers={"X-Taskboard-Token": "wrong-token"})
    assert status == 401
    _s, body, _h = _req(base, "GET", "/api/approvals")
    assert any(r["id"] == rec1["id"]
               for r in json.loads(body)["pending"])


def test_decide_bad_id_format_is_400(approvals_server):
    # FOUNDER OS F10 (H3c): ids are 12 hex chars; anything else is 400
    # before it reaches the gateway.
    base, _rec1, _rec2 = approvals_server
    for bad_id in ("not-an-id", "ABCDEF123456", "a1b2c3", "a1b2c3d4e5f6g"):
        status, _b, _h = _req(base, "POST", "/api/approvals/decide",
                              {"id": bad_id, "decision": "reject"},
                              headers={"X-Taskboard-Token": TEST_TOKEN})
        assert status == 400


def test_taskboard_host_guard_refuses_non_localhost():
    # FOUNDER OS F10 (H3a): main() refuses to bind a non-localhost host.
    assert taskboard_server.main(["--host", "0.0.0.0", "--port", "0"]) == 2
    assert taskboard_server.main(["--host", "192.168.1.1",
                                  "--port", "0"]) == 2


def test_tasks_api_returns_record_and_cors(approvals_server):
    base, _rec1, _rec2 = approvals_server
    status, body, _h = _req(base, "POST", "/api/tasks",
                            {"title": "pytest probe", "type": "research"})
    assert status == 201
    status, body, headers = _req(base, "GET", "/api/tasks")
    assert status == 200
    records = json.loads(body)["records"]
    assert len(records) == 1
    assert records[0]["title"] == "pytest probe"
    assert records[0]["status"] == "queued"
    assert headers.get("Access-Control-Allow-Origin") == \
        "http://localhost:8765"


# ------------------------------------------------------- generated files
def test_status_founder_os_is_phase3_batch2():
    status = _load_status()
    assert status["founder_os"]["phase"] == "F2"
    assert status["founder_os"]["batch"] == 5
    assert "Phase 3 batch 2" in status["founder_os"]["label"]


def test_status_roster_counts_are_consistent():
    roster = _load_status()["roster"]
    entries = roster["entries"]
    assert roster["total"] == len(entries)
    assert roster["draft"] + roster["coded"] + sum(
        1 for e in entries if e["worker"] == "unknown") == roster["total"]
    assert 0 <= roster["with_activity"] <= roster["total"]
    for e in entries:
        assert os.path.exists(REPO_ROOT / e["skill_file"])
        assert os.path.exists(REPO_ROOT / e["worker_file"])
        assert e["last_skill_load"] == "unknown" or "T" in e["last_skill_load"]


def test_roster_draft_count_matches_independent_recount():
    reg = json.loads(_read(
        REPO_ROOT / "01-Agency-Department" / "agents" / "agent-registry"
        / "registry.json"))
    recount = 0
    for e in reg:
        text = (REPO_ROOT / e["worker_file"]).read_text(
            encoding="utf-8", errors="ignore")[:65536]
        if "MOCK DRAFT" in text:
            recount += 1
    assert recount == _load_status()["roster"]["draft"]


def test_ceo_report_copy_is_byte_identical():
    status = _load_status()
    src = _read(REPO_ROOT / status["ceo_report"]["path"])
    assert _read(DASH / "ceo-report.json") == src


def test_command_center_no_fake_data():
    page = _read(DASH / "command-center.html")
    nostyle = re.sub(r"<style>.*?</style>", "", page, flags=re.S)
    for section in ("m1", "m2", "m3", "m4", "m5", "m6", "m7", "m8",
                    "m9", "m10", "m11", "m12", "m13", "m14", "m15",
                    "m16", "m17", "m18", "m19", "m20", "m21"):
        assert f'id="{section}"' in page
    assert set(re.findall(r'fetch\("([^"]+)"', page)) == \
        {"status.json", "ceo-report.json"}
    assert set(re.findall(r'TASKBOARD \+ "([^"]+)"', page)) == \
        {"/api/tasks", "/api/approvals", "/api/approvals/decide",
         "/api/chat", "/api/events"}
    assert "store/" not in page
    for lit in ("162", "163", "39/100", "374", "$547", "$1,109", "$1,672",
                "$597", "$1,297", "$1,997", "$49", "524", "2.19", "1.85",
                "1.67"):
        assert lit not in nostyle
    assert not re.search(r"(?<![0-9])69(?![0-9])", nostyle)
    assert not re.findall(
        r"(first_mails|paying_clients|pending_count|pa_list|total_usd)"
        r"\s*:\s*\d", page)
    assert "no auto-approve" in page and "Always allow" not in page
    nav = page[page.find('<nav id="sidebar">'):page.find("</nav>")]
    for n in (2, 3, 4, 8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19,
              20, 21):
        assert re.search(
            r'<a[^>]*class="nav-item[^"]*"[^>]*href="#m%d"' % n, nav)
    # Phase 3 batch 2: m8/m9 are live links now — no planned nav
    # entries remain; all 21 modules are live.
    assert nav.count("planned") == 0
    assert {str(n) for n in range(1, 22)} == \
        set(re.findall(r'href="#m(\d+)"', nav))


def test_module_19_read_only_and_module_17_no_purchase():
    page = _read(DASH / "command-center.html")
    m19_start = page.find('id="m19"')
    m19 = page[m19_start:page.find("</section>", m19_start)]
    assert "Read-only" in m19
    for tag in ("<form", "<input", "<button", "<select", "contenteditable"):
        assert tag not in m19
    m17 = page[page.find('id="m17"'):page.find('id="m18"')]
    assert "<button" not in m17


def test_status_task_queue_is_internally_consistent():
    tq = _load_status()["task_queue"]
    records = tq["records"]
    assert tq["total"] == len(records)
    by = tq["by_status"]
    assert by["total"] == len(records)
    assert sum(v for k, v in by.items() if k != "total") == len(records)
    for r in records:
        for key in ("id", "status", "business", "type", "title",
                    "queued_at", "completed_at"):
            assert key in r
    watch = tq["queue_watch"]
    assert watch["name"] == "taskboard-queue-watch"
    assert isinstance(watch["interval_minutes"], int)
    assert isinstance(watch["runs"], int)
    assert tq["drain"]["method"] == "manual CLI"
    assert tq["drain"]["command"] == \
        "python scripts/run_office.py --drain-queue --max 2"
    assert tq["drain"]["runner"] == "none attached"


def _report_generated_at(path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    try:
        val = json.loads(text).get("generated_at")
        if val:
            return val
    except ValueError:
        pass
    m = re.search(r"Generated:\s*(\S+)", text)
    return m.group(1) if m else None


def test_status_reports_match_disk():
    status = _load_status()
    rp = status["reports"]
    ceo_dir = REPO_ROOT / "reports" / "ceo"
    disk_files = sorted(p.name for p in ceo_dir.iterdir())
    assert rp["total"] == len(disk_files) == len(rp["files"])
    assert sorted(f["name"] for f in rp["files"]) == disk_files
    for f in rp["files"]:
        assert (ceo_dir / f["name"]).stat().st_size == f["size_bytes"]
    gen = {name: _report_generated_at(ceo_dir / name)
           for name in disk_files}
    newest = max(gen, key=lambda name: gen.get(name) or "")
    assert rp["latest"]["name"] == newest
    assert rp["latest"]["generated_at"] == gen[newest]
    dt = datetime.fromisoformat(
        gen[newest].replace("Z", "+00:00"))
    assert rp["latest"]["age_days"] == \
        (datetime.now(timezone.utc) - dt).days
    assert rp["performance"] == "none"
    assert rp["leads"] == "none"


def test_status_finance_is_internally_consistent():
    status = _load_status()
    fn = status["finance"]
    led = fn["ledger"]
    assert float(led["total_usd"]) == 0.0
    assert sum(v["records"] for v in led["by_provider"].values()) == \
        led["records"]
    assert sum(v["cost_usd"] for v in led["by_provider"].values()) == \
        float(led["total_usd"])
    assert sum(led["by_kind"].values()) == led["records"]
    assert led["first_at"] <= led["last_at"]
    assert float(led["monthly_total_usd"]) == 0.0
    assert float(led["monthly_cap_usd"]) == 0.0
    pricing = json.loads(_read(REPO_ROOT / "00-CEO-Core" / "pricing.json"))
    assert fn["pricing"] == pricing
    kit_text = _read(REPO_ROOT / "02-Digital-Product-Department"
                     / "kit-outline.md")
    m = re.search(r"\*\*Price:\*\*\s*\$(\d+)\s+one-time\s*\(launch price "
                  r"\$(\d+) for the first 30 buyers", kit_text)
    assert m is not None
    assert fn["gate0"]["kit_price_usd"] == int(m.group(1))
    assert fn["gate0"]["kit_launch_price_usd"] == int(m.group(2))
    readme_dp = _read(REPO_ROOT / "02-Digital-Product-Department"
                      / "README.md")
    assert "1 of 20" in readme_dp and "$1,109" in readme_dp
    assert "UNTESTED" in str(fn["gate0"]["wedge"])
    assert fn["gate0"]["status"] == "NOT PASSED"
    assert fn["gate0"]["kit_sales"] == 0
    assert float(fn["revenue"]["revenue_usd"]) == 0.0
    assert fn["revenue"]["paying_clients"] == 0
    assert fn["revenue"]["paying_clients"] == status["paying_clients"]


def test_status_health_matches_sources():
    status = _load_status()
    hl = status["health"]
    record_path = DASH / "health-record.json"
    if record_path.exists():
        record = json.loads(_read(record_path))
        assert hl["suite"] == record["suite"]
        assert hl["pytest"] == record["pytest"]
    else:
        assert hl["suite"] == "unknown"
        assert hl["pytest"] == "unknown"
    assert hl["python"] == sys.version.split()[0]
    du = shutil.disk_usage(REPO_ROOT)
    assert abs(float(hl["disk"]["free_gb"]) - du.free / (1024 ** 3)) <= 0.5
    assert abs(float(hl["disk"]["total_gb"]) - du.total / (1024 ** 3)) <= 0.5
    voice_root = REPO_ROOT / "00-CEO-Core" / "voice" / "models"
    total_bytes = 0
    for root, _dirs, files in os.walk(REPO_ROOT / "00-CEO-Core" / "voice"):
        for name in files:
            total_bytes += os.path.getsize(os.path.join(root, name))
    assert hl["voice_models"]["total_size_mb"] == \
        round(total_bytes / (1024 ** 2), 1)
    for name in ("piper", "sherpa-bn", "vosk"):
        sub = voice_root / name
        assert hl["voice_models"][name]["present"] == sub.is_dir()
        onnx = sum(1 for p in sub.rglob("*.onnx"))
        assert hl["voice_models"][name]["onnx_files"] == onnx
    cfg = json.loads(_read(REPO_ROOT / "00-CEO-Core" / "config.json"))
    for name, entry in hl["providers"].items():
        assert entry["enabled"] == bool(
            cfg["providers"][name]["enabled"])
    assert hl["check_scripts"] == len(glob.glob(
        str(REPO_ROOT / "scripts" / "check_*.py")))
    assert hl["test_files"] == len(glob.glob(
        str(REPO_ROOT / "tests" / "test_*.py")))
    assert hl["brain"] == cfg["brain"]


def test_status_policy_matches_config_and_matrix():
    status = _load_status()
    pol = status["policy"]
    cfg = json.loads(_read(REPO_ROOT / "00-CEO-Core" / "config.json"))
    assert pol["gate_words"] == cfg["gates"]["words"]
    assert pol["gated_actions"] == cfg["gates"]["gated_actions"]
    assert pol["approval_ttl_minutes"] == APPROVAL_TTL_MINUTES
    assert float(pol["spend_cap_usd"]) == float(cfg["spend_cap_usd"])
    assert pol["brain"] == cfg["brain"]
    assert pol["production_brain"]["mode"] == \
        cfg["production_brain"]["mode"]
    assert pol["production_brain"]["unlocked"] is False
    assert pol["free_only_guard"] is True
    assert pol["email"] == status["email"]
    matrix_text = _read(REPO_ROOT / "TALVENOR_PERMISSION_MATRIX.md")
    pm = pol["permission_matrix"]
    assert pm["text"] == matrix_text
    rows = [ln for ln in matrix_text.splitlines() if ln.startswith("| `")]
    assert pm["agent_rows"] == len(rows)


def test_3d_dashboard_snapshot_labelled_and_placeholders():
    page = _read(DASH / "dashboard-3d.html")
    assert 'id="snapshot-banner"' in page
    assert "Last known snapshot, 2026-11-27" in page
    no_fb = re.sub(r"const FALLBACK = \{.*?\n\};", "", page, flags=re.S)
    no_fb = re.sub(r"<style>.*?</style>", "", no_fb, flags=re.S)
    for lit in ("162", "39/100", "374"):
        assert lit not in no_fb
    for ph in ("{first_mails}", "{pa_list}", "{approvals_pending}",
               "{paying_clients}", "{email}"):
        assert ph in page
    assert 'href="command-center.html"' in page


# ---------------------------------------------------------- batch 3
def test_status_chat_matches_config():
    status = _load_status()
    ch = status["chat"]
    cfg = json.loads(_read(REPO_ROOT / "00-CEO-Core" / "config.json"))
    assert ch["brain"] == cfg["brain"]
    assert ch["brain_chain"] == \
        cfg["development_brain"]["fallback_chain"]
    assert isinstance(ch["assistant"], str) and ch["assistant"]
    assert ch["connected"] is False
    assert ch["transcript"] == "none"
    assert ch["send"]["enabled"] is False
    assert isinstance(ch["send"]["reason"], str)
    assert len(ch["send"]["reason"]) > 20
    assert "Muse chat" in ch["surface"]


def test_status_voice_command_matches_loop():
    status = _load_status()
    vc = status["voice_command"]
    loop_path = REPO_ROOT / "00-CEO-Core" / "voice" / "loop.py"
    assert vc["loop_exists"] is True
    assert loop_path.is_file()
    loop_text = loop_path.read_text(encoding="utf-8")
    assert vc["loop_file"] == "00-CEO-Core/voice/loop.py"
    assert vc["brain"] == "mock"
    assert vc["live_in_browser"] is False
    assert vc["bengali_prompts"] == "regressed"
    for phrase, action in vc["gate_phrases"].items():
        assert phrase in loop_text
        assert action in ("send", "publish")
    # The engines line is the voice detail from status.json itself.
    assert vc["engines"] == status["voice"]["detail"]
    assert "PC-side Python process" in vc["reason"]


def test_status_personas_match_file():
    status = _load_status()
    ps = status["personas"]
    personas_file = json.loads(_read(
        REPO_ROOT / "00-CEO-Core" / "personas.json"))
    assert ps["profiles"] == personas_file["profiles"]
    assert ps["default"] == personas_file["default"] == "mira"
    assert len(ps["profiles"]) == 3
    for p in ps["profiles"]:
        for key in ("id", "name", "role", "description", "source",
                    "memory_box"):
            assert key in p
        assert (REPO_ROOT / p["source"]).is_file()


def test_status_execution_is_internally_consistent():
    status = _load_status()
    ex = status["execution"]
    se = ex["skill_executions"]
    assert se["total_lines"] >= se["parsed"] >= len(se["recent"])
    assert len(se["recent"]) <= 8
    assert se["first_at"] <= se["last_at"]
    for r in se["recent"]:
        for key in ("timestamp", "event", "skill", "result_file",
                    "error"):
            assert key in r
    dc = ex["dev_brain_calls"]
    assert dc["total"] == len(dc["records"])
    for r in dc["records"]:
        for key in ("provider", "model", "status", "total_tokens",
                    "ts"):
            assert key in r
    tq = status["task_queue"]
    assert ex["tasks"]["total"] == tq["total"]
    assert ex["tasks"]["done"] == tq["by_status"].get("done", 0)
    assert ex["bridge"]["name"] == "master-os-3d-bridge"
    assert ex["bridge"]["state"] == "unknown"
    assert ex["stream"] == "none"
    assert "No live stream" in ex["stream_note"]


def test_status_memory_is_structure_only():
    mm = _load_status()["memory"]
    assert mm["store_file"] == "store/memory.json"
    assert mm["entries"] == len(mm["entries_meta"])
    assert len(mm["boxes"]) == 13
    assert sum(mm["per_box"].values()) == mm["entries"]
    for e in mm["entries_meta"]:
        for key in ("area", "slug", "box", "status", "learned_at",
                    "updated_at"):
            assert key in e
    assert mm["verbatim_quotes"] == 3
    # No quote text may leak into the published key.
    blob = json.dumps(mm, ensure_ascii=False)
    assert "Your name is Mira" not in blob
    assert "তুমি এখন থেকে বাংলায় কথা বলবা" not in blob
    assert "post it" not in blob


def test_status_library_matches_disk():
    # F10 (H6) — snapshot-consistency, same rule as check #19:
    # status.json is a snapshot; the disk keeps changing. A .md
    # created after the snapshot is not a defect, and a listed file
    # edited in between is not wrong about its old size.
    status_path = DASH / "status.json"
    lb = _load_status()["library"]
    snapshot_mtime = status_path.stat().st_mtime
    groups = {
        "docs": REPO_ROOT / "docs",
        "top_level": REPO_ROOT,
        "ceo_core": REPO_ROOT / "00-CEO-Core",
        "unified_business_os": REPO_ROOT.parent / "unified-business-os",
    }
    for key, dpath in groups.items():
        listed = lb[key]
        listed_names = {f["name"] for f in listed}
        disk = sorted(p.name for p in dpath.iterdir()
                      if p.name.endswith(".md") and p.is_file()
                      and (p.name in listed_names
                           or p.stat().st_mtime <= snapshot_mtime))
        assert sorted(f["name"] for f in listed) == disk
        for f in listed:
            target = dpath / f["name"]
            if not target.is_file():
                continue
            if target.stat().st_mtime > snapshot_mtime:
                continue  # edited after the snapshot
            assert target.stat().st_size == f["size_bytes"]
            datetime.fromisoformat(f["modified_at"])
    assert lb["ceo_reports"]["total"] == len([
        p for p in (REPO_ROOT / "reports" / "ceo").iterdir()
        if p.stat().st_mtime <= snapshot_mtime])
    assert lb["ceo_reports"]["note"] == \
        "File list in module 15 (Reports Center)."


def test_status_integrations_only_n8n_connected():
    ig = _load_status()["integrations"]
    mcp = ig["n8n_mcp"]
    assert mcp["service"] == "n8n Cloud MCP"
    assert mcp["state"] == "connected"
    assert mcp["tools"] == 75
    assert mcp["workflows"] == 0
    assert mcp["allowed_read_only"] == 41
    assert mcp["write_blocked"] == 34
    assert mcp["verified"] == "2026-11-25"
    assert ig["n8n_adapter"]["state"] == "not connected"
    assert ig["vapi"]["state"] == "unknown"
    assert ig["gmail_calendar"]["state"] == "unknown"
    # No other "connected" anywhere in the integrations tree.
    def _walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "state":
                    yield v
                yield from _walk(v)
        elif isinstance(node, list):
            for item in node:
                yield from _walk(item)
    states = list(_walk(ig))
    assert states.count("connected") == 1
    for w in ig["n8n_workflows"]:
        assert w["status"] == "NOT LIVE"
        assert isinstance(w["nodes"], int) and w["nodes"] > 0


def test_batch3_honesty_in_page():
    page = _read(DASH / "command-center.html")
    m2 = page[page.find('id="m2"'):page.find('id="m3"')]
    # Phase 6 item 3 — the chat is LIVE now (wired to /api/chat);
    # the voice mic stays disabled and personas stay display-only.
    assert "LIVE" in m2 and "not a live chat" not in m2
    assert "no fake replies" in m2
    assert "/api/chat" in page
    m2_input = m2[m2.find('id="chat-input"') - 40:
                  m2.find('id="chat-input"') + 120]
    assert 'id="chat-input"' in m2 and "disabled" not in m2_input
    m3 = page[page.find('id="m3"'):page.find('id="m4"')]
    assert "SHELL" in m3 and "the mic is off" in m3
    assert 'id="voice-mic"' in m3 and "disabled" in m3
    m4 = page[page.find('id="m4"'):page.find('id="m12"')]
    assert "DISPLAY ONLY" in m4
    assert "the underlying brain does not switch" in m4
    for fn in ("renderChat", "renderVoiceCmd", "renderPersonas",
               "renderExecution", "renderMemory", "renderLibrary",
               "renderIntegrations"):
        assert f"function {fn}(" in page
        assert f"{fn}(s);" in page


def test_no_object_object_in_data_files():
    for rel in ("dashboards/status.json", "dashboards/ceo-report.json",
                "dashboards/health-record.json",
                "00-CEO-Core/personas.json"):
        assert "[object Object]" not in _read(REPO_ROOT / rel)


# --------------------------------------------------- Phase 3 batch 1
def _chief_table(text, name):
    m = re.search(r"^" + name + r" = \{(.*?)^\}", text,
                  flags=re.S | re.M)
    assert m is not None, f"{name} not found"
    out = []
    for a, b, c, d in re.findall(
            r'"([\w.-]+)":\s*\(([^,]+),\s*([^,]+),\s*([^)]+)\)',
            m.group(1)):
        def _unq(tok):
            tok = tok.strip()
            if len(tok) >= 2 and tok[0] == '"' and tok[-1] == '"':
                return tok[1:-1]
            return None if tok == "None" else tok
        out.append((_unq(a), _unq(b), _unq(c), _unq(d)))
    return out


def test_phase3_batch1_keys_present():
    status = _load_status()
    assert "chief_of_staff" in status
    assert "schedules" in status
    page = _read(DASH / "command-center.html")
    assert "Phase 3 batch 1" in page


def test_status_chief_of_staff_matches_source():
    status = _load_status()
    cos = status["chief_of_staff"]
    chief_text = _read(REPO_ROOT / "01-Agency-Department"
                       / "chief_of_staff_agency.py")
    assert cos["chief_exists"] is True
    assert cos["chief_file"] == \
        "01-Agency-Department/chief_of_staff_agency.py"
    assert [(r["task_type"], r["worker"], r["division"], r["gate"])
            for r in cos["routing"]] == _chief_table(chief_text, "ROUTING")
    assert [(r["task_type"], r["module_file"], r["worker"], r["gate"])
            for r in cos["section_routing"]] == \
        _chief_table(chief_text, "SECTION_ROUTING")
    assert [(r["dept_id"], r["module_file"], r["worker"], r["gate"])
            for r in cos["department_routing"]] == \
        _chief_table(chief_text, "DEPARTMENT_ROUTING")
    stages = re.search(r"PIPELINE_STAGES = \[(.*?)\]", chief_text,
                       flags=re.S)
    assert cos["pipeline_stages"] == re.findall(r'"([^"]+)"',
                                                stages.group(1))
    # CEO summary is the ceo_report key, not a second copy.
    assert cos["ceo_report_summary"]["period"] == \
        status["ceo_report"]["period"]
    assert cos["ceo_report_summary"]["generated_at"] == \
        status["ceo_report"]["generated_at"]
    # Task totals come from the task_queue key.
    assert status["task_queue"]["total"] >= 0


def test_status_chief_managers_not_in_registry():
    status = _load_status()
    cos = status["chief_of_staff"]
    reg = json.loads(_read(REPO_ROOT / "01-Agency-Department" / "agents"
                           / "agent-registry" / "registry.json"))
    assert len(cos["managers"]) == 8
    dept_by_id = {d["dept_id"]: d for d in cos["department_routing"]}
    for m in cos["managers"]:
        entry = dept_by_id[m["dept_id"]]
        assert m["manager_file"] == \
            "01-Agency-Department/departments/" + entry["module_file"]
        assert (REPO_ROOT / m["manager_file"]).is_file()
        assert m["worker"] == entry["worker"]
        assert m["gate"] == entry["gate"]
        assert m["in_registry"] is False
        assert not any(isinstance(e, dict)
                       and (e.get("role") == m["worker"]
                            or m["worker"] in (e.get("notes") or ""))
                       for e in reg)
        slug = entry["module_file"].split("/")[0]
        dept = status["departments"][slug]
        assert m["department"] == dept["label"]
        assert m["workflow_present"] == dept["workflow_present"]
        assert m["report_compiles"] == dept["report_compiles"]
        assert m["last_execution"] == dept["last_execution"]


def test_status_schedules_is_display_only():
    sc = _load_status()["schedules"]
    assert sc["next_run"] == "unknown"
    assert sc["bridge"]["name"] == "master-os-3d-bridge"
    assert sc["bridge"]["state"] == "unknown"
    assert sc["quiet_schedules"]["checks"] == 16
    assert sc["quiet_schedules"]["passed"] == 16
    assert sc["quiet_schedules"]["verified"] == "2026-11-27"
    assert sc["runner"]["attached"] is False
    audit0 = _read(REPO_ROOT.parent / "unified-business-os"
                   / "audit-phase0-2026-11-24.md")
    assert "quiet_schedules 16/16" in audit0
    for s in sc["schedules"]:
        assert s["status"] == "paused"
        assert s["running"] is False
        assert isinstance(s["interval_minutes"], int) \
            and s["interval_minutes"] > 0
    assert "never creates, edits, or runs a schedule" in sc["note"]
    assert "paused, no runner is attached" in sc["next_run_note"]


def test_phase3_batch1_honesty_in_page():
    page = _read(DASH / "command-center.html")
    for n in (20, 21):
        assert f'id="m{n}"' in page
    nav = page[page.find('<nav id="sidebar">'):page.find('</nav>')]
    for n in (20, 21):
        assert re.search(r'<a[^>]*class="nav-item[^"]*"[^>]*href="#m%d"'
                         % n, nav)
    m20 = page[page.find('id="m20"'):page.find('id="m21"')]
    assert "DISPLAY ONLY" in m20
    assert "does not route anything itself" in m20
    m21_start = page.find('id="m21"')
    m21 = page[m21_start:page.find('</section>', m21_start)]
    assert "DISPLAY ONLY" in m21
    assert "never creates, edits, or runs a schedule" in m21
    for section in (m20, m21):
        for tag in ("<form", "<input", "<button", "<select",
                    "contenteditable"):
            assert tag not in section
    for fn in ("renderChiefOfStaff", "renderSchedules"):
        assert f"function {fn}(" in page
        assert f"{fn}(s);" in page


def test_phase3_batch2_keys_present():
    status = _load_status()
    assert "digital_business" in status
    assert "content_creation" in status
    page = _read(DASH / "command-center.html")
    assert "Phase 3 batch 2" in page
    for n in range(1, 22):
        assert f'id="m{n}"' in page
    nav = page[page.find('<nav id="sidebar">'):page.find('</nav>')]
    assert nav.count("planned") == 0
    assert {str(n) for n in range(1, 22)} == \
        set(re.findall(r'href="#m(\d+)"', nav))


def test_status_digital_business_kit_and_gate0():
    status = _load_status()
    db = status["digital_business"]
    kit = db["kit"]
    ws = REPO_ROOT.parent
    outline = _read(REPO_ROOT / "02-Digital-Product-Department"
                    / "kit-outline.md")
    price_m = re.search(
        r"\*\*Price:\*\*\s*\$(\d+)\s+one-time\s*\(launch price "
        r"\$(\d+) for the first 30 buyers", outline)
    assert kit["price_usd"] == int(price_m.group(1))
    assert kit["launch_price_usd"] == int(price_m.group(2))
    assert kit["launch_buyers"] == 30
    assert kit["parts_total"] == 6
    assert kit["parts_built"] == 0
    assert kit["sales"] == 0
    assert [p.strip() for p in
            re.findall(r"^### \d+\. ([^(]+) \(", outline,
                       flags=re.M)] == kit["parts"]
    report = _read(ws / "research_notes"
                   / "digital-product-final-20261112" / "report.md")
    score_m = re.search(r"Score (\d+)/100", report)
    assert kit["score"] == int(score_m.group(1))
    assert kit["score_out_of"] == 100
    assert "none built yet" in outline
    gate0 = _read(REPO_ROOT / "02-Digital-Product-Department"
                  / "gate0-status.md")
    assert db["gate0"]["status"] == "NOT PASSED"
    assert "NOT PASSED" in gate0
    closure = _read(ws / "unified-business-os"
                    / "phase9-migration-plan-2026-11-25.md")
    closure_m = re.search(
        r"Lemon Squeezy closed new store sign-ups on "
        r"\*\*(\d{4}-\d{2}-\d{2})\*\* and will stop processing "
        r"payments on \*\*(\d{4}-\d{2}-\d{2})\*\*", closure)
    rails = {r["rail"]: r for r in db["rails"]}
    assert rails["Lemon Squeezy"]["state"] == "DEAD"
    assert closure_m.group(1) in rails["Lemon Squeezy"]["detail"]
    assert closure_m.group(2) in rails["Lemon Squeezy"]["detail"]
    polar = db["polar"]
    note = _read(ws / "research_notes"
                 / "digital-product-final-20261112" / "notes"
                 / "own-verifications-20261112.md")
    fee_m = re.search(r"Fees: Starter \*\*(\d+)% \+ 50¢, "
                      r"\+([\d.]+)% non-US cards\*\*", note)
    assert polar["fee_percent"] == int(fee_m.group(1))
    assert polar["fee_fixed_usd"] == 0.50
    assert polar["non_us_card_surcharge_percent"] == float(
        fee_m.group(2))
    assert polar["review_days_max"] == int(re.search(
        r"account review up to (\d+) days", note).group(1))
    assert "Stripe Connect Express" in polar["payout"]
    memory = _read(Path.home() / "MEMORY.md")
    assert "Boss has not approved Polar yet" in memory
    assert polar["state"] == "VERIFIED — not approved"
    assert polar["decision"].startswith("pending")
    net_m = re.search(r"Polar ~\$([\d.]+)", report)
    assert abs(polar["net_per_sale_usd"]
               - float(net_m.group(1))) < 0.001
    assert abs(polar["net_per_sale_usd"]
               - round(kit["price_usd"]
                       - (kit["price_usd"] * polar["fee_percent"]
                          / 100 + polar["fee_fixed_usd"]), 2)) < 0.001
    assert rails["Etsy"]["state"] == "CLOSED"
    assert rails["Gumroad"]["state"] == "fallback"
    assert "never buys, signs up, or pays out anything" in db["note"]


def test_status_digital_business_pa_list_and_wedge():
    status = _load_status()
    db = status["digital_business"]
    pa = db["pa_list"]
    pa_csv = REPO_ROOT / "02-Digital-Product-Department" / "pa-vet-list" \
        / "pa-vet-clinics.csv"
    with pa_csv.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    body = rows[1:]
    assert pa["total"] == len(body) == 39
    emails = sum(1 for r in body
                 if len(r) > 3 and r[3].strip()
                 and "not publicly" not in r[3].lower())
    assert pa["with_email"] == emails == 8
    assert pa["without_email"] == 31
    pa_readme = _read(REPO_ROOT / "02-Digital-Product-Department"
                      / "pa-vet-list" / "README.md")
    assert pa["goal"] == int(re.search(
        r"\*\*Goal:\*\* (\d+) independent", pa_readme).group(1)) == 100
    assert pa["verified"] == re.search(
        r"(\d+) clinics \((\d{4}-\d{2}-\d{2}), verified\)",
        pa_readme).group(2)
    city_sec = pa_readme.split("## City breakdown (39)", 1)[1]
    cities = [(c.strip(), int(n)) for (c, n) in re.findall(
        r"^\| ([^|]+) \| (\d+) \|$", city_sec, flags=re.M)]
    assert [(c["city"], c["count"]) for c in pa["cities"]] == cities
    assert sum(n for _c, n in cities) == 39
    assert "No clinic has been emailed/called" in pa_readme
    dept = _read(REPO_ROOT / "02-Digital-Product-Department"
                 / "README.md")
    wedge_m = re.search(r"if 1 of (\d+) kit buyers takes the "
                        r"\$([\d,]+)/mo receptionist, "
                        r"~\$([\d,]+)K/mo —\s*UNTESTED", dept)
    wedge = db["wedge"]
    assert wedge["buyers_per"] == int(wedge_m.group(1)) == 20
    assert wedge["receptionist_monthly_usd"] == int(
        wedge_m.group(2).replace(",", "")) == 1109
    assert wedge["projected_monthly_display"] == (
        "~$" + wedge_m.group(3) + "K/mo")
    assert wedge["label"] == "UNTESTED"
    cred_m = re.search(r"Credible: \$(\d+)–\$([\d,]+)/mo in "
                       r"([\d–]+ months)", dept)
    assert db["verdict"]["credible_monthly_usd"] == [
        int(cred_m.group(1)), int(cred_m.group(2).replace(",", ""))]
    assert db["verdict"]["horizon"] == cred_m.group(3)
    assert db["verdict"]["ten_k_from_kit"] == "NO"
    assert "the kit alone will not deliver $10K/mo" in dept
    pain_m = re.search(r"no-show ~(\d+)% \(AAHA\), average visit "
                       r"~\$(\d+) \(AVMA\) — one\s+clinic\s+has "
                       r"\$(\d+)k–\$(\d+)k per year at risk", dept)
    pain = db["pain"]
    assert pain["no_show_rate_percent"] == int(pain_m.group(1))
    assert pain["avg_visit_usd"] == int(pain_m.group(2))
    assert pain["at_risk_usd"] == [int(pain_m.group(3)) * 1000,
                                   int(pain_m.group(4)) * 1000]


def test_status_content_creation_matches_sources():
    status = _load_status()
    cc = status["content_creation"]
    ws = REPO_ROOT.parent
    social = ws / "goals" / "talvenor-weekly-social-media-marketing"
    posts_log = _read(social / "hidden_files" / "posts_log.md")
    assert cc["week"] == "Nov 23–29, 2026"
    assert cc["cadence"]["plan_day"] == "Sunday"
    assert cc["cadence"]["plan_time_dhaka"] == "18:00"
    assert cc["cadence"]["posts_per_week"] == 5
    assert "18:00 (SUNDAY RUN)" in posts_log
    assert len(cc["slots"]) == 5
    by_date = {s["date"]: s for s in cc["slots"]}
    assert by_date["2026-11-23"]["status"] == "missed"
    assert "Monday Nov 23 Reel slot lapsed unbuilt" in posts_log
    tue = by_date["2026-11-24"]
    assert tue["status"] == "posted"
    tue_line = next(ln for ln in posts_log.splitlines()
                    if "122123558319500287" in ln)
    assert "PUBLISHED FB+IG" in tue_line
    assert tue["fb_id"] == "122123558319500287"
    assert tue["ig_id"] == "18074997419781894"
    assert tue["fb_link"].startswith(
        "https://facebook.com/61595008624350/posts/")
    assert tue["ig_link"].startswith("https://www.instagram.com/p/")
    wed = by_date["2026-11-25"]
    assert wed["status"] == "ready"
    assert wed["slides"] == 7
    thu = by_date["2026-11-26"]
    assert thu["status"] == "scheduled"
    thu_line = next(ln for ln in posts_log.splitlines()
                    if "122123600955500287" in ln)
    assert "SCHEDULED FB + IG" in thu_line
    assert thu["fb_id"] == "122123600955500287"
    assert thu["ig_id"] == "18056498570812800"
    fri = by_date["2026-11-27"]
    assert fri["status"] == "ready"
    assert fri["booking_link_present"] is True
    assert cc["counts"] == {"posted": 1, "scheduled": 1, "ready": 2,
                            "missed": 1, "total": 5}
    files = social / "files"
    for name in ("monday-2026-11-23-reel-missed-call.md",
                 "wednesday-2026-11-25-carousel-missed-call-followup.md",
                 "linkedin-fri-2026-11-27-missed-call-founder.md"):
        assert (files / name).is_file()
    fri_text = _read(files
                     / "linkedin-fri-2026-11-27-missed-call-founder.md")
    assert "https://calendar.app.google/WLoxBfnLGTdjK3LB8" in fri_text
    cap_skill = _read(ws / "custom-skills" / "local-caption-pack"
                      / "SKILL.md")
    cap = cc["caption_pack"]
    assert cap["instagram"]["hashtags_min"] == 5
    assert cap["instagram"]["hashtags_max"] == 8
    assert "5 to 8 hashtags" in cap_skill
    assert cap["facebook"]["hashtags_min"] == 0
    assert cap["facebook"]["hashtags_max"] == 2
    assert "0 to 2 hashtags" in cap_skill
    assert cap["linkedin"]["hashtags_min"] == 3
    assert cap["linkedin"]["hashtags_max"] == 3
    assert "3 hashtags" in cap_skill
    assert cap["instagram"]["cta"] in cap_skill
    assert cap["facebook"]["cta"] in cap_skill
    assert cap["linkedin"]["cta"] in cap_skill
    assert cap["booking_link"] in cap_skill
    assert "book a 15-minute demo call followed by a colon and " \
        "no URL" in cap_skill
    reel_skill = _read(ws / "custom-skills" / "local-reel-factory"
                       / "SKILL.md")
    reel = cc["reel_factory"]
    assert reel["format"] == "9:16 vertical"
    assert "9:16" in reel_skill
    assert "real footage" in reel_skill.lower()
    assert "karaoke" in reel_skill.lower()
    assert "1080x1920" in reel_skill
    assert "exact-logo end card" in reel_skill.lower()
    assert "never posts, schedules, or sends anything" in cc["note"]
    assert "post it" in cc["publish_rule"]


def test_phase3_batch2_honesty_in_page():
    page = _read(DASH / "command-center.html")
    for n in (8, 9):
        assert f'id="m{n}"' in page
    nav = page[page.find('<nav id="sidebar">'):page.find('</nav>')]
    for n in (8, 9):
        assert re.search(r'<a[^>]*class="nav-item[^\"]*"[^>]*href="#m%d"'
                         % n, nav)
    m8 = page[page.find('id="m8"'):page.find('id="m9"')]
    assert "DISPLAY ONLY" in m8
    assert "never buys, signs up, or pays out anything" in m8
    m9_start = page.find('id="m9"')
    m9 = page[m9_start:page.find('</section>', m9_start)]
    assert "DISPLAY ONLY" in m9
    assert "never posts, schedules, or sends anything" in m9
    assert "post it" in m9
    for section in (m8, m9):
        for tag in ("<form", "<input", "<button", "<select",
                    "contenteditable"):
            assert tag not in section
    for fn in ("renderDigitalBusiness", "renderContentCreation"):
        assert f"function {fn}(" in page
        assert f"{fn}(s);" in page
