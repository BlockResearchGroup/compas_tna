import re
from collections.abc import Iterator
from importlib import import_module
from inspect import getdoc
from inspect import isclass
from inspect import isfunction
from inspect import signature
from types import FunctionType
from typing import get_type_hints

import pytest


def public_methods(cls: type) -> Iterator[FunctionType]:
    for name, member in vars(cls).items():
        if name.startswith("_") and name not in {"__init__", "__call__"}:
            continue
        if isinstance(member, (classmethod, staticmethod)):
            member = getattr(cls, name).__func__ if isinstance(member, classmethod) else getattr(cls, name)
        if isinstance(member, property):
            member = member.fget
        if isfunction(member):
            yield member


def check_parameter_docs(doc: str, hints: dict[str, object], name: str) -> None:
    sections = re.split(r"^([A-Z][A-Za-z ]+)\n-+\n", doc, flags=re.MULTILINE)
    for heading, body in zip(sections[1::2], sections[2::2]):
        if heading not in {"Parameters", "Other Parameters"}:
            continue
        for field in re.findall(r"^(\*{0,2}\w+(?:,\s*\*{0,2}\w+)*)\s*:", body, re.MULTILINE):
            repeated = {parameter.strip().lstrip("*") for parameter in field.split(",")} & hints.keys()
            assert not repeated, f"{name} repeats types for {sorted(repeated)}"


@pytest.mark.parametrize("section", ["diagrams", "envelope", "equilibrium", "loads"])
def test_public_reference_has_resolvable_annotations_and_docstrings(section: str) -> None:
    module = import_module(f"compas_tna.{section}")
    for name in module.__all__:
        export = getattr(module, name)
        export_doc = getdoc(export)
        assert export_doc, f"{module.__name__}.{name}"
        functions = public_methods(export) if isclass(export) else (export,)
        for function in functions:
            hints = get_type_hints(function)
            expected = (set(signature(function).parameters) - {"self", "cls"}) | {"return"}
            assert not (expected - hints.keys()), f"{function.__qualname__} is missing annotations"
            doc = export_doc if function.__name__ == "__init__" else getdoc(function)
            assert doc, f"{function.__qualname__} is missing a docstring"
            check_parameter_docs(doc, hints, function.__qualname__)
