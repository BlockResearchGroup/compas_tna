from collections.abc import Callable

import numpy as np
import pytest

from compas_tna.diagrams import ForceDiagram
from compas_tna.diagrams import FormDiagram
from compas_tna.equilibrium import horizontal_nodal
from compas_tna.equilibrium import horizontal_nodal_numpy
from compas_tna.equilibrium import horizontal_numpy
from compas_tna.equilibrium import relax_boundary_openings
from compas_tna.equilibrium import vertical_from_q
from compas_tna.equilibrium import vertical_from_zmax


def test_relax_boundary_openings_reaches_loaded_equilibrium() -> None:
    form = FormDiagram.from_vertices_and_faces(
        [[1, 1, 0], [0, 0, 0], [4, 0, 0]],
        [[0, 1, 2]],
    )
    form.edge_attribute((0, 1), "q", 1)
    form.edge_attribute((0, 2), "q", 3)
    form.vertex_attribute(0, "pz", -4)

    assert relax_boundary_openings(form, fixed=[1, 2]) is form
    np.testing.assert_allclose(form.vertex_coordinates(0), [3, 0, -1], rtol=0, atol=1e-12)
    np.testing.assert_allclose(form.vertex_coordinates(1), [0, 0, 0], rtol=0, atol=1e-12)
    np.testing.assert_allclose(form.vertex_coordinates(2), [4, 0, 0], rtol=0, atol=1e-12)


@pytest.fixture
def four_spoke_form() -> FormDiagram:
    form = FormDiagram.from_vertices_and_faces(
        [[0, 0, 0], [1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0]],
        [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1]],
    )
    form.vertices_attribute("is_support", True, keys=[1, 2, 3, 4])
    form.vertex_attribute(0, "pz", -4)
    for edge in form.edges():
        form.edge_attribute(edge, "_is_edge", 0 in edge)
        form.edge_attribute(edge, "q", -1)
    return form


@pytest.mark.parametrize("solver", [horizontal_numpy, horizontal_nodal, horizontal_nodal_numpy])
def test_horizontal_equilibrium_makes_force_diagram_reciprocal(
    four_spoke_form: FormDiagram,
    solver: Callable[..., None | tuple[FormDiagram, ForceDiagram]],
) -> None:
    form = four_spoke_form
    force = ForceDiagram.from_formdiagram(form)
    form_edges = list(form.edges_where(_is_edge=True))
    force_edges = force.ordered_edges(form)
    form_xy = np.asarray(form.vertices_attributes("xy"))
    form_vectors = np.array([form_xy[v] - form_xy[u] for u, v in form_edges])

    # Shear the dual so it starts out of equilibrium.
    for key in force.vertices():
        x, y = force.vertex_attributes(key, "xy")
        force.vertex_attribute(key, "x", x + 0.15 * y)
    force_xy = np.asarray(force.vertices_attributes("xy"))
    force_index = force.vertex_index()
    initial_vectors = np.array([force_xy[force_index[v]] - force_xy[force_index[u]] for u, v in force_edges])
    assert np.max(np.abs(np.sum(form_vectors * initial_vectors, axis=1))) > 0.09

    solver(form, force, alpha=100, kmax=100)

    np.testing.assert_allclose(form.vertices_attributes("xy"), form_xy, rtol=0, atol=1e-12)
    force_xy = np.asarray(force.vertices_attributes("xy"))
    force_vectors = np.array([force_xy[force_index[v]] - force_xy[force_index[u]] for u, v in force_edges])
    force_lengths = np.linalg.norm(force_vectors, axis=1)
    assert np.all(force_lengths > 0.6)
    np.testing.assert_allclose(np.sum(form_vectors * force_vectors, axis=1), 0, rtol=0, atol=1e-12)
    np.testing.assert_allclose(form.edges_attribute("q", keys=form_edges), force_lengths, rtol=0, atol=1e-12)


@pytest.mark.parametrize("zmax", [None, 2.0], ids=["force-densities", "target-height"])
def test_vertical_equilibrium_balances_point_load(four_spoke_form: FormDiagram, zmax: float | None) -> None:
    form = four_spoke_form
    supports = list(form.supports())
    support_xyz = np.asarray(form.vertices_attributes("xyz", keys=supports))

    if zmax is None:
        vertical_from_q(form, density=0)
        height, scale = 1.0, 1.0
    else:
        result, scale = vertical_from_zmax(form, zmax=zmax, density=0)
        assert result is form
        assert scale == pytest.approx(0.5)
        height = zmax

    np.testing.assert_allclose(form.vertex_coordinates(0), [0, 0, height], rtol=0, atol=1e-12)
    np.testing.assert_allclose(form.vertices_attributes("xyz", keys=supports), support_xyz, rtol=0, atol=1e-12)
    np.testing.assert_allclose(form.vertex_attributes(0, ["_rx", "_ry", "_rz"]), 0, rtol=0, atol=1e-12)
    np.testing.assert_allclose(form.vertices_attribute("_rz", keys=supports), 1, rtol=0, atol=1e-12)
    for edge in form.edges_where(_is_edge=True):
        assert form.edge_attribute(edge, "q") == pytest.approx(-scale)
        assert form.edge_attribute(edge, "_f") == pytest.approx(-scale * np.hypot(1, height))
