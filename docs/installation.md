# Installation

## PyPI release

```bash
pip install compas_tna
```

## COMPAS 3 development branch

Use Python 3.12–3.14 and uv. Run these commands from a checkout of
`initiative/compas3-foundations`. The lock selects the verified COMPAS
Core, CGAL, and FD revisions. Building CGAL from source requires a C++
toolchain.

```bash
uv sync --locked
uv run --no-sync pytest tests
```

## Documentation

Build the site from the repository root using the locked docs group:

```bash
uv sync --locked --only-group docs --no-install-project
uv run --no-sync mkdocs build --strict
```
