"""Install post-edit hooks for Claude Code and Cursor."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .hasher import AbstractifyError

HOOK_COMMAND = "abstractify copy . -o .abstract"

CLAUDE_HOOK_ENTRY: dict[str, Any] = {
    "matcher": "Edit|Write",
    "hooks": [
        {
            "type": "command",
            "command": HOOK_COMMAND,
        }
    ],
}

CURSOR_HOOK_ENTRY: dict[str, Any] = {
    "command": HOOK_COMMAND,
}


def _load_json_object(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AbstractifyError(f"failed to read JSON config {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise AbstractifyError(f"expected a JSON object in {path}")
    return data


def _write_json_object(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def install_claude_hook(project_dir: Path) -> Path:
    """Merge the PostToolUse hook into <project_dir>/.claude/settings.json."""
    target = project_dir / ".claude" / "settings.json"
    data = _load_json_object(target)
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise AbstractifyError(f"expected 'hooks' to be an object in {target}")
    post_list = hooks.setdefault("PostToolUse", [])
    if not isinstance(post_list, list):
        raise AbstractifyError(f"expected 'hooks.PostToolUse' to be a list in {target}")

    already = any(
        isinstance(entry, dict)
        and entry.get("matcher") == CLAUDE_HOOK_ENTRY["matcher"]
        and any(
            isinstance(h, dict) and h.get("command") == HOOK_COMMAND
            for h in (entry.get("hooks") or [])
        )
        for entry in post_list
    )
    if not already:
        post_list.append(CLAUDE_HOOK_ENTRY)

    _write_json_object(target, data)
    return target


def install_cursor_hook(project_dir: Path) -> Path:
    """Merge the afterFileEdit hook into <project_dir>/.cursor/hooks.json."""
    target = project_dir / ".cursor" / "hooks.json"
    data = _load_json_object(target)
    data.setdefault("version", 1)
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise AbstractifyError(f"expected 'hooks' to be an object in {target}")
    after_list = hooks.setdefault("afterFileEdit", [])
    if not isinstance(after_list, list):
        raise AbstractifyError(f"expected 'hooks.afterFileEdit' to be a list in {target}")

    already = any(isinstance(entry, dict) and entry.get("command") == HOOK_COMMAND for entry in after_list)
    if not already:
        after_list.append(CURSOR_HOOK_ENTRY)

    _write_json_object(target, data)
    return target
