from numpy import array
from numpy import float64
from scipy.sparse import diags
from scipy.sparse.linalg import spsolve

from compas.linalg import connectivity_matrix
from compas.linalg import normrow
from compas_tna.diagrams import ForceDiagram  # noqa: F401
from compas_tna.diagrams import FormDiagram
from compas_tna.loads import LoadUpdater

from .diagrams import update_z


def vertical_from_zmax(
    form: FormDiagram,
    zmax: float,
    kmax: int = 100,
    xtol: float = 1e-2,
    rtol: float = 1e-3,
    density: float = 1.0,
    display: bool = False,
) -> tuple[FormDiagram, float]:
    """Scale the form diagram's force densities to reach a target height.

    Parameters
    ----------
    form : FormDiagram
        The form diagram with supports, force densities, and loads already assigned.
    zmax : float
        The target elevation of the highest free vertex.
    kmax : int, optional
        The maximum number of iterations for computing vertical equilibrium
        (the default is 100).
    xtol : float, optional
        Absolute tolerance on the target height. The default is 0.01.
    rtol : float, optional
        Tolerance on the norm of the free vertical residual forces. The default is 0.001.
    density : float, optional
        The density for computation of the self-weight of the thrust network
        (the default is 1.0). Set this to 0.0 to ignore self-weight and only
        consider specified point loads.
    display : bool, optional
        If True, information about the current iteration will be displayed.
        Default is False.

    Returns
    -------
    tuple[FormDiagram, float]
        The form diagram, updated in place, and the force-density scale.

    """
    xtol2 = xtol**2
    # --------------------------------------------------------------------------
    # FormDiagram
    # --------------------------------------------------------------------------
    k_i = form.vertex_index()
    uv_i = form.uv_index()

    vcount = len(form.vertex)
    supports = list(form.supports())
    fixed = [k_i[key] for key in supports]
    free = list(set(range(vcount)) - set(fixed))
    xyz = array(form.vertices_attributes("xyz"), dtype=float64)
    thick = array(form.vertices_attribute("t"), dtype=float64).reshape((-1, 1))
    p = array(form.vertices_attributes(("px", "py", "pz")), dtype=float64)

    edges = list(form.edges_where({"_is_edge": True}))
    q = array(form.edges_attribute("q", keys=edges), dtype=float64).reshape((-1, 1))
    edges = [(k_i[u], k_i[v]) for u, v in edges]

    C = connectivity_matrix(edges, "csr")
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
        Q = diags([q.ravel()], [0])  # type: ignore
        A = Cit.dot(Q).dot(Ci)
        b = p[free, 2] - Cit.dot(Q).dot(Cf).dot(xyz[fixed, 2])
        xyz[free, 2] = spsolve(A, b)
        z = max(xyz[free, 2])
        res2 = (z - zmax) ** 2

        if k > 10:
            if res2 < xtol2:
                break

        scale = scale * (z / zmax)
    # --------------------------------------------------------------------------
    # vertical
    # --------------------------------------------------------------------------
    q = scale * q0
    Q = diags([q.ravel()], [0])  # type: ignore

    update_z(
        xyz,
        Q,
        C,
        p,
        free,
        fixed,
        update_loads,
        tol=rtol,
        kmax=kmax,
        display=display,
    )
    # --------------------------------------------------------------------------
    # update
    # --------------------------------------------------------------------------
    f = q * normrow(C.dot(xyz))
    r = Ct.dot(Q).dot(C).dot(xyz) - p
    # --------------------------------------------------------------------------
    # form
    # --------------------------------------------------------------------------
    for vertex in form.vertices():
        index = k_i[vertex]
        form.vertex_attribute(vertex, "z", xyz[index, 2])
        form.vertex_attributes(vertex, ["_rx", "_ry", "_rz"], r[index])

    for edge in form.edges_where({"_is_edge": True}):
        index = uv_i[edge]  # type: ignore
        form.edge_attributes(edge, ["q", "_f"], [q[index, 0], f[index, 0]])

    return form, scale


def vertical_from_q(
    form: FormDiagram,
    scale: float = 1.0,
    density: float = 1.0,
    kmax: int = 100,
    tol: float = 1e-3,
    display: bool = False,
) -> None:
    r"""Compute vertical equilibrium from the force densities of the independent edges.

    Parameters
    ----------
    form : FormDiagram
        The form diagram with vertex supports, loads, and structural edge force densities assigned.
    scale : float
        The scale of the horizontal forces.
        Default is ``1.0``.
    density : float, optional
        Signed weight per unit volume. The default is 1. Use zero to solve
        with the point loads alone.
    kmax : int, optional
        The maximum number of iterations for computing vertical equilibrium.
        Default is ``100``.
    tol : float
        Tolerance on the norm of the free vertical residual forces.
        Default is ``0.001``.
    display : bool
        Display information about the current iteration.
        Default is ``False``.

    Notes
    -----
    Force density is axial force per unit edge length. When the stored values
    come from a reciprocal diagram, `scale` converts the ratios of corresponding
    edge lengths to force densities used in the vertical solve. A compression-only
    load case uses negative densities with downward loads. The solver stops at the
    residual tolerance or the iteration limit.

    The solve updates free heights, vertex reactions, and axial forces in place.
    The stored force densities and plan coordinates are preserved.

    $$
    \begin{aligned}
    q_i &= scale * \frac{l_{i, force}}{l_{i, form}} \\
        &= \frac{h_{i, form}}{l_{i, form}} \\
        &= \frac{f_{i, thrust}}{l_{i, thrust}}
    \end{aligned}
    $$

    """
    k_i = form.vertex_index()
    uv_i = form.uv_index()

    vcount = form.number_of_vertices()
    supports = list(form.supports())
    fixed = [k_i[key] for key in supports]
    free = list(set(range(vcount)) - set(fixed))
    xyz = array(form.vertices_attributes("xyz"), dtype=float64)
    thick = array(form.vertices_attribute("t"), dtype=float64).reshape((-1, 1))
    p = array(form.vertices_attributes(("px", "py", "pz")), dtype=float64)

    edges = list(form.edges_where({"_is_edge": True}))
    q = array(form.edges_attribute("q", keys=edges), dtype=float64).reshape((-1, 1))
    edges = [(k_i[u], k_i[v]) for u, v in edges]

    C = connectivity_matrix(edges, "csr")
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
    # update forcedensity based on given q[ind]
    # --------------------------------------------------------------------------
    q = scale * q0
    Q = diags([q.ravel()], [0])  # type: ignore
    # --------------------------------------------------------------------------
    # compute vertical
    # --------------------------------------------------------------------------
    update_z(xyz, Q, C, p, free, fixed, update_loads, tol=tol, kmax=kmax, display=display)
    # --------------------------------------------------------------------------
    # update
    # --------------------------------------------------------------------------
    f = q * normrow(C.dot(xyz))
    r = C.transpose().dot(Q).dot(C).dot(xyz) - p
    # --------------------------------------------------------------------------
    # form
    # --------------------------------------------------------------------------
    for vertex in form.vertices():
        index = k_i[vertex]
        form.vertex_attribute(vertex, "z", xyz[index, 2])
        form.vertex_attributes(vertex, ["_rx", "_ry", "_rz"], r[index])

    for edge in form.edges_where({"_is_edge": True}):
        index = uv_i[edge]
        form.edge_attribute(edge, "_f", f[index, 0])
