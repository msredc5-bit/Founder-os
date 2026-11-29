#!/usr/bin/env python3
"""check_data_classification.py — FOUNDER OS F4 self-check for Gap 5
(data classification for free-tier models).

The locked rule (free_only_guard.py): free-tier models may train
on their inputs, so only TEST data may ever reach a free-tier
model. This check verifies the rule is enforced in code, not just
in prose:

  1. Config: development_brain.test_data_only is true and
     free_only is true (the declaration the dev brain is built on).
  2. Every entry in development_brain.fallback_chain is free-only
     per free_only_guard.is_free_model.
  3. Adapter construction gate: a development adapter without an
     explicit data_class="test" refuses to exist (ValueError); a
     "private" label is refused too.
  4. complete() gate: a development adapter with a stub provider
     answers a "test" call, and refuses a "private" call with
     DataClassificationError BEFORE the provider is contacted
     (the stub's call count stays 0); the refusal is logged as
     "blocked_data_class".
  5. No direct provider construction outside the allowed files:
     provider classes may only be instantiated in live_brain.py
     (the gated adapter), brain.py (the factory), scripts/
     setup_brain.py (the key probe), check scripts, and tests.
     Every other .py file that instantiates a provider would
     bypass the classification gate.
  6. Call-log scan: logs/dev_brain_calls.jsonl must contain no
     record whose data_class is explicitly not "test". Records
     written before F4 carry no label (data_class null) — they are
     counted and reported as pre-label history, not failures.
  7. brain.py's development construction declares test data:
     _development_brain passes data_class="test" and refuses a
     config whose test_data_only is not true.

Stdlib only. Run: python3 scripts/check_data_classification.py
"""

import json
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CEO_CORE_DIR = os.path.join(BASE, "00-CEO-Core")
CONFIG_PATH = os.path.join(CEO_CORE_DIR, "config.json")
BRAIN_PY = os.path.join(CEO_CORE_DIR, "brain.py")
LIVE_BRAIN_PY = os.path.join(CEO_CORE_DIR, "live_brain.py")
DEV_BRAIN_LOG = os.path.join(BASE, "logs", "dev_brain_calls.jsonl")

sys.path.insert(0, CEO_CORE_DIR)

CHECKS = []

# Provider classes whose direct instantiation must funnel through
# the gated adapter (live_brain.py) or the factory (brain.py).
# (Matched by AST in check 5 — a docstring that merely mentions a
# provider name is not a construction.)

# Files allowed to instantiate a provider directly.
_ALLOWED = (
    os.path.join("00-CEO-Core", "live_brain.py"),
    os.path.join("00-CEO-Core", "brain.py"),
    os.path.join("scripts", "setup_brain.py"),
)


def check(name, ok, detail=""):
    CHECKS.append(ok)
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
    return ok


def _allowed_path(rel):
    if rel in _ALLOWED:
        return True
    parts = rel.split(os.sep)
    return parts[0] in ("scripts", "tests") and (
        rel.startswith("scripts" + os.sep + "check_")
        or parts[0] == "tests")


class _Stub:
    """A fake free-tier provider (name/model resolve as Ollama —
    local, free-only, no key)."""

    name = "ollama-live"
    model = "qwen2.5-coder:1.5b"

    def __init__(self):
        self.calls = 0

    def complete(self, prompt, max_tokens=500):
        self.calls += 1
        return "STUB-REPLY: test only"

    def health(self):
        return {"provider": "ollama", "total_tokens": 1}


class _FakeMock:
    def complete(self, prompt):
        return "[MOCK] draft"

    def health(self):
        return {"provider": "mock"}


