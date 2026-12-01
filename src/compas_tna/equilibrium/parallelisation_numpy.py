import sys
from collections.abc import Sequence

from numpy.linalg import cond

from compas.linalg import normrow
from compas_tna._scipy import SparseMatrix
from compas_tna._scipy import cholesky_solve
from compas_tna._scipy import least_squares
from compas_tna._scipy import sparse_solver
from compas_tna._typing import FloatArray

EPS = 1 / sys.float_info.epsilon


def parallelise(A: FloatArray, x: FloatArray, b: FloatArray, known: list[int]) -> FloatArray:
    r"""Solve a system of linear equations with part of solution known.

    Parameters
    ----------
    A
        Coefficient matrix represented as an (m x n) array.
    b
        Right-hand-side represented as an (m x 1) array.
    x
        Unknowns/knowns represented as an (n x 1) array.
    known
        The indices of the known elements of ``x``.

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        The (n, 1) solution with the known entries preserved.

    Notes
    -----
    Computes the solution of the system of linear equations.

    $$\mathbf{A} \mathbf{x} = \mathbf{b}$$

    Examples
    --------
    >>> C = connectivity_matrix(form)
    >>> Q = diags([form.q()], [0])
    >>> xy = form.xy()
    >>> uv = C.dot(xy)
    >>> C_dual = connectivity_matrix(force)
    >>> xy_dual = force.xy()
    >>> known_dual = [index for index, vertex in enumerate(force.vertices()) if force.vertex_attribute(vertex, "is_fixed")]
    >>> parallelise(C_dual.T.dot(C_dual), C_dual.T.dot(Q).dot(uv), xy_dual, known_dual)

    """
    unknown = list(set(range(x.shape[0])) - set(known))
    A11 = A[unknown, :][:, unknown]
    A12 = A[unknown, :][:, known]
    b = b[unknown] - A12.dot(x[known])
    if cond(A11) < EPS:
        x[unknown] = cholesky_solve(A11, b)
        return x
    x[unknown] = least_squares(A11, b)
    return x


def parallelise_sparse(A: SparseMatrix, B: FloatArray, X: FloatArray, known: list[int]) -> FloatArray:
    """Solve for the unknown coordinates."""
    unknown = list(set(range(X.shape[0])) - set(known))
    if not unknown:
        return X
    A11 = A[unknown, :][:, unknown]
    A12 = A[unknown, :][:, known]
    b = B[unknown] - A12.dot(X[known])
    X[unknown] = sparse_solver(A11)(b)
    return X


def parallelise_nodal(
    xy: FloatArray,
    C: SparseMatrix,
    targets: FloatArray,
    i_nbrs: dict[int, list[int]],
    ij_e: dict[tuple[int, int], int],
    fixed: Sequence[int] | None = None,
    kmax: int = 100,
    lmin: FloatArray | None = None,
    lmax: FloatArray | None = None,
) -> None:
    fixed_vertices = set(fixed or [])

    n = xy.shape[0]

    for _ in range(kmax):
        xy0 = xy.copy()
        uv = C.dot(xy)
        l = normrow(uv)  # noqa: E741

        if lmin is not None and lmax is not None:
            apply_bounds(l, lmin, lmax)

        for j in range(n):
            if j in fixed_vertices:
                continue

            nbrs = i_nbrs[j]
            xy[j, :] = 0.0

            for i in nbrs:
                if (i, j) in ij_e:
                    e = ij_e[(i, j)]
                    t = targets[e]
                elif (j, i) in ij_e:
                    e = ij_e[(j, i)]
                    t = -targets[e]
                else:
                    continue

                xy[j] += xy0[i] + l[e, 0] * t

            # add damping factor?
            xy[j] /= len(nbrs)

        for i, j in ij_e:
            e = ij_e[(i, j)]

            if l[e, 0] == 0.0:
                a = xy[i]
                b = xy[j]
                c = 0.5 * (a + b)
                xy[i] = c[:]
                xy[j] = c[:]


def apply_bounds(x: FloatArray, xmin: FloatArray, xmax: FloatArray) -> None:
    xsmall = x < xmin
    xbig = x > xmax
    x[xsmall] = xmin[xsmall]
    x[xbig] = xmax[xbig]
