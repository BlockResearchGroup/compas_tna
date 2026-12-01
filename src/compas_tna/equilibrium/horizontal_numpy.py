from typing import Any
from typing import cast

from numpy import array
from numpy import float64
from numpy import where

from compas.geometry import angle_vectors_xy
from compas.linalg import connectivity_matrix
from compas.linalg import normalizerow
from compas.linalg import normrow
from compas_tna._scipy import SparseMatrix
from compas_tna.diagrams import ForceDiagram
from compas_tna.diagrams import FormDiagram

from .diagrams import apply_bounds
from .diagrams import rot90
from .parallelisation_numpy import parallelise_nodal
from .parallelisation_numpy import parallelise_sparse


def horizontal_numpy(
    form: FormDiagram,
    force: ForceDiagram,
    alpha: float = 100.0,
    kmax: int = 100,
) -> tuple[FormDiagram, ForceDiagram]:
    r"""Compute horizontal equilibrium.

    Parameters
    ----------
    form
        The form diagram.
    force
        The force diagram.
    alpha
        Weighting factor for computation of the target vectors (the default is
        100.0, which implies that the target vectors are the edges of the form diagram).
        If 0.0, the target vectors are the edges of the force diagram.
    kmax
        Maximum number of iterations (the default is 100).

    Returns
    -------
    tuple[FormDiagram, ForceDiagram]
        The form and force diagrams, updated in place.

    Notes
    -----
    This implementation is based on the following formulation

    $$
    \mathbf{C}^{T} \mathbf{C} \mathbf{xy} = \mathbf{C}^{T} \mathbf{t}
    $$

    Here $\mathbf{C}$ is the connectivity matrix and $\mathbf{t}$ is the
    array of target vectors.

    """
    # --------------------------------------------------------------------------
    # alpha == 1 : form diagram fixed
    # alpha == 0 : force diagram fixed
    # --------------------------------------------------------------------------
    alpha = max(0.0, min(1.0, float(alpha) / 100.0))
    # --------------------------------------------------------------------------
    # form diagram
    # --------------------------------------------------------------------------
    k_i = form.vertex_index()
    uv_i = form.uv_index()
    fixed = set(list(form.supports()) + list(form.fixed()))
    fixed = [k_i[key] for key in fixed]
    xy = array(form.vertices_attributes("xy"), dtype=float64)

    edges = list(form.edges_where({"_is_edge": True}))
    lmin = array(form.edges_attribute("lmin", keys=edges), dtype=float64).reshape((-1, 1))
    lmax = array(form.edges_attribute("lmax", keys=edges), dtype=float64).reshape((-1, 1))
    hmin = array(form.edges_attribute("hmin", keys=edges), dtype=float64).reshape((-1, 1))
    hmax = array(form.edges_attribute("hmax", keys=edges), dtype=float64).reshape((-1, 1))
    edges = [[k_i[u], k_i[v]] for u, v in edges]

    C = cast(SparseMatrix, connectivity_matrix(edges, "csr"))
    Ct = C.transpose()
    CtC = Ct.dot(C)
    # --------------------------------------------------------------------------
    # force diagram
    # --------------------------------------------------------------------------
    _k_i = force.vertex_index()
    # Prepared form diagrams have two incident faces per structural edge.
    _uv_i = cast(dict[tuple[int, int], int], force.uv_index(form=form))
    _fixed = list(force.fixed())
    _fixed = [_k_i[key] for key in _fixed]
    _fixed = _fixed or [0]
    _xy = array(force.vertices_attributes("xy"), dtype=float64)

    _edges = force.ordered_edges(form)
    _lmin = array(force.edges_attribute("lmin", keys=_edges), dtype=float64).reshape((-1, 1))
    _lmax = array(force.edges_attribute("lmax", keys=_edges), dtype=float64).reshape((-1, 1))
    _edges = [[_k_i[u], _k_i[v]] for u, v in _edges]

    _C = cast(SparseMatrix, connectivity_matrix(_edges, "csr"))
    _Ct = _C.transpose()
    _Ct_C = _Ct.dot(_C)

    scale = force.attributes.get("scale", 1.0)
    # --------------------------------------------------------------------------
    # rotate force diagram to make it parallel to the form diagram
    # use CCW direction (opposite of cycle direction)
    # --------------------------------------------------------------------------
    _xy[:] = rot90(_xy, +1.0)
    # --------------------------------------------------------------------------
    # make the diagrams parallel to a target vector
    # that is the (alpha) weighted average of the directions of corresponding
    # edges of the two diagrams
    # --------------------------------------------------------------------------
    uv = C.dot(xy)
    _uv = _C.dot(_xy)
    l = normrow(uv)  # noqa: E741
    _l = normrow(_uv)
    t = alpha * normalizerow(uv) + (1 - alpha) * normalizerow(_uv)
    # proper bounds
    hmin /= scale
    hmax /= scale
    _lmin = where(hmin > _lmin, hmin, _lmin)
    _lmax = where(hmax < _lmax, hmax, _lmax)
    # parallelise
    # add the outer loop to the parallelise function
    for _ in range(kmax):
        # apply length bounds
        apply_bounds(l, lmin, lmax)
        apply_bounds(_l, _lmin, _lmax)
        if alpha != 1.0:
            # if emphasis is not entirely on the form
            # update the form diagram
            xy = parallelise_sparse(CtC, Ct.dot(l * t), xy, fixed)
            uv = C.dot(xy)
            l = normrow(uv)  # noqa: E741
        if alpha != 0.0:
            # if emphasis is not entirely on the force
            # update the force diagram
            _xy = parallelise_sparse(_Ct_C, _Ct.dot(_l * t), _xy, _fixed)
            _uv = _C.dot(_xy)
            _l = normrow(_uv)
    # --------------------------------------------------------------------------
    # compute the force densities
    # --------------------------------------------------------------------------
    f = _l
    q = (f / l).astype(float64)
    # --------------------------------------------------------------------------
    # rotate the force diagram 90 degrees in CW direction
    # this way the relation between the two diagrams is easier to read
    # --------------------------------------------------------------------------
    _xy[:] = rot90(_xy, -1.0)
    # --------------------------------------------------------------------------
    # angle deviations
    # note that this does not account for flipped edges!
    # --------------------------------------------------------------------------
    a = [angle_vectors_xy(uv[i], _uv[i], deg=True) for i in range(len(edges))]
    # --------------------------------------------------------------------------
    # update form
    # --------------------------------------------------------------------------
    attr: dict[str, Any]
    for key, attr in form.vertices(data=True):  # type: ignore
        i = k_i[key]
        attr["x"] = xy[i, 0]
        attr["y"] = xy[i, 1]
    for (u, v), attr in form.edges_where({"_is_edge": True}, True):  # type: ignore
        i = uv_i[(u, v)]  # type: ignore
        attr["q"] = q[i, 0]
        attr["_f"] = f[i, 0]
        attr["_l"] = l[i, 0]
        attr["_a"] = a[i]
    # --------------------------------------------------------------------------
    # update force
    # --------------------------------------------------------------------------
    for key, attr in force.vertices(True):  # type: ignore
        i = _k_i[key]
        attr["x"] = _xy[i, 0]
        attr["y"] = _xy[i, 1]
    for (u, v), attr in force.edges(True):  # type: ignore
        if (u, v) in _uv_i:
            i = _uv_i[(u, v)]  # type: ignore
        else:
            i = _uv_i[(v, u)]  # type: ignore
        attr["_l"] = _l[i, 0]
        attr["_a"] = a[i]
    # --------------------------------------------------------------------------
    # return to make rpc compatible
    # --------------------------------------------------------------------------
    return form, force


