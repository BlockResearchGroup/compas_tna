from importlib import import_module
from inspect import getdoc
from inspect import isclass
from inspect import isfunction
from inspect import signature
from typing import get_type_hints

import pytest


def public_methods(cls):
    for name, member in vars(cls).items():
        if name.startswith("_") and name not in {"__init__", "__call__"}:
            continue
        if isinstance(member, (classmethod, staticmethod)):
            member = member.__func__
        if isinstance(member, property):
            member = member.fget
        if isfunction(member):
            yield member


@pytest.mark.parametrize("section", ["diagrams", "envelope", "equilibrium", "loads"])
def test_public_reference_has_resolvable_annotations_and_docstrings(section):
    module = import_module(f"compas_tna.{section}")
    for name in module.__all__:
        export = getattr(module, name)
        assert getdoc(export), f"{module.__name__}.{name}"
        functions = public_methods(export) if isclass(export) else (export,)
        for function in functions:
            hints = get_type_hints(function)
            expected = (set(signature(function).parameters) - {"self", "cls"}) | {"return"}
            assert not (expected - hints.keys()), f"{function.__qualname__} is missing annotations"
            if function.__name__ != "__init__":
                assert getdoc(function), f"{function.__qualname__} is missing a docstring"
