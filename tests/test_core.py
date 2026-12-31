"""Core tests: determinism, cross-file consistency, collisions, parse errors, and comment stripping."""

from __future__ import annotations

from pathlib import Path

import pytest

import abstractify
from abstractify import (
    DEFAULT_SEED,
    CollisionError,
    ParseError,
    SeedError,
    abstract_source,
    abstract_sources,
    apply_project,
    copy_project,
    hash_identifier,
)


def test_determinism_and_seed_variation() -> None:
    src = "def compute_total(price, qty):\n    subtotal = price * qty\n    return subtotal\n"
    out1 = abstract_source(src, seed="deadbeef")
    out2 = abstract_source(src, seed="DEADBEEF")
    out3 = abstract_source(src, seed="12345678")

    assert out1 == out2
    assert out1 != out3
    assert "compute_total" not in out1
    assert hash_identifier("compute_total", "deadbeef") in out1
    assert hash_identifier("subtotal", "deadbeef") in out1


def test_invalid_seed_raises() -> None:
    with pytest.raises(SeedError):
        abstract_source("x = 1\n", seed="not-hex!")
    with pytest.raises(SeedError):
        abstract_source("x = 1\n", seed="abc")


def test_cross_file_consistency_and_internal_imports() -> None:
    sources = {
        "pkg/__init__.py": "",
        "pkg/helpers.py": "def double_value(num):\n    return num * 2\n",
        "pkg/app.py": "from pkg.helpers import double_value\n\ndef run_app(val):\n    return double_value(val)\n",
    }
    rewritten, mapping = abstract_sources(sources, seed=DEFAULT_SEED)

    assert "double_value" in mapping
    hashed = mapping["double_value"]
    assert f"def {hashed}(" in rewritten["pkg/helpers.py"]
    assert f"from pkg.helpers import {hashed}" in rewritten["pkg/app.py"]
    assert f"return {hashed}(" in rewritten["pkg/app.py"]
    # Module path stays unchanged.
    assert "from pkg.helpers import" in rewritten["pkg/app.py"]


def test_forced_collision_writes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    orig_file = src_dir / "mod.py"
    orig_text = "alpha = 1\nbeta = 2\n"
    orig_file.write_text(orig_text, encoding="utf-8")

    monkeypatch.setattr("abstractify.hasher.hash_identifier", lambda name, seed: f"x_0000000000000000_{seed}")

    out_dir = tmp_path / "out"
    with pytest.raises(CollisionError):
        copy_project([src_dir], out_dir=out_dir)
    assert not out_dir.exists()

    map_file = tmp_path / ".abstractify-map.json"
    with pytest.raises(CollisionError):
        apply_project([src_dir], map_file=map_file)
    assert not map_file.exists()
    assert orig_file.read_text(encoding="utf-8") == orig_text


def test_parse_error_writes_nothing(tmp_path: Path) -> None:
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "bad.py").write_text("def broken(:\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    with pytest.raises(ParseError):
        copy_project([src_dir], out_dir=out_dir)
    assert not out_dir.exists()


def test_comments_and_formatting_preserved_by_default() -> None:
    src = (
        "#!/usr/bin/env python3\n"
        '"""Module doc."""\n'
        "# keep this comment\n"
        "def greet(who):  # inline note\n"
        '    """Function doc."""\n'
        "    return who\n"
    )
    out = abstract_source(src)
    assert "#!/usr/bin/env python3" in out
    assert '"""Module doc."""' in out
    assert "# keep this comment" in out
    assert "# inline note" in out
    assert '"""Function doc."""' in out


def test_strip_comments_keeps_shebang_and_pragmas() -> None:
    src = (
        "#!/usr/bin/env python3\n"
        '"""Module doc."""\n'
        "# normal comment\n"
        "def only_doc(val):\n"
        '    """Only a docstring."""\n'
        "\n"
        "def with_pragmas(num):\n"
        '    """Doc to drop."""\n'
        "    # type: ignore\n"
        "    res = num + 1  # noqa: E501\n"
        "    # another comment\n"
        "    return res  # trailing note\n"
        "\n"
        "class EmptyDoc:\n"
        '    """Class doc."""\n'
    )
    out = abstract_source(src, strip_comments=True)
    assert out.startswith("#!/usr/bin/env python3\n")
    assert '"""Module doc."""' not in out
    assert '"""Only a docstring."""' not in out
    assert '"""Doc to drop."""' not in out
    assert '"""Class doc."""' not in out
    assert "# normal comment" not in out
    assert "# another comment" not in out
    assert "# trailing note" not in out
    assert "# type: ignore" in out
    assert "# noqa: E501" in out
    # Output must remain valid Python with pass inserted for docstring-only bodies.
    compile(out, "<stripped>", "exec")
    assert "pass" in out


def test_public_exports() -> None:
    assert hasattr(abstractify, "abstract_source")
    assert hasattr(abstractify, "abstract_sources")
    assert hasattr(abstractify, "copy_project")
