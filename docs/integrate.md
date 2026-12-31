# Integrating abstractify

This guide covers installing abstractify with `pipx` or `uvx`, choosing a mode and seed, and wiring post-edit hooks in Claude Code and Cursor.

## Install

Install the CLI so hook commands can find `abstractify` on `PATH`:

```bash
pipx install abstractify
```

For one-off runs without installing globally:

```bash
uvx abstractify copy . -o .abstract
```

## Choosing a mode and seed

Use `copy` mode (the default) when a separate reviewer or test agent reads the abstracted tree in `.abstract/` while you and the editing agent keep working on readable files.

Use `apply` and `restore` only when you want the working tree itself rewritten in place:

```bash
abstractify apply src/ --seed deadbeef
abstractify restore
```

Pass `--seed <8 hex chars>` to rotate identifiers between review sessions or repos. The default seed is `a1b2c3d4`. Add `--strip-comments` to also remove comments and docstrings from the abstracted copy.

## Claude Code hook

Claude Code runs `PostToolUse` command hooks configured in `.claude/settings.json` and passes tool input JSON (including `tool_input.file_path`) on stdin. Official docs: <https://docs.claude.com/en/docs/claude-code/hooks-guide>.

Install into a project automatically (merges into an existing `.claude/settings.json`):

```bash
abstractify install-hook --claude --project /path/to/repo
```

Or copy `integrations/claude-code/settings.json` into `.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "abstractify copy . -o .abstract"
          }
        ]
      }
    ]
  }
}
```

## Cursor hook

Cursor runs `afterFileEdit` command hooks configured in `.cursor/hooks.json` (schema version 1). Cursor passes `{"file_path": "...", "edits": [...]}` on stdin. Official docs: <https://cursor.com/docs/hooks>.

Install into a project automatically (merges into an existing `.cursor/hooks.json`):

```bash
abstractify install-hook --cursor --project /path/to/repo
```

Or copy `integrations/cursor/hooks.json` into `.cursor/hooks.json`:

```json
{
  "version": 1,
  "hooks": {
    "afterFileEdit": [
      {
        "command": "abstractify copy . -o .abstract"
      }
    ]
  }
}
```

## MCP server

Install the optional MCP extra:

```bash
pip install 'abstractify[mcp]'
```

Register `abstractify-mcp` as a stdio MCP server in your client. It exposes one tool, `abstractify_code(code, seed="a1b2c3d4", strip_comments=False)`, which returns the rewritten Python source for a single module.
