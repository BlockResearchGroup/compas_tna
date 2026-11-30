from compas_fd.solvers import fd_numpy

from compas_tna.diagrams import FormDiagram


def relax_boundary_openings(form: FormDiagram, fixed: list[int]) -> FormDiagram:
    """Relax a form diagram with the force-density method.

    Parameters
    ----------
    form : FormDiagram
        The input diagram with vertex loads and mesh edge force densities set.
    fixed : list[int]
        Keys of vertices whose coordinates are held fixed.

    Returns
    -------
    FormDiagram
        The input diagram with its vertex coordinates updated in place.

    Notes
    -----
    The solve uses every mesh edge. Each independently connected component
    needs fixed vertices for a unique equilibrium solution.

    """
    k_i = form.vertex_index()
    xyz: list[list[float]] = form.vertices_attributes("xyz")  # type: ignore
    edges = [(k_i[u], k_i[v]) for u, v in form.edges()]
    fixed = [k_i[key] for key in fixed]
    q: list[float] = form.edges_attribute("q")  # type: ignore
    loads: list[list[float]] = form.vertices_attributes(("px", "py", "pz"))  # type: ignore
    result = fd_numpy(
        vertices=xyz,
        fixed=fixed,
        edges=edges,
        forcedensities=q,
        loads=loads,
    )
    for key in form.vertices():
        index = k_i[key]
        form.vertex_attributes(key, "xyz", result.vertices[index])
    return form
