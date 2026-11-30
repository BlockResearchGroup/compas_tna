from importlib.metadata import version
from importlib.util import find_spec

import pytest


def test_initializer_uses_installed_metadata():
    import compas_tna

    assert compas_tna.__all__ == ["__version__"]
    assert compas_tna.__version__ == version("compas-tna")
    for name in ("HERE", "HOME", "DATA", "DOCS", "TEMP", "get", "__author__", "__email__", "__copyright__", "__license__", "__all_plugins__"):
        assert not hasattr(compas_tna, name)


@pytest.mark.parametrize("module", ["compas_tna.notebook", "compas_tna.rhino", "compas_tna.scene"])
def test_legacy_scene_modules_are_absent(module):
    assert find_spec(module) is None


def test_import_formdiagram():
    from compas_tna.diagrams import FormDiagram  # noqa: F401


def test_import_forcediagram():
    from compas_tna.diagrams import ForceDiagram  # noqa: F401
