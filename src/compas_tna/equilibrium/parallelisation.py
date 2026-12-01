from collections.abc import Callable
from collections.abc import Sequence
from typing import cast

from compas.geometry import midpoint_point_point_xy


def parallelise_edges(
    xy: list[list[float]],
    edges: list[list[int]],
    targets: Sequence[Sequence[float]],
    i_nbrs: dict[int, list[int]],
    ij_e: dict[tuple[int, int], int],
    fixed: Sequence[int] | None = None,
    kmax: int = 100,
    lmin: list[float] | None = None,
    lmax: list[float] | None = None,
    callback: Callable[[int, list[list[float]], list[list[int]]], None] | None = None,
) -> None:
    """Parallelise the edges of a mesh to given target vectors.

    Parameters
    ----------
    xy
        The XY coordinates of the vertices of the edges.
    edges
        The edges as pairs of indices in ``xy``.
    targets
        A target vector for every edge.
    i_nbrs
        A list of neighbours per vertex.
    ij_e
        An edge index per vertex pair.
    fixed
        The fixed nodes of the mesh.
        Default is ``None``.
    kmax
        Maximum number of iterations.
        Default is ``100``.
    lmin
        Minimum length per edge.
        Default is ``None``.
    lmax
        Maximum length per edge.
        Default is ``None``.
    callback
        A user-defined callback function to be executed after every iteration.
        Default is ``None``.

    """
    if callback:
        if not callable(callback):
            raise Exception("The provided callback is not callable.")

    fixed_vertices = set(fixed or [])

    n = len(xy)

    for k in range(kmax):
        xy0 = [[x, y] for x, y in xy]
        uv = [[xy[j][0] - xy[i][0], xy[j][1] - xy[i][1]] for i, j in edges]
        lengths = [(dx**2 + dy**2) ** 0.5 for dx, dy in uv]

        if lmin:
            lengths[:] = [max(a, b) for a, b in zip(lengths, lmin)]

        if lmax:
            lengths[:] = [min(a, b) for a, b in zip(lengths, lmax)]

        for j in range(n):
            if j in fixed_vertices:
                continue

            nbrs = i_nbrs[j]
            x, y = 0.0, 0.0

            for i in nbrs:
                ax, ay = xy0[i]

                if (i, j) in ij_e:
                    e = ij_e[(i, j)]
                    l = lengths[e]  # noqa: E741
                    tx, ty = targets[e]
                    x += ax + l * tx
                    y += ay + l * ty

                else:
                    e = ij_e[(j, i)]
                    l = lengths[e]  # noqa: E741
                    tx, ty = targets[e]
                    x += ax - l * tx
                    y += ay - l * ty

            xy[j][0] = x / len(nbrs)
            xy[j][1] = y / len(nbrs)

        for i, j in ij_e:
            e = ij_e[(i, j)]

            if lengths[e] == 0.0:
                c = cast(list[float], midpoint_point_point_xy(xy[i], xy[j]))
                xy[i][:] = c[:][:2]
                xy[j][:] = c[:][:2]

        if callback:
            callback(k, xy, edges)
