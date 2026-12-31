# abstractify

abstractify rewrites Python source files so every project-defined identifier becomes `x_<16 hex>_<8 hex seed>`. The 16 hex digits are a keyed BLAKE2b hash (`digest_size=8`) of the seed and the original UTF-8 name. Hashing by name alone gives each identifier the same output across every file in a project, keeping cross-file calls working without scope analysis.

Removing meaningful names forces a reviewer or test agent to read program logic instead of trusting function and variable names.

## Before and after

Original:

```python
def line_total(quantity: int, unit_cents: int) -> int:
    subtotal = quantity * unit_cents
    return subtotal
```

After `abstractify copy` with the default seed `a1b2c3d4`:

```python
def x_75d0599c1c7b7aab_a1b2c3d4(x_0b323e187abf146b_a1b2c3d4: int, x_0d84dc34602ccccc_a1b2c3d4: int) -> int:
    x_01f049cd35820080_a1b2c3d4 = x_0b323e187abf146b_a1b2c3d4 * x_0d84dc34602ccccc_a1b2c3d4
    return x_01f049cd35820080_a1b2c3d4
```

## Install

Requires Python 3.10 or later. Runtime dependency: `libcst`.

```bash
pipx install abstractify
# or run without installing globally:
uvx abstractify copy . -o .abstract

# optional MCP server:
pip install 'abstractify[mcp]'
```

## Usage

Copy mode is the default workflow for a separate reviewer or test agent. The working tree stays readable while `.abstract/` holds the rewritten copy:

```bash
abstractify copy . -o .abstract
abstractify copy src/ tests/ -o .abstract --seed deadbeef --strip-comments
```

`copy` preserves relative paths and copies non-Python files as-is. It skips git metadata, the output directory, virtual environments, bytecode caches, tool caches, and egg-info directories.

In-place mode rewrites files directly and records the original bytes in `.abstractify-map.json`:

```bash
abstractify apply src/
abstractify restore
```

`apply` refuses to run twice without a `restore` first. `restore` writes back the exact original bytes for every file and deletes `.abstractify-map.json`.

Install a post-edit hook that refreshes `.abstract/` after each agent edit:

```bash
abstractify install-hook --claude
abstractify install-hook --cursor
```

See `docs/integrate.md` for hook details and MCP setup.

Exit codes: 0 on success, 1 on runtime errors (hash collision, syntax error, missing file, or double apply), 2 on CLI usage errors or an invalid seed.

## Library and MCP

```python
from abstractify import abstract_source, abstract_sources

rewritten = abstract_source("def add(a, b):\n    return a + b\n", seed="a1b2c3d4")
```

`abstract_sources(sources, seed=..., strip_comments=False)` takes a dict mapping relative paths to source text and returns a tuple of rewritten sources and the rename map.

The optional `abstractify-mcp` command runs a stdio MCP server exposing one tool: `abstractify_code(code, seed="a1b2c3d4", strip_comments=False)`.

## Rename and exclusion rules

abstractify collects `P`, the set of names defined by the project: functions, methods, parameters, local and module variables (including loop, context-manager, exception, comprehension, walrus, global, nonlocal, and match bindings), class-body attributes, and attributes assigned on `self` or `cls`.

It then builds a global exclusion set `E` and renames `P - E`. Any name in `E` is left unchanged everywhere it appears:

- Python builtins, keywords, `self`, and `cls`.
- Names bound by external imports (including `as` aliases) and imported module names. Project module and file names are never changed; project-internal `from pkg.mod import sym` renames `sym` on both sides.
- Dunder names such as `__init__` and `__repr__`.
- Class names (left readable by design; see `TICKETS.md`).
- Attributes accessed on an imported external module or package (for example, `requests.get` or `os.path.join`), excluded globally even if the project also defines that name.
- Attributes accessed on a receiver other than `self`, `cls`, or a project module when the name is outside the project's methods and attributes. Names that collide with Python builtin type methods (such as dict get or str split) are also excluded when accessed on an unknown receiver.
- Keyword argument names passed to callables that are outside the project (for example, `indent` in `json.dumps(x, indent=2)`).
- String literal names listed in `__all__` or `__slots__`.
- String literal attribute names passed to getattr, setattr, hasattr, or delattr.
- Pytest discovery names (`test_*` and `pytest_*`). Parameters on test or fixture functions that are outside the project's own fixture definitions stay readable (so built-in fixtures like `tmp_path` and parametrize arguments keep working), while project fixtures are renamed consistently.

Strings, f-string literal text, and comments are left untouched by default. With `--strip-comments`, hash comments and docstrings are removed, and docstring-only function or class bodies become `pass`. Line-1 shebangs and type-checker or linter pragmas (`# type:` and `# noqa`) are kept so scripts remain executable and static checks keep working.

If two different names hash to the same identifier within a run, abstractify raises `CollisionError` and writes no files. The default seed is `a1b2c3d4`; there is no random default.

## Limitations

- Python only for v0.1.
- Class names remain readable so `isinstance`, `repr`, and serialization stay predictable.
- Cautious global exclusions mean common names like `get` or `split` stay readable when also used on builtins or imported modules.
- Dynamic attribute lookups built from non-literal strings (for example, `getattr(obj, prefix + name)`) cannot be detected statically.

## Development

Tests and lint checks run locally (no CI):

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e . pytest ruff 'mcp>=1.2,<2'
.venv/bin/pytest
.venv/bin/ruff check src tests
```

## License

Apache-2.0. Copyright 2026 Red Shale Labs.
