from compas.data import json_dumps
from compas.data import json_loads
from compas_tna.diagrams import ForceDiagram
from compas_tna.diagrams import FormDiagram


def test_force_dual_and_compas_json_round_trip():
    form = FormDiagram.from_meshgrid(2, 2)
    supports = set(form.vertices_where(vertex_degree=2))
    form.vertices_attribute("is_support", True, keys=supports)
    form.update_boundaries()

    force = ForceDiagram.from_formdiagram(form)
    force.attributes["scale"] = 3.0
    force.vertex_attribute(next(force.vertices()), "is_fixed", True)
    assert form.dual is force
    assert force.primal is form

    restored_form, restored_force = json_loads(json_dumps([form, force]))
    assert type(restored_form) is FormDiagram
    assert type(restored_force) is ForceDiagram
    assert restored_form.__data__ == form.__data__
    assert restored_force.__data__ == force.__data__
    assert set(restored_form.supports()) == supports
    assert restored_force.attributes["scale"] == 3.0
    assert list(restored_force.fixed()) == list(force.fixed())

    structural_edges = list(restored_form.edges_where(_is_edge=True))
    reciprocal_edges = restored_force.ordered_edges(restored_form)
    assert len(structural_edges) == len(reciprocal_edges) == 12
    for (u, v), (left, right) in zip(structural_edges, reciprocal_edges, strict=True):
        assert restored_form.halfedge[u][v] == left
        assert restored_form.halfedge[v][u] == right
        assert restored_force.has_edge((left, right)) or restored_force.has_edge((right, left))
