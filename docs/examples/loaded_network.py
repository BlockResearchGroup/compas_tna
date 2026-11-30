from compas_tna.diagrams import FormDiagram
from compas_tna.equilibrium import vertical_from_q

# ==============================================================================
# Form diagram and loads
# ==============================================================================

vertices = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0]]
faces = [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1]]
supports = [1, 2, 3, 4]

form = FormDiagram.from_vertices_and_faces(vertices, faces)
form.vertices_attribute("is_support", True, keys=supports)
form.vertex_attribute(0, "pz", -4.0)

for edge in form.edges():
    form.edge_attribute(edge, "_is_edge", 0 in edge)
    form.edge_attribute(edge, "q", -1.0)

# ==============================================================================
# Vertical equilibrium
# ==============================================================================

vertical_from_q(form, density=0.0)

# ==============================================================================
# Results
# ==============================================================================

reactions = form.vertices_attribute("_rz", keys=supports)
print(f"Free-vertex height: {form.vertex_attribute(0, 'z'):.3f}")
print("Vertical support reactions:", ", ".join(f"{reaction:.3f}" for reaction in reactions))
