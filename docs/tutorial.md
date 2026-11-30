# Tutorial

## Loaded network

This example solves vertical equilibrium for a four-spoke form diagram.
The four outer vertices are supports. The centre carries a downward point
load of 4 force units and each spoke has a compressive force density of
`-1`. The surrounding edges close the mesh faces, so they are excluded from
the structural network. Self-weight is disabled to isolate the point load.

Run the example from the repository root after the [locked installation](installation.md#compas-3-development-branch):

```bash
uv run --no-sync python docs/examples/loaded_network.py
```

```python
--8<-- "docs/examples/loaded_network.py"
```

The solver updates the form diagram in place. It places the free vertex at
height 1 and returns four vertical support reactions of 1 through the form
diagram's reaction attributes. To solve for a target height, use
`vertical_from_zmax`. To derive force densities from a form and force
diagram, solve for horizontal equilibrium first. See the
[equilibrium reference](api/compas_tna.equilibrium.md).

The notebooks in `notebooks/` illustrate the earlier COMPAS 2 workflow.