def main():
    # 1. Config declares test data only.
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg = json.load(f)
        dev = cfg.get("development_brain") or {}
        check("config development_brain: test_data_only + free_only "
              "true",
              dev.get("test_data_only") is True
              and dev.get("free_only") is True,
              f"test_data_only={dev.get('test_data_only')}, "
              f"free_only={dev.get('free_only')}")
    except Exception as e:  # noqa: BLE001
        check("config development_brain: test_data_only + free_only "
              "true", False, str(e))
        return _finish()

    # 2. Fallback chain is all free-only.
    try:
        import free_only_guard
        chain = dev.get("fallback_chain") or []
        bad = []
        for entry in chain:
            name, _sep, model = str(entry).partition(":")
            if not free_only_guard.is_free_model(name.strip().lower(),
                                                 model.strip()):
                bad.append(entry)
        check("development fallback_chain is all free-only",
              bool(chain) and not bad,
              f"chain={chain}" + (f" bad={bad}" if bad else ""))
    except Exception as e:  # noqa: BLE001
        check("development fallback_chain is all free-only", False, str(e))

    # 3. Adapter construction gate.
    try:
        import live_brain
        ok = True
        try:
            live_brain.LiveBrainAdapter(
                mock_brain=_FakeMock(), live_providers=[_Stub()],
                mode="development")
            ok = False  # no label -> must refuse
        except ValueError:
            pass
        try:
            live_brain.LiveBrainAdapter(
                mock_brain=_FakeMock(), live_providers=[_Stub()],
                mode="development", data_class="private")
            ok = False  # private label -> must refuse
        except ValueError:
            pass
        adapter = live_brain.LiveBrainAdapter(
            mock_brain=_FakeMock(), live_providers=[_Stub()],
            mode="development", data_class="test")
        ok = ok and adapter.data_class == "test"
        check("development adapter requires explicit "
              "data_class='test' at construction", ok, "")
    except Exception as e:  # noqa: BLE001
        check("development adapter requires explicit "
              "data_class='test' at construction", False, str(e))

    # 4. complete() gate: private refused before any provider call.
    try:
        import free_only_guard
        tmp_log = os.path.join(tempfile.mkdtemp(), "calls.jsonl")
        old_log = free_only_guard.LOG_PATH
        free_only_guard.LOG_PATH = tmp_log
        try:
            stub = _Stub()
            adapter = live_brain.LiveBrainAdapter(
                mock_brain=_FakeMock(), live_providers=[stub],
                mode="development", data_class="test")
            text = adapter.complete("test prompt")
            ok = text.startswith("STUB-REPLY") and stub.calls == 1
            try:
                adapter.complete("private prompt",
                                 data_class="private")
                ok = False  # must raise, never reach the provider
            except free_only_guard.DataClassificationError:
                pass
            ok = ok and stub.calls == 1  # still 1 — never called again
            with open(tmp_log, encoding="utf-8") as f:
                logged = [json.loads(line) for line in f if line.strip()]
            blocked = [r for r in logged
                       if r.get("status") == "blocked_data_class"]
            ok = ok and len(blocked) == 1 \
                and blocked[0].get("data_class") == "private"
        finally:
            free_only_guard.LOG_PATH = old_log
        check("complete() refuses private data before any provider "
              "call (stub 0 extra calls; blocked_data_class logged)",
              ok, f"stub.calls={stub.calls}")
    except Exception as e:  # noqa: BLE001
        check("complete() refuses private data before any provider "
              "call (stub 0 extra calls; blocked_data_class logged)",
              False, str(e))

    # 5. No direct provider construction outside allowed files.
    # AST-based (not regex): a docstring that merely MENTIONS a
    # provider name is not a construction. Only real Call nodes
    # to one of the 8 provider classes count.
    try:
        import ast
        hits = []
        skipped = []
        for root, dirs, files in os.walk(BASE):
            dirs[:] = [d for d in dirs
                       if d not in ("__pycache__", ".pytest_cache",
                                    ".git", "backups")]
            for fname in files:
                if not fname.endswith(".py"):
                    continue
                path = os.path.join(root, fname)
                rel = os.path.relpath(path, BASE)
                if _allowed_path(rel):
                    continue
                with open(path, encoding="utf-8",
                          errors="ignore") as f:
                    src = f.read()
                try:
                    tree = ast.parse(src, filename=rel)
                except SyntaxError:
                    skipped.append(rel)
                    continue
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call):
                        continue
                    func = node.func
                    name = ""
                    if isinstance(func, ast.Name):
                        name = func.id
                    elif isinstance(func, ast.Attribute):
                        name = func.attr
                    if name in ("MetaSparkProvider", "GeminiProvider",
                                "OpenAIProvider", "AnthropicProvider",
                                "KimiProvider", "GrokProvider",
                                "OpenRouterProvider", "OllamaProvider"):
                        hits.append(f"{rel}:{node.lineno}")
        check("no direct provider construction outside the gated "
              "adapter / factory / probe / checks / tests",
              not hits,
              ("; ".join(hits) if hits else "clean")
              + (f" (skipped unparsable: {skipped})" if skipped else ""))
    except Exception as e:  # noqa: BLE001
        check("no direct provider construction outside the gated "
              "adapter / factory / probe / checks / tests", False, str(e))

    # 6. Call-log scan: no explicitly non-test data class.
    try:
        bad = []
        unlabeled = 0
        total = 0
        if os.path.exists(DEV_BRAIN_LOG):
            with open(DEV_BRAIN_LOG, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    total += 1
                    dc = rec.get("data_class")
                    if dc is None:
                        unlabeled += 1
                    elif dc != "test":
                        bad.append(
                            f"{rec.get('provider')}/{rec.get('model')}"
                            f" data_class={dc!r}")
        check("dev-brain call log has no explicitly non-test "
              "data_class",
              not bad,
              f"{total} records, {unlabeled} pre-F4 unlabeled, "
              f"bad={bad if bad else 'none'}")
    except Exception as e:  # noqa: BLE001
        check("dev-brain call log has no explicitly non-test "
              "data_class", False, str(e))

    # 7. brain.py dev construction declares test data.
    try:
        with open(BRAIN_PY, encoding="utf-8") as f:
            src = f.read()
        ok = ('data_class="test"' in src
              and 'test_data_only") is not True' in src)
        check("brain.py dev construction declares data_class='test' "
              "and refuses test_data_only != true", ok, "")
    except Exception as e:  # noqa: BLE001
        check("brain.py dev construction declares data_class='test' "
              "and refuses test_data_only != true", False, str(e))

    return _finish()


def _finish():
    total = len(CHECKS)
    passed = sum(1 for c in CHECKS if c)
    print(f"\ncheck_data_classification: {passed}/{total} PASS")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
