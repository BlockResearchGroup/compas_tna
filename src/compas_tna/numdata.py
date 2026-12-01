import numpy as np
import scipy.sparse as sps

from compas.linalg import connectivity_matrix
from compas_tna._typing import FloatArray
from compas_tna.diagrams import FormDiagram


class FormDiagramNumData:
    """Cache a form diagram's numerical data in vertex and structural edge order.

    Rebuild the cache if topology, support flags, or source attributes change.
    """

    def __init__(self, formdiagram: FormDiagram) -> None:
        self.formdiagram = formdiagram
        self.vertex_index = self.formdiagram.vertex_index()
        self.edge_index = self.formdiagram.uv_index()
        # numerical cache
        self._xyz: FloatArray | None = None
        self._p: FloatArray | None = None
        self._t: FloatArray | None = None
        self._fixed: list[int] | None = None
        self._free: list[int] | None = None
        self._constrained = None
        self._thickness = None
        self._uv: list[tuple[int, int]] | None = None
        self._ij: list[tuple[int, int]] | None = None
        self._connectivity: sps.csr_matrix | None = None
        self._q: FloatArray | None = None
        self._f: FloatArray | None = None
        self._r: FloatArray | None = None

    def update_formdiagram(self) -> None:
        """Write elevations, reactions, force densities, and axial forces back."""
        for vertex in self.formdiagram.vertices():
            index = self.vertex_index[vertex]
            self.formdiagram.vertex_attribute(vertex, "z", self.xyz[index, 2])
            self.formdiagram.vertex_attributes(vertex, ["_rx", "_ry", "_rz"], self.r[index])

        for edge in self.formdiagram.edges_where({"_is_edge": True}):
            index = self.edge_index[edge]  # type: ignore
            self.formdiagram.edge_attributes(edge, ["q", "_f"], [self.q[index, 0], self.f[index, 0]])

    @property
    def xyz(self) -> FloatArray:
        """Vertex coordinates as an (n, 3) array."""
        if self._xyz is None:
            self._xyz = np.array(self.formdiagram.vertices_attributes("xyz"), dtype=np.float64)
        return self._xyz

    @property
    def p(self) -> FloatArray:
        """Vertex loads as an (n, 3) array."""
        if self._p is None:
            self._p = np.array(self.formdiagram.vertices_attributes(("px", "py", "pz")), dtype=np.float64)
        return self._p

    @property
    def t(self) -> FloatArray:
        """Vertex thicknesses as an (n,) array."""
        if self._t is None:
            self._t = np.array(self.formdiagram.vertices_attribute("t"), dtype=np.float64)
        return self._t

    @property
    def fixed(self) -> list[int]:
        """Vertex array indices of the supports."""
        if self._fixed is None:
            self._fixed = [self.vertex_index[vertex] for vertex in self.formdiagram.supports()]
        return self._fixed

    @property
    def free(self) -> list[int]:
        """Vertex array indices of the free nodes."""
        if self._free is None:
            self._free = list(set(range(self.xyz.shape[0])) - set(self.fixed))
        return self._free

    @property
    def uv(self) -> list[tuple[int, int]]:
        """Structural edge key pairs in form diagram order."""
        if self._uv is None:
            self._uv = list(self.formdiagram.edges_where({"_is_edge": True}))
        return self._uv

    @property
    def ij(self) -> list[tuple[int, int]]:
        """Structural edge endpoints as vertex array indices."""
        if self._ij is None:
            self._ij = [(self.vertex_index[u], self.vertex_index[v]) for u, v in self.uv]
        return self._ij

    @property
    def C(self) -> sps.csr_matrix:
        """Connectivity matrix with one row per structural edge."""
        if self._connectivity is None:
            self._connectivity = connectivity_matrix(self.ij, "csr")
        return self._connectivity

    @property
    def q(self) -> FloatArray:
        """Structural edge force densities as an (m, 1) array."""
        if self._q is None:
            self._q = np.array(self.formdiagram.edges_attribute("q", keys=self.uv), dtype=np.float64).reshape((-1, 1))
        return self._q

    @property
    def f(self) -> FloatArray:
        """Structural edge axial forces as an (m, 1) array, initially zero."""
        if self._f is None:
            self._f = np.zeros_like(self.q)
        return self._f

    @property
    def r(self) -> FloatArray:
        """Vertex reactions as an (n, 3) array, initially zero."""
        if self._r is None:
            self._r = np.zeros_like(self.xyz)
        return self._r

    # =============================================================================
    # Not cached
    # =============================================================================

    @property
    def Q(self) -> sps.spmatrix:
        """Diagonal matrix of structural edge force densities."""
        return sps.diags([self.q.ravel()], [0])  # type: ignore

    @property
    def CitQCi(self) -> None:
        """Placeholder for the free-vertex block. Currently returns `None`."""
        pass

    @property
    def CitQCf(self) -> None:
        """Placeholder for the free-to-fixed block. Currently returns `None`."""
        pass

    @property
    def CtQC(self) -> None:
        """Placeholder for the equilibrium matrix. Currently returns `None`."""
        pass
