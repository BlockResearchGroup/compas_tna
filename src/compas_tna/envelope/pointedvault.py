import math
from collections.abc import Sequence
from typing import Any

from numpy import array
from numpy import ones
from numpy import zeros

from compas.datastructures import Mesh
from compas_tna._typing import Coordinates
from compas_tna._typing import FloatArray
from compas_tna.diagrams.diagram_rectangular import create_cross_mesh
from compas_tna.envelope.parametricenvelope import ParametricEnvelope


def pointedvault_envelope(
    x_span: Coordinates = (0.0, 10.0),
    y_span: Coordinates = (0.0, 10.0),
    thickness: float = 0.50,
    min_lb: float = 0.0,
    n: int = 100,
    hc: float = 8.0,
    he: Sequence[float] | None = None,
    hm: Sequence[float] | None = None,
) -> tuple[Mesh, Mesh, Mesh]:
    """Create an envelope for a pointed cross vault geometry with given parameters.

    Parameters
    ----------
    cls : class
        The Envelope class to use for creating the envelope.
    x_span
        Span of the vault in x direction, by default (0.0, 10.0)
    y_span
        Span of the vault in y direction, by default (0.0, 10.0)
    thickness
        Thickness of the vault, by default 0.50
    min_lb
        Parameter for lower bound in nodes in the boundary, by default 0.0
    n
        Number of vertices for the mesh, by default 100
    hc
        Height in the middle point of the vault, by default 8.0
    he
        Height of the opening mid-span for each of the quadrants, by default None
    hm
        Height of each quadrant center (spadrel), by default None
    rho : float, optional
        Density of the material in kN/m³, by default 25.0

    Returns
    -------
    tuple[Mesh, Mesh, Mesh]
        The intrados, extrados, and middle meshes, in that order.
    """
    # Create base topology
    base_topology = create_cross_mesh(x_span=x_span, y_span=y_span, n=n)
    xyz0, faces_i = base_topology.to_vertices_and_faces()
    xi, yi, _ = array(xyz0).transpose()

    # Create middle surface
    zt = pointedvault_middle(xi, yi, min_lb, x_span=x_span, y_span=y_span, hc=hc, he=he, hm=hm, tol=1e-6)
    xyzt = array([xi, yi, zt.flatten()]).transpose()
    middle = Mesh.from_vertices_and_faces(xyzt, faces_i)
    middle.update_default_vertex_attributes(thickness=thickness)

    # Create upper and lower bounds
    zub, zlb = pointedvault_bounds(xi, yi, thickness, min_lb, x_span=x_span, y_span=y_span, hc=hc, he=he, hm=hm, tol=1e-6)
    xyzub = array([xi, yi, zub.flatten()]).transpose()
    xyzlb = array([xi, yi, zlb.flatten()]).transpose()

    extrados = Mesh.from_vertices_and_faces(xyzub, faces_i)
    intrados = Mesh.from_vertices_and_faces(xyzlb, faces_i)

    return intrados, extrados, middle


