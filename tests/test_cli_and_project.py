"""Tests for copy, apply/restore, install-hook, CLI exit codes, and MCP tool."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from abstractify.cli import main
from abstractify.hooks import HOOK_COMMAND, install_claude_hook, install_cursor_hook
from abstractify.mcp_server import abstractify_code
from abstractify.project import apply_project, copy_project, restore_project


def test_copy_skips_ignored_dirs_and_copies_non_py(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    (proj / ".git").mkdir(parents=True)
    (proj / ".git" / "config").write_text("gitdata", encoding="utf-8")
    (proj / ".venv").mkdir()
    (proj / ".venv" / "skip.py").write_text("x = 1\n", encoding="utf-8")
    (proj / "__pycache__").mkdir()
    (proj / "__pycache__" / "a.pyc").write_bytes(b"\x00\x01")
    (proj / "README.txt").write_text("hello\n", encoding="utf-8")
    (proj / "app.py").write_text("def greet(user):\n    return user\n", encoding="utf-8")

    out = proj / ".abstract"
    mapping = copy_project([proj], out_dir=out)

    assert "greet" in mapping
    assert (out / "README.txt").read_text(encoding="utf-8") == "hello\n"
    assert "greet" not in (out / "app.py").read_text(encoding="utf-8")
    # Original untouched.
    assert "def greet(" in (proj / "app.py").read_text(encoding="utf-8")
    # Ignored dirs not copied.
    assert not (out / ".git").exists()
    assert not (out / ".venv").exists()
    assert not (out / "__pycache__").exists()
    assert not (out / ".abstract").exists()


def test_apply_and_restore_byte_identical(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    f1 = proj / "mod.py"
    raw = b"def add_nums(first, second):\r\n    return first + second\r\n"
    f1.write_bytes(raw)
    map_file = tmp_path / ".abstractify-map.json"

    apply_project([proj], map_file=map_file)
    assert map_file.exists()
    assert b"add_nums" not in f1.read_bytes()

    # Refuses second apply without restore.
    with pytest.raises(Exception, match="already exists"):
        apply_project([proj], map_file=map_file)

    restored = restore_project(map_file=map_file)
    assert len(restored) == 1
    assert not map_file.exists()
    assert f1.read_bytes() == raw


def test_install_hook_claude_merges_and_is_idempotent(tmp_path: Path) -> None:
    settings = tmp_path / ".claude" / "settings.json"
    settings.parent.mkdir(parents=True)
    existing = {
        "permissions": {"allow": ["Read"]},
        "hooks": {
            "Notification": [{"matcher": "", "hooks": [{"type": "command", "command": "echo hi"}]}],
        },
    }
    settings.write_text(json.dumps(existing), encoding="utf-8")

    install_claude_hook(tmp_path)
    install_claude_hook(tmp_path)

    data = json.loads(settings.read_text(encoding="utf-8"))
    assert data["permissions"] == {"allow": ["Read"]}
    assert len(data["hooks"]["Notification"]) == 1
    assert len(data["hooks"]["PostToolUse"]) == 1
    entry = data["hooks"]["PostToolUse"][0]
    assert entry["matcher"] == "Edit|Write"
    assert entry["hooks"][0]["command"] == HOOK_COMMAND


def test_install_hook_cursor_merges_and_is_idempotent(tmp_path: Path) -> None:
    hooks_file = tmp_path / ".cursor" / "hooks.json"
    hooks_file.parent.mkdir(parents=True)
    existing = {
        "version": 1,
        "hooks": {
            "afterFileEdit": [{"command": "./existing.sh"}],
            "stop": [{"command": "./stop.sh"}],
        },
    }
    hooks_file.write_text(json.dumps(existing), encoding="utf-8")

    install_cursor_hook(tmp_path)
    install_cursor_hook(tmp_path)

    data = json.loads(hooks_file.read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert data["hooks"]["stop"] == [{"command": "./stop.sh"}]
    assert data["hooks"]["afterFileEdit"] == [
        {"command": "./existing.sh"},
        {"command": HOOK_COMMAND},
    ]


def test_cli_exit_codes(tmp_path: Path) -> None:
    src = tmp_path / "ok.py"
    src.write_text("value = 1\n", encoding="utf-8")
    out = tmp_path / "out"

    assert main(["copy", str(src), "-o", str(out)]) == 0
    assert main(["copy", str(src), "-o", str(out), "--seed", "bad"]) == 2
    assert main(["copy", str(tmp_path / "missing.py"), "-o", str(out)]) == 1
    assert main(["restore", "--map-file", str(tmp_path / "none.json")]) == 1


def test_mcp_tool_abstractify_code() -> None:
    src = "def multiply(left, right):\n    return left * right\n"
    out = abstractify_code(src, seed="cafebabe")
    assert "multiply" not in out
    assert "_cafebabe" in out
