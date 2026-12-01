from importlib.metadata import version
from importlib.util import find_spec

import pytest


def test_initializer_uses_installed_metadata() -> None:
    import compas_tna

    assert compas_tna.__all__ == ["__version__"]
    assert compas_tna.__version__ == version("compas-tna")
    for name in ("HERE", "HOME", "DATA", "DOCS", "TEMP", "get", "__author__", "__email__", "__copyright__", "__license__", "__all_plugins__"):
        assert not hasattr(compas_tna, name)


@pytest.mark.parametrize("module", ["compas_tna.notebook", "compas_tna.rhino", "compas_tna.scene"])
def test_legacy_scene_modules_are_absent(module: str) -> None:
    assert find_spec(module) is None


def test_import_formdiagram() -> None:
    from compas_tna.diagrams import FormDiagram

    assert FormDiagram.__name__ == "FormDiagram"


def test_import_forcediagram() -> None:
    from compas_tna.diagrams import ForceDiagram

    assert ForceDiagram.__name__ == "ForceDiagram"