def horizontal_nodal_numpy(
    form: FormDiagram,
    force: ForceDiagram,
    alpha: float = 100,
    kmax: int = 100,
) -> tuple[FormDiagram, ForceDiagram]:
    """Compute horizontal equilibrium using a node-per-node approach.

    Parameters
    ----------
    form
        The form diagram.
    force
        The force diagram.
    alpha
        Weighting factor for computation of the target vectors (the default is
        100.0, which implies that the target vectors are the edges of the form diagram).
        If 0.0, the target vectors are the edges of the force diagram.
    kmax
        Maximum number of iterations (the default is 100).

    Returns
    -------
    tuple[FormDiagram, ForceDiagram]
        The form and force diagrams, updated in place.

    """
    alpha = float(alpha) / 100.0
    alpha = max(0.0, min(1.0, alpha))
    # --------------------------------------------------------------------------
    # form diagram
    # --------------------------------------------------------------------------
    k_i = form.vertex_index()
    uv_i = form.uv_index()
    i_nbrs = {k_i[key]: [k_i[nbr] for nbr in form.vertex_neighbors(key)] for key in form.vertices()}
    ij_e = {(k_i[u], k_i[v]): index for (u, v), index in iter(uv_i.items())}
    fixed = set(list(form.supports()) + list(form.fixed()))
    fixed = [k_i[key] for key in fixed]
    edges = [[k_i[u], k_i[v]] for u, v in form.edges_where({"_is_edge": True})]
    lmin = array(
        [attr.get("lmin", 1e-7) for key, attr in form.edges_where({"_is_edge": True}, True)],  # type: ignore
        dtype=float64,
    ).reshape((-1, 1))
    lmax = array(
        [attr.get("lmax", 1e7) for key, attr in form.edges_where({"_is_edge": True}, True)],  # type: ignore
        dtype=float64,
    ).reshape((-1, 1))
    hmin = array(
        [attr.get("hmin", 1e-7) for key, attr in form.edges_where({"_is_edge": True}, True)],  # type: ignore
        dtype=float64,
    ).reshape((-1, 1))
    hmax = array(
        [attr.get("hmax", 1e7) for key, attr in form.edges_where({"_is_edge": True}, True)],  # type: ignore
        dtype=float64,
    ).reshape((-1, 1))
    flipmask = array(
        [1.0 if not attr["_is_tension"] else -1.0 for key, attr in form.edges_where({"_is_edge": True}, True)],  # type: ignore
        dtype=float,
    ).reshape((-1, 1))
    xy = array(form.vertices_attributes("xy"), dtype=float64)
    C = cast(SparseMatrix, connectivity_matrix(edges, "csr"))
    # --------------------------------------------------------------------------
    # force diagram
    # --------------------------------------------------------------------------
    _k_i = force.vertex_index()
    # Prepared form diagrams have two incident faces per structural edge.
    _uv_i = cast(dict[tuple[int, int], int], force.uv_index(form=form))
    _i_nbrs = {_k_i[key]: [_k_i[nbr] for nbr in force.vertex_neighbors(key)] for key in force.vertices()}
    _ij_e = {(_k_i[u], _k_i[v]): index for (u, v), index in iter(_uv_i.items())}
    _fixed = list(force.fixed())
    _fixed = [_k_i[key] for key in _fixed]
    _fixed = _fixed or [0]

    _edges = force.ordered_edges(form)
    _xy = array(force.vertices_attributes("xy"), dtype=float64)
    _lmin = array([attr.get("lmin", 1e-7) for key, attr in force.edges(True)], dtype=float64).reshape((-1, 1))  # type: ignore
    _lmax = array([attr.get("lmax", 1e7) for key, attr in force.edges(True)], dtype=float64).reshape((-1, 1))  # type: ignore
    _edges = [[_k_i[u], _k_i[v]] for u, v in _edges]

    _C = cast(SparseMatrix, connectivity_matrix(_edges, "csr"))
    scale = force.attributes.get("scale", 1.0)
    # --------------------------------------------------------------------------
    # rotate force diagram to make it parallel to the form diagram
    # use CCW direction (opposite of cycle direction)
    # --------------------------------------------------------------------------
    _xy[:] = rot90(_xy, +1.0)
    # --------------------------------------------------------------------------
    # make the diagrams parallel to a target vector
    # that is the (alpha) weighted average of the directions of corresponding
    # edges of the two diagrams
    # --------------------------------------------------------------------------
    uv = flipmask * C.dot(xy)
    _uv = _C.dot(_xy)
    l = normrow(uv)  # noqa: E741
    _l = normrow(_uv)
    # --------------------------------------------------------------------------
    # the target vectors
    # --------------------------------------------------------------------------
    targets = alpha * normalizerow(uv) + (1 - alpha) * normalizerow(_uv)
    # --------------------------------------------------------------------------
    # proper force bounds
    # --------------------------------------------------------------------------
    hmin /= scale
    hmax /= scale
    _lmin = where(hmin > _lmin, hmin, _lmin)
    _lmax = where(hmax < _lmax, hmax, _lmax)
    # --------------------------------------------------------------------------
    # parallelise
    # --------------------------------------------------------------------------
    if alpha < 1:
        parallelise_nodal(
            xy,
            C,
            targets,
            i_nbrs,
            ij_e,
            fixed=fixed,
            kmax=kmax,
            lmin=lmin,
            lmax=lmax,
        )
    if alpha > 0:
        parallelise_nodal(
            _xy,
            _C,
            targets,
            _i_nbrs,
            _ij_e,
            kmax=kmax,
            lmin=_lmin,
            lmax=_lmax,
        )
    # --------------------------------------------------------------------------
    # update the coordinate difference vectors
    # --------------------------------------------------------------------------
    uv = C.dot(xy)
    _uv = _C.dot(_xy)
    l = normrow(uv)  # noqa: E741
    _l = normrow(_uv)
    # --------------------------------------------------------------------------
    # compute the force densities
    # --------------------------------------------------------------------------
    f = flipmask * _l
    q = (f / l).astype(float64)
    # --------------------------------------------------------------------------
    # rotate the force diagram 90 degrees in CW direction
    # this way the relation between the two diagrams is easier to read
    # --------------------------------------------------------------------------
    _xy[:] = rot90(_xy, -1.0)
    # --------------------------------------------------------------------------
    # angle deviations
    # note that this does not account for flipped edges!
    # --------------------------------------------------------------------------
    a = [angle_vectors_xy(uv[i], _uv[i], deg=True) for i in range(len(edges))]
    # --------------------------------------------------------------------------
    # update form
    # --------------------------------------------------------------------------
    attr: dict[str, Any]
    for key, attr in form.vertices(True):  # type: ignore
        i = k_i[key]
        attr["x"] = xy[i, 0]
        attr["y"] = xy[i, 1]
    for (u, v), attr in form.edges_where({"_is_edge": True}, True):  # type: ignore
        i = uv_i[(u, v)]  # type: ignore
        attr["q"] = q[i, 0]
        attr["_f"] = f[i, 0]
        attr["_l"] = l[i, 0]
        attr["_a"] = a[i]
    # --------------------------------------------------------------------------
    # update force
    # --------------------------------------------------------------------------
    for key, attr in force.vertices(True):  # type: ignore
        i = _k_i[key]
        attr["x"] = _xy[i, 0]
        attr["y"] = _xy[i, 1]
    for (u, v), attr in force.edges(True):  # type: ignore
        if (u, v) in _uv_i:
            i = _uv_i[(u, v)]  # type: ignore
        else:
            i = _uv_i[(v, u)]  # type: ignore
        attr["_l"] = _l[i, 0]
        attr["_a"] = a[i]
    # --------------------------------------------------------------------------
    # return to make rpc compatible
    # --------------------------------------------------------------------------
    return form, force
