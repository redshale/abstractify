"""Command-line interface for abstractify."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .hasher import DEFAULT_SEED, AbstractifyError, SeedError
from .hooks import install_claude_hook, install_cursor_hook
from .project import DEFAULT_MAP_FILE, DEFAULT_OUT_DIR, apply_project, copy_project, restore_project


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="abstractify",
        description="Deterministically rename project-defined Python identifiers to opaque hashes.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_copy = sub.add_parser("copy", help="Write an abstracted copy of files or directories.")
    p_copy.add_argument("src", nargs="+", type=Path, help="Source files or directories.")
    p_copy.add_argument(
        "-o", "--output", type=Path, default=DEFAULT_OUT_DIR, help="Output directory (default: .abstract)."
    )
    p_copy.add_argument("--seed", default=DEFAULT_SEED, help=f"8-hex-character seed (default: {DEFAULT_SEED}).")
    p_copy.add_argument("--strip-comments", action="store_true", help="Strip # comments and docstrings.")

    p_apply = sub.add_parser("apply", help="Rewrite Python files in place and save .abstractify-map.json.")
    p_apply.add_argument("src", nargs="+", type=Path, help="Source files or directories.")
    p_apply.add_argument("--seed", default=DEFAULT_SEED, help=f"8-hex-character seed (default: {DEFAULT_SEED}).")
    p_apply.add_argument("--strip-comments", action="store_true", help="Strip # comments and docstrings.")
    p_apply.add_argument(
        "--map-file", type=Path, default=DEFAULT_MAP_FILE, help=f"Reversible map path (default: {DEFAULT_MAP_FILE})."
    )

    p_restore = sub.add_parser("restore", help="Restore files rewritten by apply using .abstractify-map.json.")
    p_restore.add_argument(
        "--map-file", type=Path, default=DEFAULT_MAP_FILE, help=f"Reversible map path (default: {DEFAULT_MAP_FILE})."
    )

    p_hook = sub.add_parser("install-hook", help="Install a post-edit hook that refreshes .abstract/.")
    target_group = p_hook.add_mutually_exclusive_group(required=True)
    target_group.add_argument("--claude", action="store_true", help="Write Claude Code PostToolUse hook.")
    target_group.add_argument("--cursor", action="store_true", help="Write Cursor afterFileEdit hook.")
    p_hook.add_argument("--project", type=Path, default=Path("."), help="Target project directory (default: .).")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "copy":
            mapping = copy_project(args.src, out_dir=args.output, seed=args.seed, strip_comments=args.strip_comments)
            print(f"copied to {args.output} ({len(mapping)} identifiers renamed)")
            return 0

        if args.command == "apply":
            mapping = apply_project(
                args.src, seed=args.seed, strip_comments=args.strip_comments, map_file=args.map_file
            )
            print(f"applied in place ({len(mapping)} identifiers renamed); map saved to {args.map_file}")
            return 0

        if args.command == "restore":
            restored = restore_project(map_file=args.map_file)
            print(f"restored {len(restored)} files")
            return 0

        if args.command == "install-hook":
            if args.claude:
                path = install_claude_hook(args.project)
            else:
                path = install_cursor_hook(args.project)
            print(f"installed hook in {path}")
            return 0
    except SeedError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except AbstractifyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
