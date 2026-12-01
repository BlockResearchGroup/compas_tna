from compas_tna.diagrams import FormDiagram
from compas_tna.diagrams.diagram_rectangular import split_intersection_lines


def test_from_meshgrid():
    formdiagram = FormDiagram.from_meshgrid(10, 10)

    assert formdiagram.number_of_faces() == 100


def test_corner_supports():
    formdiagram: FormDiagram = FormDiagram.from_meshgrid(10, 10)  # type: ignore

    corners = list(formdiagram.vertices_where(vertex_degree=2))
    formdiagram.vertices_attribute("is_support", True, keys=corners)

    assert len(list(formdiagram.supports())) == 4


def test_straight_circular_diagonals_split_at_the_intersection() -> None:
    for factory in (FormDiagram.create_circular_radial, FormDiagram.create_circular_radial_spaced):
        form = factory(center=(0.0, 0.0), radius=2.0, n_hoops=2, n_parallels=4, diagonal=True, diagonal_type="straight")

        # Four radial subdivisions meet at the centre. The outer ring of
        # four quadrilaterals each gets one new intersection vertex.
        assert form.number_of_vertices() == 1 + 2 * 4 + 4
        assert form.number_of_faces() == 4 + 4 * 4


def test_crossing_segments_are_split_at_the_core_intersection() -> None:
    lines = [[[-1.0, 0.0, 0.0], [1.0, 0.0, 0.0]], [[0.0, -1.0, 0.0], [0.0, 1.0, 0.0]]]

    pieces = split_intersection_lines(lines)

    assert len(pieces) == 4
    assert all([0.0, 0.0, 0.0] in piece for piece in pieces)
