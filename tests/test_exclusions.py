"""Tests for every exclusion rule, verifying renamed code still executes."""

from __future__ import annotations

from abstractify import DEFAULT_SEED, abstract_source, abstract_sources


def _exec_and_get(code: str, expr: str) -> object:
    ns: dict[str, object] = {}
    exec(compile(code, "<test>", "exec"), ns)
    return eval(expr, ns)


def test_builtins_and_dunders_excluded() -> None:
    src = """
class Box:
    def __init__(self, items):
        self.items = items

    def __len__(self):
        return len(self.items)

    def total(self):
        return sum(self.items)
"""
    out = abstract_source(src)
    assert "def __init__" in out
    assert "def __len__" in out
    assert "len(" in out
    assert "sum(" in out
    assert "def total" not in out
    assert _exec_and_get(out, "len(Box([1, 2, 3]))") == 3


def test_external_imports_and_aliases_excluded() -> None:
    src = """
import json as js
from math import floor as fl

def encode_floor(val):
    return js.dumps({"v": fl(val)})
"""
    out = abstract_source(src)
    assert "import json as js" in out
    assert "from math import floor as fl" in out
    assert "js.dumps" in out
    assert "fl(" in out
    assert "encode_floor" not in out
    rewritten, mapping = abstract_sources({"m.py": src})
    fn = mapping["encode_floor"]
    assert _exec_and_get(rewritten["m.py"], f"{fn}(3.9)") == '{"v": 3}'


def test_class_names_stay_readable() -> None:
    src = """
class Account:
    def __init__(self, balance):
        self.balance = balance

    def deposit(self, amount):
        self.balance += amount
        return self.balance
"""
    out = abstract_source(src)
    assert "class Account:" in out
    assert "deposit" not in out
    assert "balance" not in out


def test_imported_module_attr_excludes_same_name_globally() -> None:
    src = """
import os

class Runner:
    def join(self, left, right):
        return os.path.join(left, right)
"""
    out = abstract_source(src)
    assert "os.path.join(" in out
    assert "def join(" in out
    assert _exec_and_get(out, 'Runner().join("a", "b")') == "a/b"


def test_unknown_receiver_attr_and_builtin_type_method_excluded() -> None:
    src = """
def split(raw):
    return raw.split(",")

class Cache:
    def __init__(self):
        self._data = {"k": 42}

    def get(self, key):
        return self._data.get(key)

    def fetch_double(self, key):
        return self.get(key) * 2
"""
    out = abstract_source(src)
    # split is accessed on unknown receiver and not a project method -> excluded.
    assert "def split(" in out
    assert ".split(" in out
    # get is a builtin dict method accessed on self._data -> excluded so dict.get works.
    assert "def get(" in out
    assert ".get(" in out
    # fetch_double is a project method not colliding with builtins -> renamed.
    assert "fetch_double" not in out
    assert _exec_and_get(out, 'split("a,b")') == ["a", "b"]
    assert _exec_and_get(out, 'Cache().get("k")') == 42


def test_project_method_on_instance_is_renamed_consistently() -> None:
    src = """
class Counter:
    def __init__(self):
        self.tally = 0

    def bump(self, step=1):
        self.tally += step
        return self.tally

def run_counter():
    c = Counter()
    return c.bump(step=3)
"""
    rewritten, mapping = abstract_sources({"c.py": src})
    assert "bump" in mapping
    assert "tally" in mapping
    assert "step" in mapping
    fn = mapping["run_counter"]
    assert _exec_and_get(rewritten["c.py"], f"{fn}()") == 3


def test_external_callable_kwargs_excluded() -> None:
    src = """
import json

def format_obj(data, indent=2):
    return json.dumps(data, indent=indent)
"""
    rewritten, mapping = abstract_sources({"m.py": src})
    assert "indent" not in mapping
    assert "indent=indent" in rewritten["m.py"]
    fn = mapping["format_obj"]
    assert _exec_and_get(rewritten["m.py"], f'{fn}({{"a": 1}}, indent=2)') == '{\n  "a": 1\n}'


def test_dunder_all_excluded() -> None:
    src = """
__all__ = ["public_fn"]

def public_fn():
    return _private_fn()

def _private_fn():
    return 99
"""
    rewritten, mapping = abstract_sources({"m.py": src})
    assert "public_fn" not in mapping
    assert "_private_fn" in mapping
    assert _exec_and_get(rewritten["m.py"], "public_fn()") == 99


def test_getattr_string_literals_and_slots_excluded() -> None:
    src = """
class Record:
    __slots__ = ("slot_a", "slot_b")

    def __init__(self, a, b):
        self.slot_a = a
        self.slot_b = b

    def read_dynamic(self):
        return getattr(self, "slot_a") + self.slot_b
"""
    rewritten, mapping = abstract_sources({"r.py": src})
    assert "slot_a" not in mapping
    assert "slot_b" not in mapping
    assert "read_dynamic" in mapping
    m = mapping["read_dynamic"]
    assert _exec_and_get(rewritten["r.py"], f"Record(4, 5).{m}()") == 9


def test_pytest_names_and_project_fixtures() -> None:
    src = """
import pytest

@pytest.fixture
def my_fixture():
    return 10

def test_uses_fixtures(my_fixture, tmp_path):
    p = tmp_path / "x.txt"
    p.write_text(str(my_fixture))
    return p.read_text()
"""
    rewritten, mapping = abstract_sources({"test_mod.py": src}, seed=DEFAULT_SEED)
    assert "test_uses_fixtures" not in mapping
    assert "tmp_path" not in mapping
    assert "my_fixture" in mapping
    fx = mapping["my_fixture"]
    assert f"def {fx}():" in rewritten["test_mod.py"]
    assert f"def test_uses_fixtures({fx}, tmp_path):" in rewritten["test_mod.py"]
