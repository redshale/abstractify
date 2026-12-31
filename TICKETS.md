# Tickets

Future work and open experiments for abstractify.

## 1. Rename class names too

Class names are left readable by design in v0.1 (decision 2026-12-31). Explore adding an opt-in or default pass that renames project-defined class names as well, and test the impact on:

- `isinstance` and `issubclass` checks across modules
- `pickle` and other serializers that store `__qualname__`
- `repr` and `str` output asserted in tests
- `dataclasses` and `NamedTuple` definitions
- frameworks that inspect class names (Pydantic, SQLAlchemy, Django, FastAPI)

## 2. Support other languages via Tree-sitter

v0.1 handles Python only via `libcst`. Add a Tree-sitter backend for TypeScript, Go, and Rust with per-language exclusion rules for standard library APIs, exports, and test discovery.

## 3. Scope-aware exclusion refinement

v0.1 applies exclusions globally by name so cross-file rewrites stay consistent without type inference. When a project defines a method whose name collides with a builtin or imported attribute (for example `get` or `join`), that name stays readable everywhere. Explore opt-in scope or receiver analysis to narrow exclusions without breaking dynamic dispatch.

## 4. Incremental copy mode for large repos

`abstractify copy` rewrites the full target tree on each hook invocation. For larger repositories, cache the project-wide rename map and rewrite only files whose content hash changed since the last run, falling back to a full pass when the symbol set changes.

## 5. Measure whether abstraction improves review

The main claim of this tool is untested: that removing names helps a reviewer or agent find bugs that names hide. Models also rely on names to understand correct code, so abstraction could make reviews worse. Build a small benchmark of about 20 functions with planted bugs whose names promise correct behavior (searches, path checks, dispatch tables, comparators, validators). Have an agent review and write tests for the original version A and the abstracted version B, and count bugs caught in each. Report the numbers in the README either way.
