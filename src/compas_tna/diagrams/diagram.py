from compas.datastructures import Mesh
from compas.geometry import angle_vectors


class Diagram(Mesh):
    """Base diagram implementing attributes shared between the form and force diagram."""

    def corner_vertices(self, tol: float = 160) -> list[int]:
        """Identify the corner vertices on the boundary.

        Parameters
        ----------
        tol : float, optional
            Boundary angle threshold in degrees. Boundary vertices of degree two
            are always included. Other boundary vertices are included when the
            angle between their boundary edges is smaller than this threshold.

        Returns
        -------
        vertices : list[int]
            Corner vertex keys in boundary iteration order.

        """
        vertices = []
        for vertex in self.vertices_on_boundary():
            if self.vertex_degree(vertex) == 2:
                vertices.append(vertex)
            else:
                nbrs = []
                for nbr in self.vertex_neighbors(vertex):
                    if self.is_edge_on_boundary((vertex, nbr)):
                        nbrs.append(nbr)
                u = self.edge_vector((vertex, nbrs[0]))
                v = self.edge_vector((vertex, nbrs[1]))
                if angle_vectors(u, v, deg=True) < tol:
                    vertices.append(vertex)
        return vertices
