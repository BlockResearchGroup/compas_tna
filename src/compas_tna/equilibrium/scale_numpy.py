import sys
from typing import Any
from typing import cast

from numpy import array
from numpy import float64

from compas.linalg import connectivity_matrix
from compas.linalg import normrow
from compas_tna._scipy import SparseMatrix
from compas_tna._scipy import diagonal
from compas_tna._scipy import sparse_solve
from compas_tna.diagrams import FormDiagram
from compas_tna.loads import LoadUpdater

from .diagrams import update_z

EPS = 1 / sys.float_info.epsilon


def scale_from_target(
    form: FormDiagram,
    zmax: float,
    kmax: int = 100,
    xtol: float = 1e-2,
    rtol: float = 1e-3,
    density: float = 1.0,
    display: bool = False,
) -> float:
    """Scale the form diagram's force densities to reach a target height.

    Parameters
    ----------
    form
        The form diagram
    zmax
        Target elevation of the highest free vertex.
    kmax
        The maximum number of iterations for computing vertical equilibrium
        (the default is 100).
    xtol
        Absolute tolerance for the target height.
    rtol
        Tolerance on the norm of the free vertical residual forces.
    density
        The density for computation of the self-weight of the thrust network
        (the default is 1.0). Set this to 0.0 to ignore self-weight and only
        consider specified point loads.
    display
        If True, information about the current iteration will be displayed.

    Returns
    -------
    float
        The scale of the forcedensities.

    """
    xtol2 = xtol**2
    # --------------------------------------------------------------------------
    # FormDiagram
    # --------------------------------------------------------------------------
    k_i = form.vertex_index()
    uv_i = form.uv_index()
    vcount = len(form.vertex)
    supports = list(form.supports())
    fixed = list(form.fixed())
    fixed = set(supports + fixed)
    fixed = [k_i[key] for key in fixed]
    free = list(set(range(vcount)) - set(fixed))
    edges = [(k_i[u], k_i[v]) for u, v in form.edges_where({"is_edge": True})]
    xyz = array(form.vertices_attributes("xyz"), dtype=float64)
    thick = array(form.vertices_attribute("t"), dtype=float64).reshape((-1, 1))
    p = array(form.vertices_attributes(("px", "py", "pz")), dtype=float64)
    q = [attr.get("q", 1.0) for key, attr in form.edges_where({"is_edge": True}, True)]  # type: ignore
    q = array(q, dtype=float64).reshape((-1, 1))
    C = cast(SparseMatrix, connectivity_matrix(edges, "csr"))
    Ci = C[:, free]
    Cf = C[:, fixed]
    Cit = Ci.transpose()
    Ct = C.transpose()
    # --------------------------------------------------------------------------
    # original data
    # --------------------------------------------------------------------------
    p0 = array(p, copy=True)
    q0 = array(q, copy=True)
    # --------------------------------------------------------------------------
    # load updater
    # --------------------------------------------------------------------------
    update_loads = LoadUpdater(form, p0, thickness=thick, density=density)  # type: ignore
    # --------------------------------------------------------------------------
    # scale to zmax
    # note that zmax should not exceed scale * diagonal
    # --------------------------------------------------------------------------
    scale = 1.0

    for k in range(kmax):
        if display:
            print(k)

        update_loads(p, xyz)

        q = scale * q0
        weights = diagonal(q)
        A = Cit.dot(weights).dot(Ci)
        b = p[free, 2] - Cit.dot(weights).dot(Cf).dot(xyz[fixed, 2])
        xyz[free, 2] = sparse_solve(A, b)
        z = max(xyz[free, 2])
        res2 = (z - zmax) ** 2

        if res2 < xtol2:
            break

        scale = scale * (z / zmax)
    # --------------------------------------------------------------------------
    # vertical
    # --------------------------------------------------------------------------
    q = scale * q0
    weights = diagonal(q)

    _ = update_z(xyz, weights, C, p, free, fixed, update_loads, tol=rtol, kmax=kmax, display=display)
    # --------------------------------------------------------------------------
    # update
    # --------------------------------------------------------------------------
    l = normrow(C.dot(xyz))  # noqa: E741
    f = q * l
    r = Ct.dot(weights).dot(C).dot(xyz) - p
    # --------------------------------------------------------------------------
    # form
    # --------------------------------------------------------------------------
    attr: dict[str, Any]
    for key, attr in form.vertices(True):  # type: ignore
        index = k_i[key]
        attr["z"] = xyz[index, 2]
        attr["_rx"] = r[index, 0]
        attr["_ry"] = r[index, 1]
        attr["_rz"] = r[index, 2]
    for key, attr in form.edges_where({"is_edge": True}, True):  # type: ignore
        index = uv_i[key]  # type: ignore
        attr["_f"] = f[index, 0]

    return scale
