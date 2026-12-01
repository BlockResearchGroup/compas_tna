import numpy as np
import pytest

from compas_tna.diagrams import FormDiagram
from compas_tna.envelope import CrossVaultEnvelope
from compas_tna.envelope import MeshEnvelope
from compas_tna.envelope import PavillionVaultEnvelope


@pytest.mark.parametrize(
    ("x_span", "y_span"),
    [
        ((0.0, 10.0), (0.0, 10.0)),
        ((0.0, 10.0), (0.0, 6.0)),
    ],
)
def test_interpolate_middle_mesh_projects_vertically(x_span: tuple[float, float], y_span: tuple[float, float]) -> None:
    analytical = CrossVaultEnvelope(x_span=x_span, y_span=y_span, thickness=0.5, n=10)
    envelope = MeshEnvelope.from_meshes(analytical.intrados, analytical.extrados)

    assert envelope.middle is not None
    assert analytical.middle is not None
    assert envelope.middle.vertices_attributes("xy") == analytical.intrados.vertices_attributes("xy")

    boundary = set(envelope.middle.vertices_on_boundary())
    differences = [
        abs(envelope.middle.vertex_attribute(vertex, "z") - analytical.middle.vertex_attribute(vertex, "z")) for vertex in envelope.middle.vertices() if vertex not in boundary
    ]
    thicknesses = envelope.middle.vertices_attribute("thickness")

    assert sum(differences) / len(differences) < 0.01
    assert min(thicknesses) > 0.0


def test_pavilion_reaction_bounds_follow_support_order() -> None:
    envelope = PavillionVaultEnvelope(thickness=0.6)
    x, y = [0.0, 5.0, 10.0], [0.0, 10.0, 10.0]

    bounds = envelope.compute_bound_react(x, y, fixed=[1, 0])
    derivatives = envelope.compute_bound_react_derivatives(x, y, fixed=[1, 0])

    np.testing.assert_allclose(bounds, [[0.0, 0.3], [0.3, 0.3]])
    np.testing.assert_allclose(derivatives, [[0.0, 0.5], [0.5, 0.5]])


def test_parametric_bounds_write_scalar_elevations() -> None:
    form = FormDiagram.from_vertices_and_faces([[5.0, 5.0, 0.0], [5.1, 5.0, 0.0], [5.0, 5.1, 0.0]], [[0, 1, 2]])
    envelope = CrossVaultEnvelope(thickness=0.5)
    expected_upper, expected_lower = envelope.compute_bounds([5.0, 5.1, 5.0], [5.0, 5.0, 5.1])

    envelope.apply_bounds_to_formdiagram(form)

    assert all(isinstance(value, float) for value in form.vertices_attribute("ub"))
    np.testing.assert_allclose(form.vertices_attribute("ub"), expected_upper.ravel())
    np.testing.assert_allclose(form.vertices_attribute("lb"), expected_lower.ravel())


def test_cross_vault_bound_derivatives_use_scalar_elevations() -> None:
    envelope = CrossVaultEnvelope(thickness=0.5)
    x, y = [6.0, 8.0], [8.0, 6.0]
    outer_radius, inner_radius = 5.25, 4.75
    upper_height = (outer_radius**2 - 1.0) ** 0.5
    lower_height = (inner_radius**2 - 1.0) ** 0.5

    dub, dlb, dub_dx, dub_dy, dlb_dx, dlb_dy = envelope.compute_bounds_derivatives(x, y)

    np.testing.assert_allclose(dub, [[0.5 * outer_radius / upper_height]] * 2)
    np.testing.assert_allclose(dlb, [[-0.5 * inner_radius / lower_height]] * 2)
    np.testing.assert_allclose(dub_dx, np.diag([-1.0 / upper_height, 0.0]))
    np.testing.assert_allclose(dub_dy, np.diag([0.0, -1.0 / upper_height]))
    np.testing.assert_allclose(dlb_dx, np.diag([-1.0 / lower_height, 0.0]))
    np.testing.assert_allclose(dlb_dy, np.diag([0.0, -1.0 / lower_height]))
