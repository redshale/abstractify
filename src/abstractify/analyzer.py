"""Collect project-defined identifiers and exclusions across Python modules."""

from __future__ import annotations

import ast
import builtins
import keyword
from dataclasses import dataclass, field
from pathlib import PurePosixPath

import libcst as cst

_BUILTIN_TYPES = (
    str,
    bytes,
    bytearray,
    list,
    dict,
    set,
    frozenset,
    tuple,
    int,
    float,
    complex,
    bool,
    object,
    BaseException,
    Exception,
)

BUILTIN_NAMES: frozenset[str] = (
    frozenset(dir(builtins))
    | frozenset(keyword.kwlist)
    | frozenset(getattr(keyword, "softkwlist", ()))
    | frozenset({"self", "cls"})
)

BUILTIN_TYPE_ATTRS: frozenset[str] = frozenset(
    attr
    for typ in _BUILTIN_TYPES
    for attr in dir(typ)
    if not (len(attr) >= 4 and attr.startswith("__") and attr.endswith("__"))
)

_ATTR_STRING_FUNCS = frozenset({"getattr", "setattr", "hasattr", "delattr"})


def is_dunder(name: str) -> bool:
    return len(name) >= 4 and name.startswith("__") and name.endswith("__")


def dotted_name(node: cst.BaseExpression | None) -> str:
    """Return dotted string for Name or Attribute chain, or empty string."""
    if isinstance(node, cst.Name):
        return node.value
    if isinstance(node, cst.Attribute):
        left = dotted_name(node.value)
        return f"{left}.{node.attr.value}" if left else ""
    return ""


def root_name(node: cst.BaseExpression) -> str | None:
    """Return the leftmost Name value in an Attribute chain, if any."""
    cur = node
    while isinstance(cur, cst.Attribute):
        cur = cur.value
    if isinstance(cur, cst.Name):
        return cur.value
    return None


def project_module_names(rel_paths: list[str]) -> tuple[set[str], set[str]]:
    """Derive dotted module/package names and module basenames from relative .py paths."""
    dotted: set[str] = set()
    basenames: set[str] = set()
    for raw in rel_paths:
        norm = raw.replace("\\", "/")
        if not norm.endswith(".py"):
            continue
        p = PurePosixPath(norm)
        parts = list(p.parts)
        if not parts:
            continue
        stem = p.stem
        if stem == "__init__":
            parts = parts[:-1]
        else:
            parts[-1] = stem
        if not parts:
            continue
        basenames.add(parts[-1])
        for i in range(len(parts)):
            for j in range(i + 1, len(parts) + 1):
                dotted.add(".".join(parts[i:j]))
    return dotted, basenames


def _extract_string_literals(expr: cst.BaseExpression) -> set[str]:
    """Extract string literal elements from a string, list, tuple, or set expression."""
    out: set[str] = set()
    if isinstance(expr, cst.SimpleString):
        try:
            val = ast.literal_eval(expr.value)
        except (SyntaxError, ValueError):
            return out
        if isinstance(val, str):
            out.add(val)
    elif isinstance(expr, (cst.List, cst.Tuple, cst.Set)):
        for el in expr.elements:
            if isinstance(el, cst.Element):
                out.update(_extract_string_literals(el.value))
    return out


def _is_fixture_decorator(dec: cst.Decorator) -> bool:
    expr = dec.decorator
    if isinstance(expr, cst.Call):
        expr = expr.func
    name = dotted_name(expr)
    return name == "fixture" or name.endswith(".fixture")


def _param_names(params: cst.Parameters) -> list[str]:
    names: list[str] = []
    for group in (params.posonly_params, params.params, params.kwonly_params):
        for p in group:
            names.append(p.name.value)
    if isinstance(params.star_arg, cst.Param):
        names.append(params.star_arg.name.value)
    if isinstance(params.star_kwarg, cst.Param):
        names.append(params.star_kwarg.name.value)
    return names


@dataclass
class AnalysisResult:
    defined: set[str] = field(default_factory=set)
    excluded: set[str] = field(default_factory=set)
    project_methods_and_attrs: set[str] = field(default_factory=set)
    project_callables: set[str] = field(default_factory=set)
    project_fixtures: set[str] = field(default_factory=set)
    external_names: set[str] = field(default_factory=set)
    project_module_aliases: set[str] = field(default_factory=set)
    test_or_fixture_params: set[str] = field(default_factory=set)
    unknown_receiver_attrs: set[str] = field(default_factory=set)

    @property
    def rename_set(self) -> set[str]:
        return self.defined - self.excluded


