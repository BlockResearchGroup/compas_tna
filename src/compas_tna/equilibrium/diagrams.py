import sys
from collections.abc import Callable
from typing import TYPE_CHECKING
from typing import Any
from typing import cast

from numpy import empty_like
from numpy import integer
from numpy.linalg import cond

from compas.linalg import connectivity_matrix
from compas.linalg import dof
from compas.linalg import equilibrium_matrix
from compas.linalg import nonpivots
from compas.linalg import rref
from compas_tna._scipy import SparseMatrix
from compas_tna._scipy import dense_solve
from compas_tna._scipy import least_squares
from compas_tna._scipy import residual_norm
from compas_tna._scipy import sparse_solver
from compas_tna._typing import FloatArray

if TYPE_CHECKING:
    from compas_tna.diagrams import FormDiagram

EPS = 1 / sys.float_info.epsilon


def rot90(xy: FloatArray, zdir: float = 1.0) -> FloatArray:
    temp = empty_like(xy)
    temp[:, 0] = -zdir * xy[:, 1]
    temp[:, 1] = +zdir * xy[:, 0]
    return temp


def apply_bounds(x: FloatArray, xmin: FloatArray, xmax: FloatArray) -> None:
    xsmall = x < xmin
    xbig = x > xmax
    x[xsmall] = xmin[xsmall]
    x[xbig] = xmax[xbig]


def update_z(
    xyz: FloatArray,
    Q: SparseMatrix,
    C: SparseMatrix,
    p: FloatArray,
    free: list[int],
    fixed: list[int],
    updateloads: Callable[[FloatArray, FloatArray], None],
    tol: float = 1e-3,
    kmax: int = 100,
    display: bool = False,
) -> float:
    Ci = C[:, free]
    Cf = C[:, fixed]
    Ct = C.transpose()
    Cit = Ci.transpose()
    A = Cit.dot(Q).dot(Ci)
    A_solve = sparse_solver(A)
    B = Cit.dot(Q).dot(Cf)
    CtQC = Ct.dot(Q).dot(C)

    updateloads(p, xyz)

    residual = 0

    for k in range(kmax):
        if display:
            print(k)

        xyz[free, 2] = A_solve(p[free, 2] - B.dot(xyz[fixed, 2]))

        updateloads(p, xyz)

        r = CtQC.dot(xyz[:, 2]) - p[:, 2]
        residual = residual_norm(r[free])

        if residual < tol:
            break

    return residual


def update_q_from_qind(E: SparseMatrix, q: FloatArray, dep: list[int], ind: list[int]) -> None:
    """Update the full set of force densities using the values of the independent edges.

    Parameters
    ----------
    E
        The equilibrium matrix.
    q
        The force densities of the edges.
    dep
        The indices of the dependent edges.
    ind
        The indices of the independent edges.

    Notes
    -----
    The force densities are modified in-place.
    """
    m = E.shape[0] - len(dep)
    qi = q[ind]
    Ei = E[:, ind]
    Ed = E[:, dep]
    if m > 0:
        Edt = Ed.transpose()
        coefficients = Edt.dot(Ed).toarray()
        b = Edt.dot(Ei).dot(qi)
    else:
        coefficients = Ed.toarray()
        b = Ei.dot(qi)
    if cond(coefficients) > EPS:
        qd = least_squares(-coefficients, b)
    else:
        qd = dense_solve(-coefficients, b)
    q[dep] = qd


def form_count_dof(form: "FormDiagram") -> tuple[integer[Any], integer[Any]]:
    """Count the DOF of the FormDiagram.

    Parameters
    ----------
    form

    Returns
    -------
    tuple[numpy.integer, numpy.integer]
        The number of columns and rows in excess of the equilibrium matrix rank, respectively.

    """
    k2i = form.vertex_index()
    xyz = form.vertices_attributes("xyz")
    fixed = [k2i[key] for key in form.supports()]
    free = list(set(range(form.number_of_vertices())) - set(fixed))
    edges = [(k2i[u], k2i[v]) for u, v in form.edges_where({"_is_edge": True})]
    C = connectivity_matrix(edges)
    E = equilibrium_matrix(C, xyz, free)
    return dof(E)


def form_identify_dof(form: "FormDiagram", **kwargs: Any) -> list[int]:
    k2i = form.vertex_index()
    xyz = form.vertices_attributes("xyz")
    fixed = [k2i[key] for key in form.supports()]
    free = list(set(range(form.number_of_vertices())) - set(fixed))
    edges = [(k2i[u], k2i[v]) for u, v in form.edges_where({"_is_edge": True})]
    C = connectivity_matrix(edges)
    E = equilibrium_matrix(C, xyz, free)
    return nonpivots(cast(FloatArray, rref(E)))
