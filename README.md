# abstractify

abstractify rewrites Python source files so every project-defined identifier becomes `x_<16 hex>_<8 hex seed>`. The 16 hex digits are a keyed BLAKE2b hash (`digest_size=8`) of the seed and the original UTF-8 name. Hashing by name alone gives each identifier the same output across every file in a project, keeping cross-file calls working without scope analysis.

Removing meaningful names forces a reviewer or test agent to read program logic instead of trusting function and variable names.

A descriptive name is a claim about what the code does, and a reviewer, human or agent, tends to believe it. A function named `binary_search` gets read as a correct binary search. Tests generated from it check that sorted input gives the right index, and the review says it looks right. Take the names away and the reviewer has to work out what the loop actually does: the bounds, the update rule, and when it stops. That is where the bugs are.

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

## Simple motivating examples

Each example below has a bug that its names hide. The abstracted versions are real `abstractify copy` output with the default seed.

### Binary search with an off-by-one bug

The loop runs `while low < high`, so it stops before checking the last remaining element. Searching `[1, 2, 3]` for `3` returns `-1`, and so does any search of a one-item list.

```python
def binary_search(sorted_items, target):
    low = 0
    high = len(sorted_items) - 1
    while low < high:
        mid = (low + high) // 2
        if sorted_items[mid] == target:
            return mid
        if sorted_items[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1
```

Abstracted, nothing claims this is a search. A reviewer has to trace the bounds, and tests derived from the structure probe the loop conditions: an empty list, a single item, and a target at either end.

```python
def x_f05fc98eb04eec06_a1b2c3d4(x_fc1bde3732ff016e_a1b2c3d4, x_ac39499a7e409f64_a1b2c3d4):
    x_3abebce9dd345260_a1b2c3d4 = 0
    x_33461faf51deaeac_a1b2c3d4 = len(x_fc1bde3732ff016e_a1b2c3d4) - 1
    while x_3abebce9dd345260_a1b2c3d4 < x_33461faf51deaeac_a1b2c3d4:
        x_bc9185d18eadf43b_a1b2c3d4 = (x_3abebce9dd345260_a1b2c3d4 + x_33461faf51deaeac_a1b2c3d4) // 2
        if x_fc1bde3732ff016e_a1b2c3d4[x_bc9185d18eadf43b_a1b2c3d4] == x_ac39499a7e409f64_a1b2c3d4:
            return x_bc9185d18eadf43b_a1b2c3d4
        if x_fc1bde3732ff016e_a1b2c3d4[x_bc9185d18eadf43b_a1b2c3d4] < x_ac39499a7e409f64_a1b2c3d4:
            x_3abebce9dd345260_a1b2c3d4 = x_bc9185d18eadf43b_a1b2c3d4 + 1
        else:
            x_33461faf51deaeac_a1b2c3d4 = x_bc9185d18eadf43b_a1b2c3d4 - 1
    return -1
```

### A path check that is not safe

The name says the path is safe. The body joins the paths and checks a string prefix without normalizing, so `../` traversal passes, and so does a sibling directory such as `/srv/data-old`. For example, `is_safe_path("/srv/data", "../../etc/passwd")` returns `True`.

```python
import os


def is_safe_path(base_dir, user_path):
    full_path = os.path.join(base_dir, user_path)
    return full_path.startswith(base_dir)
```

Abstracted, what remains is `os.path.join` followed by `startswith`. Imported APIs stay readable, so the reviewer sees exactly the check that is made.

```python
import os


def x_535f5719191e47fa_a1b2c3d4(x_3dc4e77614fe0bca_a1b2c3d4, x_29454db488d0bbd1_a1b2c3d4):
    x_cc6970a38eb3e613_a1b2c3d4 = os.path.join(x_3dc4e77614fe0bca_a1b2c3d4, x_29454db488d0bbd1_a1b2c3d4)
    return x_cc6970a38eb3e613_a1b2c3d4.startswith(x_3dc4e77614fe0bca_a1b2c3d4)
```

### A swapped dispatch table

The `"delete"` command archives the record and `"archive"` clears it. The handler names make the table look plausible at a glance.

```python
def handle_archive(record):
    record["archived"] = True
    return record


def handle_delete(record):
    record.clear()
    return record


COMMANDS = {
    "delete": handle_archive,
    "archive": handle_delete,
}


def run_command(name, record):
    return COMMANDS[name](record)
```

Abstracted, the string keys stay readable and the handler names do not, so a reviewer has to read each handler's body to see what the command does, and the swap shows.

```python
def x_462f199efd131c03_a1b2c3d4(x_255c60c509d689f0_a1b2c3d4):
    x_255c60c509d689f0_a1b2c3d4["archived"] = True
    return x_255c60c509d689f0_a1b2c3d4


def x_d66a44d9b60a2c17_a1b2c3d4(x_255c60c509d689f0_a1b2c3d4):
    x_255c60c509d689f0_a1b2c3d4.clear()
    return x_255c60c509d689f0_a1b2c3d4


x_0568e15ebda710eb_a1b2c3d4 = {
    "delete": x_462f199efd131c03_a1b2c3d4,
    "archive": x_d66a44d9b60a2c17_a1b2c3d4,
}


def x_0a68259b269e5e70_a1b2c3d4(x_81cca0672d1ddc38_a1b2c3d4, x_255c60c509d689f0_a1b2c3d4):
    return x_0568e15ebda710eb_a1b2c3d4[x_81cca0672d1ddc38_a1b2c3d4](x_255c60c509d689f0_a1b2c3d4)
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