class _DefsCollector(cst.CSTVisitor):
    """Pass 1A: collect definitions, imports, classes, fixtures, __all__, __slots__, and getattr strings."""

    def __init__(self, result: AnalysisResult, project_mods: set[str], project_basenames: set[str]) -> None:
        self.res = result
        self.project_mods = project_mods
        self.project_basenames = project_basenames
        # Stack of "class" or "func" to know whether we are directly in a class body.
        self._scope: list[str] = []

    def _in_class_body(self) -> bool:
        return bool(self._scope) and self._scope[-1] == "class"

    def _collect_target(self, target: cst.BaseExpression) -> None:
        if isinstance(target, cst.Name):
            self.res.defined.add(target.value)
            if self._in_class_body():
                self.res.project_methods_and_attrs.add(target.value)
        elif isinstance(target, cst.Attribute):
            if isinstance(target.value, cst.Name) and target.value.value in ("self", "cls"):
                self.res.defined.add(target.attr.value)
                self.res.project_methods_and_attrs.add(target.attr.value)
        elif isinstance(target, (cst.Tuple, cst.List)):
            for el in target.elements:
                if isinstance(el, (cst.Element, cst.StarredElement)):
                    self._collect_target(el.value)
        elif isinstance(target, cst.StarredElement):
            self._collect_target(target.value)

    def visit_ClassDef(self, node: cst.ClassDef) -> bool:
        name = node.name.value
        self.res.excluded.add(name)
        self.res.project_callables.add(name)
        self._scope.append("class")
        return True

    def leave_ClassDef(self, original_node: cst.ClassDef) -> None:
        self._scope.pop()

    def visit_FunctionDef(self, node: cst.FunctionDef) -> bool:
        name = node.name.value
        self.res.defined.add(name)
        self.res.project_callables.add(name)
        if self._in_class_body():
            self.res.project_methods_and_attrs.add(name)

        is_test = name.startswith("test_") or name.startswith("pytest_")
        is_fixture = any(_is_fixture_decorator(d) for d in node.decorators)
        if is_test:
            self.res.excluded.add(name)
        if is_fixture:
            self.res.project_fixtures.add(name)

        for pname in _param_names(node.params):
            if pname in ("self", "cls"):
                continue
            if is_test or is_fixture:
                self.res.test_or_fixture_params.add(pname)
            else:
                self.res.defined.add(pname)

        self._scope.append("func")
        return True

    def leave_FunctionDef(self, original_node: cst.FunctionDef) -> None:
        self._scope.pop()

    def visit_Lambda(self, node: cst.Lambda) -> bool:
        for pname in _param_names(node.params):
            self.res.defined.add(pname)
        return True

    def visit_Assign(self, node: cst.Assign) -> bool:
        for at in node.targets:
            if isinstance(at.target, cst.Name) and at.target.value in ("__all__", "__slots__"):
                self.res.excluded.update(_extract_string_literals(node.value))
            self._collect_target(at.target)
        return True

    def visit_AugAssign(self, node: cst.AugAssign) -> bool:
        if isinstance(node.target, cst.Name) and node.target.value == "__all__":
            self.res.excluded.update(_extract_string_literals(node.value))
        self._collect_target(node.target)
        return True

    def visit_AnnAssign(self, node: cst.AnnAssign) -> bool:
        if isinstance(node.target, cst.Name) and node.target.value in ("__all__", "__slots__") and node.value:
            self.res.excluded.update(_extract_string_literals(node.value))
        self._collect_target(node.target)
        return True

    def visit_For(self, node: cst.For) -> bool:
        self._collect_target(node.target)
        return True

    def visit_CompFor(self, node: cst.CompFor) -> bool:
        self._collect_target(node.target)
        return True

    def visit_WithItem(self, node: cst.WithItem) -> bool:
        if node.asname is not None:
            self._collect_target(node.asname.name)
        return True

    def visit_ExceptHandler(self, node: cst.ExceptHandler) -> bool:
        if node.name is not None:
            self._collect_target(node.name.name)
        return True

    def visit_ExceptStarHandler(self, node: cst.ExceptStarHandler) -> bool:
        if node.name is not None:
            self._collect_target(node.name.name)
        return True

    def visit_NamedExpr(self, node: cst.NamedExpr) -> bool:
        self._collect_target(node.target)
        return True

    def visit_Global(self, node: cst.Global) -> bool:
        for item in node.names:
            self.res.defined.add(item.name.value)
        return True

    def visit_Nonlocal(self, node: cst.Nonlocal) -> bool:
        for item in node.names:
            self.res.defined.add(item.name.value)
        return True

    def visit_MatchAs(self, node: cst.MatchAs) -> bool:
        if node.name is not None:
            self.res.defined.add(node.name.value)
        return True

    def visit_MatchStar(self, node: cst.MatchStar) -> bool:
        if node.name is not None:
            self.res.defined.add(node.name.value)
        return True

    def visit_MatchMapping(self, node: cst.MatchMapping) -> bool:
        if node.rest is not None:
            self.res.defined.add(node.rest.value)
        return True

    def visit_Import(self, node: cst.Import) -> bool:
        for alias in node.names:
            mod = dotted_name(alias.name)
            top = mod.split(".", 1)[0] if mod else ""
            bound = alias.asname.name.value if alias.asname and isinstance(alias.asname.name, cst.Name) else top
            is_project_mod = mod in self.project_mods or top in self.project_mods
            if bound:
                self.res.excluded.add(bound)
                if is_project_mod:
                    self.res.project_module_aliases.add(bound)
                else:
                    self.res.external_names.add(bound)
            if top:
                self.res.excluded.add(top)
                if not is_project_mod:
                    self.res.external_names.add(top)
        return False

    def visit_ImportFrom(self, node: cst.ImportFrom) -> bool:
        if isinstance(node.names, cst.ImportStar):
            return False
        mod = dotted_name(node.module)
        is_relative = len(node.relative) > 0
        is_internal = is_relative or (bool(mod) and mod in self.project_mods)

        for alias in node.names:
            orig = dotted_name(alias.name)
            as_name = alias.asname.name.value if alias.asname and isinstance(alias.asname.name, cst.Name) else None
            if is_internal:
                candidate = f"{mod}.{orig}" if mod else orig
                is_submod = candidate in self.project_mods or (
                    is_relative and not mod and orig in self.project_basenames
                )
                if is_submod:
                    self.res.excluded.add(orig)
                    self.res.project_module_aliases.add(orig)
                    if as_name:
                        self.res.excluded.add(as_name)
                        self.res.project_module_aliases.add(as_name)
                else:
                    if as_name:
                        self.res.defined.add(as_name)
            else:
                if orig:
                    self.res.excluded.add(orig)
                    self.res.external_names.add(orig)
                if as_name:
                    self.res.excluded.add(as_name)
                    self.res.external_names.add(as_name)
        return False

    def visit_Call(self, node: cst.Call) -> bool:
        if isinstance(node.func, cst.Name) and node.func.value in _ATTR_STRING_FUNCS and len(node.args) >= 2:
            self.res.excluded.update(_extract_string_literals(node.args[1].value))
        return True


