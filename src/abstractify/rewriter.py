"""CST rewriter for identifier renaming and optional comment/docstring stripping."""

from __future__ import annotations

import re

import libcst as cst

from .analyzer import analyze_modules, dotted_name, project_module_names
from .hasher import DEFAULT_SEED, AbstractifyError, build_rename_map, normalize_seed

_PRAGMA_RE = re.compile(r"^#\s*(?:type:|noqa\b)")


class ParseError(AbstractifyError):
    """Raised when a Python source file cannot be parsed."""


def _is_pragma(comment_text: str) -> bool:
    return bool(_PRAGMA_RE.match(comment_text))


def _is_docstring_stmt(stmt: cst.BaseStatement) -> bool:
    if not isinstance(stmt, cst.SimpleStatementLine) or len(stmt.body) != 1:
        return False
    first = stmt.body[0]
    return isinstance(first, cst.Expr) and isinstance(first.value, (cst.SimpleString, cst.ConcatenatedString))


def _strip_block_docstring(body: cst.BaseSuite) -> cst.BaseSuite:
    if isinstance(body, cst.IndentedBlock):
        if body.body and _is_docstring_stmt(body.body[0]):
            rest = body.body[1:]
            if not rest:
                rest = (cst.SimpleStatementLine(body=[cst.Pass()]),)
            return body.with_changes(body=rest)
    elif isinstance(body, cst.SimpleStatementSuite):
        if (
            body.body
            and isinstance(body.body[0], cst.Expr)
            and isinstance(body.body[0].value, (cst.SimpleString, cst.ConcatenatedString))
        ):
            rest = body.body[1:]
            if not rest:
                rest = (cst.Pass(),)
            return body.with_changes(body=rest)
    return body


class _ModuleRewriter(cst.CSTTransformer):
    def __init__(self, rename_map: dict[str, str], project_mods: set[str], strip_comments: bool) -> None:
        self.rename_map = rename_map
        self.project_mods = project_mods
        self.strip_comments = strip_comments
        self._shebang_line: cst.EmptyLine | None = None

    def visit_Module(self, node: cst.Module) -> bool:
        if node.header and node.header[0].comment is not None and node.header[0].comment.value.startswith("#!"):
            self._shebang_line = node.header[0]
        return True

    def leave_Module(self, original_node: cst.Module, updated_node: cst.Module) -> cst.Module:
        if self.strip_comments and updated_node.body and _is_docstring_stmt(updated_node.body[0]):
            return updated_node.with_changes(body=updated_node.body[1:])
        return updated_node

    def visit_Import(self, node: cst.Import) -> bool:
        return False

    def visit_ImportFrom(self, node: cst.ImportFrom) -> bool:
        return False

    def leave_ImportFrom(self, original_node: cst.ImportFrom, updated_node: cst.ImportFrom) -> cst.ImportFrom:
        if isinstance(original_node.names, cst.ImportStar):
            return original_node
        mod = dotted_name(original_node.module)
        is_internal = len(original_node.relative) > 0 or (bool(mod) and mod in self.project_mods)
        if not is_internal:
            return original_node

        changed = False
        new_aliases: list[cst.ImportAlias] = []
        for alias in original_node.names:
            new_alias = alias
            if isinstance(alias.name, cst.Name) and alias.name.value in self.rename_map:
                new_name = alias.name.with_changes(value=self.rename_map[alias.name.value])
                new_alias = new_alias.with_changes(name=new_name)
                changed = True
            if (
                alias.asname is not None
                and isinstance(alias.asname.name, cst.Name)
                and alias.asname.name.value in self.rename_map
            ):
                new_as = alias.asname.with_changes(
                    name=alias.asname.name.with_changes(value=self.rename_map[alias.asname.name.value])
                )
                new_alias = new_alias.with_changes(asname=new_as)
                changed = True
            new_aliases.append(new_alias)

        return original_node.with_changes(names=new_aliases) if changed else original_node

    def leave_Name(self, original_node: cst.Name, updated_node: cst.Name) -> cst.Name:
        replacement = self.rename_map.get(updated_node.value)
        if replacement is not None:
            return updated_node.with_changes(value=replacement)
        return updated_node

    def leave_FunctionDef(self, original_node: cst.FunctionDef, updated_node: cst.FunctionDef) -> cst.FunctionDef:
        if self.strip_comments:
            return updated_node.with_changes(body=_strip_block_docstring(updated_node.body))
        return updated_node

    def leave_ClassDef(self, original_node: cst.ClassDef, updated_node: cst.ClassDef) -> cst.ClassDef:
        if self.strip_comments:
            return updated_node.with_changes(body=_strip_block_docstring(updated_node.body))
        return updated_node

    def leave_TrailingWhitespace(
        self, original_node: cst.TrailingWhitespace, updated_node: cst.TrailingWhitespace
    ) -> cst.TrailingWhitespace:
        if self.strip_comments and updated_node.comment is not None and not _is_pragma(updated_node.comment.value):
            return updated_node.with_changes(whitespace=cst.SimpleWhitespace(""), comment=None)
        return updated_node

    def leave_EmptyLine(
        self, original_node: cst.EmptyLine, updated_node: cst.EmptyLine
    ) -> cst.EmptyLine | cst.RemovalSentinel:
        if not self.strip_comments or updated_node.comment is None:
            return updated_node
        if original_node is self._shebang_line:
            return updated_node
        if _is_pragma(updated_node.comment.value):
            return updated_node
        return cst.RemoveFromParent()


def abstract_sources(
    sources: dict[str, str],
    seed: str = DEFAULT_SEED,
    *,
    strip_comments: bool = False,
) -> tuple[dict[str, str], dict[str, str]]:
    """Rewrite a mapping of relative path -> Python source text.

    Returns (rewritten_sources, rename_map).
    """
    norm_seed = normalize_seed(seed)
    parsed: dict[str, cst.Module] = {}
    for path, text in sources.items():
        try:
            parsed[path] = cst.parse_module(text)
        except cst.ParserSyntaxError as exc:
            raise ParseError(f"failed to parse {path}: {exc}") from exc

    analysis = analyze_modules(parsed)
    rename_map = build_rename_map(analysis.rename_set, norm_seed)
    project_mods, _ = project_module_names(list(parsed.keys()))

    rewritten: dict[str, str] = {}
    for path, mod in parsed.items():
        transformer = _ModuleRewriter(rename_map, project_mods, strip_comments)
        rewritten[path] = mod.visit(transformer).code
    return rewritten, rename_map


def abstract_source(
    text: str,
    seed: str = DEFAULT_SEED,
    *,
    strip_comments: bool = False,
) -> str:
    """Rewrite a single Python module's source text."""
    rewritten, _ = abstract_sources({"<string>.py": text}, seed=seed, strip_comments=strip_comments)
    return rewritten["<string>.py"]
