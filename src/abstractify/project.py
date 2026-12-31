"""File-tree operations for copy, apply, and restore."""

from __future__ import annotations

import base64
import json
import os
import shutil
from pathlib import Path

from .hasher import DEFAULT_SEED, AbstractifyError, normalize_seed
from .rewriter import abstract_sources

DEFAULT_OUT_DIR = Path(".abstract")
DEFAULT_MAP_FILE = Path(".abstractify-map.json")

SKIP_DIR_NAMES = frozenset(
    {
        ".git",
        ".abstract",
        ".venv",
        "venv",
        "env",
        ".env",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".tox",
        ".nox",
        "node_modules",
    }
)


def _should_skip_dir(name: str, full_path: Path, excluded_dirs: set[Path]) -> bool:
    if name in SKIP_DIR_NAMES or name.endswith(".egg-info"):
        return True
    try:
        resolved = full_path.resolve()
    except OSError:
        return False
    return resolved in excluded_dirs


def _collect_entries(
    sources: list[Path],
    excluded_dirs: set[Path],
) -> list[tuple[Path, Path]]:
    """Return list of (src_file, rel_dest_path) for all files under sources."""
    entries: list[tuple[Path, Path]] = []
    single_dir = len(sources) == 1 and sources[0].is_dir()

    for src in sources:
        if not src.exists():
            raise AbstractifyError(f"path not found: {src}")
        if src.is_file():
            entries.append((src, Path(src.name)))
            continue
        base = src if single_dir else src.parent
        for root, dirs, files in os.walk(src):
            root_path = Path(root)
            dirs[:] = sorted(d for d in dirs if not _should_skip_dir(d, root_path / d, excluded_dirs))
            for fname in sorted(files):
                fpath = root_path / fname
                if fname == DEFAULT_MAP_FILE.name:
                    continue
                entries.append((fpath, fpath.relative_to(base)))
    return entries


def copy_project(
    sources: list[Path],
    out_dir: Path = DEFAULT_OUT_DIR,
    seed: str = DEFAULT_SEED,
    *,
    strip_comments: bool = False,
) -> dict[str, str]:
    """Write an abstracted copy of sources into out_dir, leaving sources untouched."""
    norm_seed = normalize_seed(seed)
    excluded_dirs = {out_dir.resolve()}
    entries = _collect_entries(sources, excluded_dirs)

    py_sources: dict[str, str] = {}
    py_entries: dict[str, tuple[Path, Path]] = {}
    other_entries: list[tuple[Path, Path]] = []

    for src_file, rel_dest in entries:
        if src_file.suffix == ".py":
            key = rel_dest.as_posix()
            try:
                py_sources[key] = src_file.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                raise AbstractifyError(f"failed to read {src_file}: {exc}") from exc
            py_entries[key] = (src_file, rel_dest)
        else:
            other_entries.append((src_file, rel_dest))

    # Parse, analyze, and check collisions before writing any output.
    rewritten, rename_map = abstract_sources(py_sources, seed=norm_seed, strip_comments=strip_comments)

    out_dir.mkdir(parents=True, exist_ok=True)
    for key, code in rewritten.items():
        _, rel_dest = py_entries[key]
        dest = out_dir / rel_dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(code, encoding="utf-8")

    for src_file, rel_dest in other_entries:
        dest = out_dir / rel_dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dest)

    return rename_map


def apply_project(
    sources: list[Path],
    seed: str = DEFAULT_SEED,
    *,
    strip_comments: bool = False,
    map_file: Path = DEFAULT_MAP_FILE,
) -> dict[str, str]:
    """Rewrite Python files in place and save a reversible map file."""
    norm_seed = normalize_seed(seed)
    if map_file.exists():
        raise AbstractifyError(
            f"{map_file} already exists; run 'abstractify restore' before applying again"
        )

    entries = _collect_entries(sources, set())
    py_sources: dict[str, str] = {}
    py_paths: dict[str, Path] = {}
    original_bytes: dict[str, bytes] = {}

    for src_file, rel_dest in entries:
        if src_file.suffix != ".py":
            continue
        key = rel_dest.as_posix()
        try:
            raw = src_file.read_bytes()
            text = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise AbstractifyError(f"failed to read {src_file}: {exc}") from exc
        py_sources[key] = text
        py_paths[key] = src_file
        original_bytes[key] = raw

    rewritten, rename_map = abstract_sources(py_sources, seed=norm_seed, strip_comments=strip_comments)

    record = {
        "version": 1,
        "seed": norm_seed,
        "strip_comments": strip_comments,
        "mapping": rename_map,
        "files": {
            str(py_paths[key].resolve()): base64.b64encode(original_bytes[key]).decode("ascii")
            for key in sorted(py_paths)
        },
    }
    map_file.parent.mkdir(parents=True, exist_ok=True)
    map_file.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    for key, code in rewritten.items():
        py_paths[key].write_text(code, encoding="utf-8")

    return rename_map


def restore_project(map_file: Path = DEFAULT_MAP_FILE) -> list[Path]:
    """Restore files rewritten by apply_project to their original bytes and remove map_file."""
    if not map_file.exists():
        raise AbstractifyError(f"map file not found: {map_file}")
    try:
        record = json.loads(map_file.read_text(encoding="utf-8"))
        files_map = record["files"]
        if not isinstance(files_map, dict):
            raise KeyError("files")
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise AbstractifyError(f"invalid map file {map_file}: {exc}") from exc

    restored: list[Path] = []
    for path_str, b64 in files_map.items():
        target = Path(path_str)
        raw = base64.b64decode(b64.encode("ascii"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        restored.append(target)

    map_file.unlink()
    return restored