class _UsageCollector(cst.CSTVisitor):
    """Pass 1B: analyze attribute accesses and keyword arguments using Pass 1A results."""

    def __init__(self, result: AnalysisResult) -> None:
        self.res = result

    def visit_Attribute(self, node: cst.Attribute) -> bool:
        attr = node.attr.value
        val = node.value
        if isinstance(val, cst.Name) and val.value in ("self", "cls"):
            return True
        root = root_name(val)
        if root is not None and root in self.res.external_names:
            self.res.excluded.add(attr)
            return True
        if root is not None and root in self.res.project_module_aliases:
            return True
        self.res.unknown_receiver_attrs.add(attr)
        return True

    def visit_Call(self, node: cst.Call) -> bool:
        kw_args = [arg.keyword.value for arg in node.args if arg.keyword is not None]
        if not kw_args:
            return True
        if not self._is_project_callable(node.func):
            self.res.excluded.update(kw_args)
        return True

    def _is_project_callable(self, func: cst.BaseExpression) -> bool:
        if isinstance(func, cst.Name):
            return func.value in self.res.project_callables and func.value not in self.res.external_names
        if isinstance(func, cst.Attribute):
            root = root_name(func.value)
            if root is not None and root in self.res.external_names:
                return False
            attr = func.attr.value
            if root is not None and root in self.res.project_module_aliases:
                return attr in self.res.project_callables
            if isinstance(func.value, cst.Name) and func.value.value in ("self", "cls"):
                return attr in self.res.project_methods_and_attrs
            return attr in self.res.project_methods_and_attrs and attr not in BUILTIN_TYPE_ATTRS
        return False


def analyze_modules(modules: dict[str, cst.Module]) -> AnalysisResult:
    """Analyze parsed CST modules and return definitions and exclusions."""
    result = AnalysisResult()
    project_mods, project_basenames = project_module_names(list(modules.keys()))

    for mod in modules.values():
        mod.visit(_DefsCollector(result, project_mods, project_basenames))

    for mod in modules.values():
        mod.visit(_UsageCollector(result))

    # Exclude builtins, keywords, self, cls, and dunders.
    result.excluded.update(BUILTIN_NAMES)
    for name in list(result.defined):
        if is_dunder(name):
            result.excluded.add(name)

    # Parameters on test_* or fixture functions that are not project-defined fixtures
    # (e.g. pytest built-ins like tmp_path, monkeypatch, or parametrize arg names).
    for pname in result.test_or_fixture_params:
        if pname not in result.project_fixtures:
            result.excluded.add(pname)

    # Attributes accessed on unknown (non-self/cls, non-imported) receivers:
    # exclude if not defined as a project method/attribute, or if it collides with
    # a builtin type method/attribute (such as dict.get or str.split).
    for attr in result.unknown_receiver_attrs:
        if attr not in result.project_methods_and_attrs or attr in BUILTIN_TYPE_ATTRS:
            result.excluded.add(attr)

    return result