def pointedvault_middle(
    x: Coordinates,
    y: Coordinates,
    min_lb: float,
    x_span: Coordinates = (0.0, 10.0),
    y_span: Coordinates = (0.0, 10.0),
    hc: float = 8.0,
    he: Sequence[float] | None = None,
    hm: Sequence[float] | None = None,
    tol: float = 1e-6,
) -> FloatArray:
    """Compute middle of a pointed vault based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    min_lb
        Parameter for lower bound in nodes in the boundary
    x_span
        Span of the vault in x direction, by default (0.0, 10.0)
    y_span
        Span of the vault in y direction, by default (0.0, 10.0)
    hc
        Height in the middle point of the vault, by default 8.0
    he
        Height of the opening mid-span for each of the quadrants, by default None
    hm
        Height of each quadrant center (spadrel), by default None
    tol
        Tolerance, by default 1e-6

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        An (n, 1) array of middle elevations in sample order.
    """

    y1 = y_span[1]
    y0 = y_span[0]
    x1 = x_span[1]
    x0 = x_span[0]
    lx = x1 - x0
    ly = y1 - y0

    circle_1 = circle_2 = circle_3 = circle_4 = None
    if he and hm is None:
        circle_1 = _circle_3points_xy([x0, he[1]], [(x1 + x0) / 2, hc], [x1, he[0]])
        circle_2 = circle_1
        circle_3 = _circle_3points_xy([y0, he[3]], [(y1 + y0) / 2, hc], [y1, he[2]])
        circle_4 = circle_3
    elif hm and he:
        circle_1 = _circle_3points_xy([(x1 + x0) / 2, hc], [3 * (x1 + x0) / 4, hm[0]], [x1, he[0]])
        circle_2 = _circle_3points_xy([(x1 + x0) / 2, hc], [1 * (x1 + x0) / 4, hm[1]], [x0, he[1]])
        circle_3 = _circle_3points_xy([(y1 + y0) / 2, hc], [3 * (y1 + y0) / 4, hm[2]], [y1, he[2]])
        circle_4 = _circle_3points_xy([(y1 + y0) / 2, hc], [1 * (y1 + y0) / 4, hm[3]], [y0, he[3]])

    middle = zeros((len(x), 1))

    for i in range(len(x)):
        xi, yi = x[i], y[i]

        if yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q1
            # Equation (xi - hx) ** 2 + (hi - kx) ** 2 = rx **2 to find the height of the pointed part (middle of quadrant) with that height one find the equivalent radius
            if circle_1 is not None:
                h1, k1, r1 = circle_1
                hi = k1 + math.sqrt(r1**2 - (xi - h1) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, ly)  # This in the equation ri ** 2 =  (xi - xc_) ** 2 + (zi - zc_) ** 2  -> zc = 0.0 and xc_ = (x0 + x1)/2
            if yi <= (y1 + y0) / 2:
                zi = _sqrt((ri) ** 2 - (yi - (y0 + ri)) ** 2)
            else:
                zi = _sqrt((ri) ** 2 - (yi - (y1 - ri)) ** 2)

        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q3
            # Equation (xi - hy) ** 2 + (hi - ky) ** 2 = ry **2 to find the height of the pointed part (middle of quadrant) with that height one find the equivalent radius
            if circle_3 is not None:
                h3, k3, r3 = circle_3
                hi = k3 + math.sqrt(r3**2 - (yi - h3) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, lx)  # This in the equation ri ** 2 =  (xi - xc_) ** 2 + (zi - zc_) ** 2  -> zc = 0.0 and xc_ = (x0 + x1)/2
            if xi <= (x0 + x1) / 2:
                zi = _sqrt((ri) ** 2 - (xi - (x0 + ri)) ** 2)
            else:
                zi = _sqrt((ri) ** 2 - (xi - (x1 - ri)) ** 2)

        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q2
            if circle_2 is not None:
                h2, k2, r2 = circle_2
                hi = k2 + math.sqrt(r2**2 - (xi - h2) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, ly)
            if yi <= (y1 + y0) / 2:
                zi = _sqrt((ri) ** 2 - (yi - (y0 + ri)) ** 2)
            else:
                zi = _sqrt((ri) ** 2 - (yi - (y1 - ri)) ** 2)

        elif yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q4
            if circle_4 is not None:
                h4, k4, r4 = circle_4
                hi = k4 + math.sqrt(r4**2 - (yi - h4) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, lx)
            if xi <= (x0 + x1) / 2:
                zi = _sqrt((ri) ** 2 - (xi - (x0 + ri)) ** 2)
            else:
                zi = _sqrt((ri) ** 2 - (xi - (x1 - ri)) ** 2)

        else:
            raise ValueError(f"Plan sample ({xi}, {yi}) falls outside the pointed vault quadrants.")

        middle[i] = zi

    return middle


