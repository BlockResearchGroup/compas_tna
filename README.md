# compas_tna

[![GitHub - License](https://img.shields.io/github/license/blockresearchgroup/compas_tna.svg)](https://github.com/blockresearchgroup/compas_tna)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/compas-tna.svg)](https://pypi.python.org/project/compas-tna)
[![PyPI - Latest Release](https://img.shields.io/pypi/v/compas-tna.svg)](https://pypi.python.org/project/compas-tna)
[![DOI](https://zenodo.org/badge/113331502.svg)](https://zenodo.org/badge/latestdoi/113331502)

COMPAS package for Thrust Network Analysis.

## Installation

Stable releases can be installed from PyPI.

```bash
pip install compas_tna
```

To test this COMPAS 3 candidate, use Python 3.12–3.14 and uv from a
checkout of `initiative/compas3-foundations`.
The lockfile selects the verified COMPAS Core, CGAL, and FD revisions.
Installing from the lock can require a C++ toolchain to build CGAL.

```bash
uv sync --locked
uv run --no-sync pytest tests
```

## Upgrading to COMPAS 3

Read the installed version through `compas_tna.__version__` or
`importlib.metadata.version("compas-tna")`. Use explicit paths to your data
or to files in the source checkout's `data/` directory.

TNA form and force diagrams can be added directly to a COMPAS Viewer scene
or to a supported host integration as meshes. The notebooks in `notebooks/`
are historical COMPAS 2 examples.

## Documentation

Start with the [loaded-network tutorial](docs/tutorial.md). To build the
documentation from the repository root:

```bash
uv sync --locked --only-group docs --no-install-project
uv run --no-sync mkdocs build --strict
```

## Questions and Feedback

For questions and feedback, have a look at the [COMPAS Forum](https://forum.compas-framework.org).

## Issues

If you run into problems, please file an issue on the [issue tracker](https://github.com/blockresearchgroup/compas_tna/issues). If we don't know it is broken, we can't fix it...

## Contributing

Guidelines for developers are under construction. However, we always accept contributions in the form of Pull Requests.

## License

`compas_tna` is licensed under the MIT License. See [LICENSE](https://github.com/blockresearchgroup/compas_tna/blob/main/LICENSE), for more information.