def pointedvault_bounds(
    x: Coordinates,
    y: Coordinates,
    thk: float,
    min_lb: float,
    x_span: Coordinates = (0.0, 10.0),
    y_span: Coordinates = (0.0, 10.0),
    hc: float = 8.0,
    he: Sequence[float] | None = None,
    hm: Sequence[float] | None = None,
    tol: float = 1e-6,
) -> tuple[FloatArray, FloatArray]:
    """Compute upper and lower bounds of a pointed vault based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the arch
    min_lb
        Parameter for lower bound in nodes in the boundary
    x_span
        Span of the vault in x direction, by default (0.0, 10.0)
    y_span
        Span of the vault in y direction, by default (0.0, 10.0)
    hc
        Height in the middle point of the vault, by default 8.0
    he
        Height of the opening mid-span for each of the quadrants, by default None
    hm
        Height of each quadrant center (spadrel), by default None
    tol
        Tolerance, by default 1e-6

    Returns
    -------
    tuple[numpy.typing.NDArray[numpy.float64], numpy.typing.NDArray[numpy.float64]]
        Two (n, 1) arrays in sample order, with upper bounds first.
    """

    y1 = y_span[1]
    y0 = y_span[0]
    x1 = x_span[1]
    x0 = x_span[0]

    y1_lb = y1 - thk / 2
    y0_lb = y0 + thk / 2
    x1_lb = x1 - thk / 2
    x0_lb = x0 + thk / 2

    lx = x1 - x0
    ly = y1 - y0

    if he:
        he_ub = list(he)
        he_lb = list(he)
        for i in range(len(he)):
            he_ub[i] += thk / 2
            he_lb[i] -= thk / 2
    if hm:
        raise NotImplementedError()

    circle_1 = circle_2 = circle_3 = circle_4 = None
    if he and hm is None:
        circle_1 = _circle_3points_xy([x0, he[1]], [(x1 + x0) / 2, hc], [x1, he[0]])
        circle_2 = circle_1
        circle_3 = _circle_3points_xy([y0, he[3]], [(y1 + y0) / 2, hc], [y1, he[2]])
        circle_4 = circle_3

    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb

    for i in range(len(x)):
        xi, yi = x[i], y[i]

        if yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q1
            if circle_1 is not None:
                h1, k1, r1 = circle_1
                hi = k1 + math.sqrt(r1**2 - (xi - h1) ** 2)
            else:
                hi = hc

            ri = _find_r_given_h_l(hi, ly)
            ri_ub = ri + thk / 2
            ri_lb = ri - thk / 2
            if yi <= (y1 + y0) / 2:
                ub[i] = _sqrt((ri_ub) ** 2 - (yi - (y0 + ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (yi - (y0 + ri)) ** 2)
            else:
                ub[i] = _sqrt((ri_ub) ** 2 - (yi - (y1 - ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (yi - (y1 - ri)) ** 2)

        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q3
            if circle_3 is not None:
                h3, k3, r3 = circle_3
                hi = k3 + math.sqrt(r3**2 - (yi - h3) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, lx)
            ri_ub = ri + thk / 2
            ri_lb = ri - thk / 2
            if xi <= (x0 + x1) / 2:
                ub[i] = _sqrt((ri_ub) ** 2 - (xi - (x0 + ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (xi - (x0 + ri)) ** 2)
            else:
                ub[i] = _sqrt((ri_ub) ** 2 - (xi - (x1 - ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (xi - (x1 - ri)) ** 2)

        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q2
            if circle_2 is not None:
                h2, k2, r2 = circle_2
                hi = k2 + math.sqrt(r2**2 - (xi - h2) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, ly)
            ri_lb = ri - thk / 2
            ri_ub = ri + thk / 2
            if yi <= (y1 + y0) / 2:
                ub[i] = _sqrt((ri_ub) ** 2 - (yi - (y0 + ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (yi - (y0 + ri)) ** 2)
            else:
                ub[i] = _sqrt((ri_ub) ** 2 - (yi - (y1 - ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (yi - (y1 - ri)) ** 2)

        elif yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q4
            if circle_4 is not None:
                h4, k4, r4 = circle_4
                hi = k4 + math.sqrt(r4**2 - (yi - h4) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, lx)
            ri_ub = ri + thk / 2
            ri_lb = ri - thk / 2
            if xi <= (x0 + x1) / 2:
                ub[i] = _sqrt((ri_ub) ** 2 - (xi - (x0 + ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (xi - (x0 + ri)) ** 2)
            else:
                ub[i] = _sqrt((ri_ub) ** 2 - (xi - (x1 - ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (xi - (x1 - ri)) ** 2)
        else:
            print("Vertex did not belong to any Q. (x,y) = ({0},{1})".format(xi, yi))

        if ((yi) > y1_lb and ((xi) > x1_lb or (xi) < x0_lb)) or ((yi) < y0_lb and ((xi) > x1_lb or (xi) < x0_lb)):
            lb[i] = -1 * min_lb

    return ub, lb


def pointedvault_bounds_derivatives(
    x: Coordinates,
    y: Coordinates,
    thk: float,
    min_lb: float,
    x_span: Coordinates = (0.0, 10.0),
    y_span: Coordinates = (0.0, 10.0),
    hc: float = 8.0,
    he: Sequence[float] | None = None,
    hm: Sequence[float] | None = None,
    tol: float = 1e-6,
) -> tuple[FloatArray, FloatArray]:
    """Computes the sensitivities of upper and lower bounds in the x, y coordinates and thickness specified.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the arch
    min_lb
        Parameter for lower bound in nodes in the boundary
    x_span
        Span of the vault in x direction, by default (0.0, 10.0)
    y_span
        Span of the vault in y direction, by default (0.0, 10.0)
    hc
        Height in the middle point of the vault, by default 8.0
    he
        Height of the opening mid-span for each of the quadrants, by default None
    hm
        Height of each quadrant center (spadrel), by default None
    tol
        Tolerance, by default 1e-6

    Returns
    -------
    tuple[numpy.typing.NDArray[numpy.float64], numpy.typing.NDArray[numpy.float64]]
        Upper and lower thickness derivatives as two (n, 1) arrays in sample order.
    """

    y1 = y_span[1]
    y0 = y_span[0]
    x1 = x_span[1]
    x0 = x_span[0]

    y1_lb = y1 - thk / 2
    y0_lb = y0 + thk / 2
    x1_lb = x1 - thk / 2
    x0_lb = x0 + thk / 2

    lx = x1 - x0
    ly = y1 - y0

    if he:
        he_ub = list(he)
        he_lb = list(he)
        for i in range(len(he)):
            he_ub[i] += thk / 2
            he_lb[i] -= thk / 2
    if hm:
        raise NotImplementedError()
        hm_ub = hm.copy()
        hm_lb = hm.copy()
        for i in range(len(hm)):
            hm_ub[i] += thk / 2
            hm_lb[i] -= thk / 2

    circle_1 = circle_2 = circle_3 = circle_4 = None
    if he and hm is None:
        circle_1 = _circle_3points_xy([x0, he[1]], [(x1 + x0) / 2, hc], [x1, he[0]])
        circle_2 = circle_1
        circle_3 = _circle_3points_xy([y0, he[3]], [(y1 + y0) / 2, hc], [y1, he[2]])
        circle_4 = circle_3

    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb
    dub = zeros((len(x), 1))
    dlb = zeros((len(x), 1))

    for i in range(len(x)):
        xi, yi = x[i], y[i]

        if yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q1
            if circle_1 is not None:
                h1, k1, r1 = circle_1
                hi = k1 + math.sqrt(r1**2 - (xi - h1) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, ly)
            ri_ub = ri + thk / 2
            ri_lb = ri - thk / 2
            if yi <= (y1 + y0) / 2:
                ub[i] = _sqrt((ri_ub) ** 2 - (yi - (y0 + ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (yi - (y0 + ri)) ** 2)
            else:
                ub[i] = _sqrt((ri_ub) ** 2 - (yi - (y1 - ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (yi - (y1 - ri)) ** 2)
            dub[i] = 1 / 2 * ri_ub / ub[i]
            dlb[i] = -1 / 2 * ri_lb / lb[i]

        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q3
            if circle_3 is not None:
                h3, k3, r3 = circle_3
                hi = k3 + math.sqrt(r3**2 - (yi - h3) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, lx)
            ri_ub = ri + thk / 2
            ri_lb = ri - thk / 2
            if xi <= (x0 + x1) / 2:
                ub[i] = _sqrt((ri_ub) ** 2 - (xi - (x0 + ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (xi - (x0 + ri)) ** 2)
            else:
                ub[i] = _sqrt((ri_ub) ** 2 - (xi - (x1 - ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (xi - (x1 - ri)) ** 2)
            dub[i] = 1 / 2 * ri_ub / ub[i]
            dlb[i] = -1 / 2 * ri_lb / lb[i]

        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q2
            if circle_2 is not None:
                h2, k2, r2 = circle_2
                hi = k2 + math.sqrt(r2**2 - (xi - h2) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, ly)
            ri_lb = ri - thk / 2
            ri_ub = ri + thk / 2
            if yi <= (y1 + y0) / 2:
                ub[i] = _sqrt((ri_ub) ** 2 - (yi - (y0 + ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (yi - (y0 + ri)) ** 2)
            else:
                ub[i] = _sqrt((ri_ub) ** 2 - (yi - (y1 - ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (yi - (y1 - ri)) ** 2)
            dub[i] = 1 / 2 * ri_ub / ub[i]
            dlb[i] = -1 / 2 * ri_lb / lb[i]

        elif yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q4
            if circle_4 is not None:
                h4, k4, r4 = circle_4
                hi = k4 + math.sqrt(r4**2 - (yi - h4) ** 2)
            else:
                hi = hc
            ri = _find_r_given_h_l(hi, lx)
            ri_ub = ri + thk / 2
            ri_lb = ri - thk / 2
            if xi <= (x0 + x1) / 2:
                ub[i] = _sqrt((ri_ub) ** 2 - (xi - (x0 + ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (xi - (x0 + ri)) ** 2)
            else:
                ub[i] = _sqrt((ri_ub) ** 2 - (xi - (x1 - ri)) ** 2)
                lb[i] = _sqrt((ri_lb) ** 2 - (xi - (x1 - ri)) ** 2)
            dub[i] = 1 / 2 * ri_ub / ub[i]
            dlb[i] = -1 / 2 * ri_lb / lb[i]
        else:
            print("Vertex did not belong to any Q. (x,y) = ({0},{1})".format(xi, yi))

        if ((yi) > y1_lb and ((xi) > x1_lb or (xi) < x0_lb)) or ((yi) < y0_lb and ((xi) > x1_lb or (xi) < x0_lb)):
            lb[i] = -1 * min_lb
            dlb[i] = 0.0

    return dub, dlb  # ub, lb


def pointedvault_bound_react(
    x: Coordinates,
    y: Coordinates,
    thk: float,
    min_lb: float,
    x_span: Coordinates = (0.0, 10.0),
    y_span: Coordinates = (0.0, 10.0),
    hc: float = 8.0,
    he: Sequence[float] | None = None,
    hm: Sequence[float] | None = None,
    tol: float = 1e-6,
) -> None:
    """Compute the bounds on the reaction vector of the pointed cross vault."""
    pass


def pointedvault_bound_react_derivatives(
    x: Coordinates,
    y: Coordinates,
    thk: float,
    min_lb: float,
    x_span: Coordinates = (0.0, 10.0),
    y_span: Coordinates = (0.0, 10.0),
    hc: float = 8.0,
    he: Sequence[float] | None = None,
    hm: Sequence[float] | None = None,
    tol: float = 1e-6,
) -> None:
    """Compute the sensitivities of the bounds on the reaction vector of the pointed cross vault."""
    pass


def _find_r_given_h_l(h: float, length: float) -> float:
    r = h**2 / length + length / 4

    return r


def _circle_3points_xy(p1: Sequence[float], p2: Sequence[float], p3: Sequence[float]) -> tuple[float, float, float]:
    x1 = p1[0]
    z1 = p1[1]
    x2 = p2[0]
    z2 = p2[1]
    x3 = p3[0]
    z3 = p3[1]

    x12 = x1 - x2
    x13 = x1 - x3
    z12 = z1 - z2
    z13 = z1 - z3
    z31 = z3 - z1
    z21 = z2 - z1
    x31 = x3 - x1
    x21 = x2 - x1

    sx13 = x1**2 - x3**2
    sz13 = z1**2 - z3**2
    sx21 = x2**2 - x1**2
    sz21 = z2**2 - z1**2

    f = ((sx13) * (x12) + (sz13) * (x12) + (sx21) * (x13) + (sz21) * (x13)) / (2 * ((z31) * (x12) - (z21) * (x13)))
    g = ((sx13) * (z12) + (sz13) * (z12) + (sx21) * (z13) + (sz21) * (z13)) / (2 * ((x31) * (z12) - (x21) * (z13)))
    c = -(x1**2) - z1**2 - 2 * g * x1 - 2 * f * z1
    h = -g
    k = -f
    r2 = h * h + k * k - c
    r = math.sqrt(r2)

    return h, k, r


def _sqrt(x: float) -> float:
    try:
        sqrt_x = math.sqrt(x)
    except BaseException:
        if x > -10e4:
            sqrt_x = math.sqrt(abs(x))
        else:
            sqrt_x = 0.0
    return sqrt_x


class PointedVaultEnvelope(ParametricEnvelope):
    """Pointed cross vault over a rectangular plan.

    Geometry is defined by the X and Y spans, mesh resolution, and the centre and optional edge heights.
    Span, height, and thickness use a consistent model length unit. Surface
    meshes are generated at construction.
    """

    def __init__(
        self,
        x_span: Coordinates = (0.0, 10.0),
        y_span: Coordinates = (0.0, 10.0),
        thickness: float = 0.50,
        min_lb: float = 0.0,
        n: int = 100,
        hc: float = 5.0,
        he: Sequence[float] | None = None,
        hm: Sequence[float] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(thickness=thickness, **kwargs)
        self.x_span = x_span
        self.y_span = y_span
        self.min_lb = min_lb
        self.n = n
        self.hc = hc
        self.he = he
        self.hm = hm

        self.update_envelope()  # Generate the intra/extra/middle meshes

    @property
    def __data__(self) -> dict[str, Any]:
        data = super().__data__
        data["x_span"] = self.x_span
        data["y_span"] = self.y_span
        data["min_lb"] = self.min_lb
        data["n"] = self.n
        data["hc"] = self.hc
        data["he"] = self.he
        data["hm"] = self.hm
        return data

    def __str__(self) -> str:
        return f"PointedVaultEnvelope(name={self.name})"

    def update_envelope(self) -> None:
        """Regenerate the intrados, extrados, and middle meshes in place."""
        intrados, extrados, middle = pointedvault_envelope(
            x_span=self.x_span, y_span=self.y_span, thickness=self.thickness, min_lb=self.min_lb, n=self.n, hc=self.hc, he=self.he, hm=self.hm
        )
        self.intrados = intrados
        self.extrados = extrados
        self.middle = middle

    def compute_middle(self, x: Coordinates, y: Coordinates) -> FloatArray:
        """Return middle-surface elevations in an (n, 1) array in sample order."""
        return pointedvault_middle(x, y, self.min_lb, self.x_span, self.y_span, self.hc, self.he, self.hm)

    def compute_bounds(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return the upper and lower elevations as two (n, 1) arrays.

        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return pointedvault_bounds(x, y, thickness, self.min_lb, self.x_span, self.y_span, self.hc, self.he, self.hm)

    def compute_bounds_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return thickness derivatives of the upper and lower elevations.

        The two arrays have shape (n, 1) and are returned upper first.
        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return pointedvault_bounds_derivatives(x, y, thickness, self.min_lb, self.x_span, self.y_span, self.hc, self.he, self.hm)

    def compute_bound_react(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> None:
        """Reaction bounds are currently unimplemented and return `None`."""
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return pointedvault_bound_react(x, y, thickness, self.min_lb, self.x_span, self.y_span, self.hc, self.he, self.hm)

    def compute_bound_react_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> None:
        """Reaction-bound thickness derivatives are currently unimplemented and return `None`."""
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return pointedvault_bound_react_derivatives(x, y, thickness, self.min_lb, self.x_span, self.y_span, self.hc, self.he, self.hm)
