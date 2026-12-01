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


def crossvault_envelope(
    x_span: Coordinates = (0.0, 10.0),
    y_span: Coordinates = (0.0, 10.0),
    thickness: float = 0.50,
    min_lb: float = 0.0,
    n: int = 100,
) -> tuple[Mesh, Mesh, Mesh]:
    """Create an envelope for a cross vault geometry with given parameters.

    Parameters
    ----------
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
    zt = crossvault_middle(xi, yi, min_lb, x_span=x_span, y_span=y_span, tol=1e-6)
    xyzt = array([xi, yi, zt.flatten()]).transpose()
    middle = Mesh.from_vertices_and_faces(xyzt, faces_i)
    middle.update_default_vertex_attributes(thickness=thickness)

    # Create upper and lower bounds
    zub, zlb = crossvault_bounds(xi, yi, thickness, min_lb, x_span=x_span, y_span=y_span, tol=1e-6)
    xyzub = array([xi, yi, zub.flatten()]).transpose()
    xyzlb = array([xi, yi, zlb.flatten()]).transpose()

    extrados = Mesh.from_vertices_and_faces(xyzub, faces_i)
    intrados = Mesh.from_vertices_and_faces(xyzlb, faces_i)

    return intrados, extrados, middle


def crossvault_middle(x: Coordinates, y: Coordinates, min_lb: float, x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0), tol: float = 1e-6) -> FloatArray:
    """Compute middle of a crossvault based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    min_lb
        Parameter for lower bound in nodes in the boundary
    x_span
        span of the vault in x direction, by default (0.0, 10.0)
    y_span
        span of the vault in y direction, by default (0.0, 10.0)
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

    rx = (x1 - x0) / 2
    ry = (y1 - y0) / 2
    hc = max(rx, ry)

    z = zeros((len(x), 1))

    for i in range(len(x)):
        xi, yi = x[i], y[i]
        if yi > y1:
            yi = y1
        if yi < y0:
            yi = y0
        if xi > x1:
            xi = x1
        if xi < x0:
            xi = x0
        xd = x0 + (x1 - x0) / (y1 - y0) * (yi - y0)
        yd = y0 + (y1 - y0) / (x1 - x0) * (xi - x0)
        hxd = math.sqrt(abs((rx) ** 2 - ((xd - x0) - rx) ** 2))
        hyd = math.sqrt(abs((ry) ** 2 - ((yd - y0) - ry) ** 2))
        if yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q1
            z[i] = hc * (hxd + math.sqrt((ry) ** 2 - ((yi - y0) - ry) ** 2)) / (rx + ry)
        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q3
            z[i] = hc * (hyd + math.sqrt((rx) ** 2 - ((xi - x0) - rx) ** 2)) / (rx + ry)
        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q2
            z[i] = hc * (hxd + math.sqrt((ry) ** 2 - ((yi - y0) - ry) ** 2)) / (rx + ry)
        elif yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q4
            z[i] = hc * (hyd + math.sqrt((rx) ** 2 - ((xi - x0) - rx) ** 2)) / (rx + ry)
        else:
            print("Vertex did not belong to any Q. (x,y) = ({0},{1})".format(xi, yi))
            z[i] = -min_lb

    return z


def crossvault_bounds(
    x: Coordinates, y: Coordinates, thk: float, min_lb: float, x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0), tol: float = 1e-6
) -> tuple[FloatArray, FloatArray]:
    """Compute upper and lower bounds of an crossvault based on the parameters.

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
        span of the vault in x direction, by default (0.0, 10.0)
    y_span
        span of the vault in y direction, by default (0.0, 10.0)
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

    y1_ub = y1 + thk / 2
    y0_ub = y0 - thk / 2
    x1_ub = x1 + thk / 2
    x0_ub = x0 - thk / 2

    y1_lb = y1 - thk / 2
    y0_lb = y0 + thk / 2
    x1_lb = x1 - thk / 2
    x0_lb = x0 + thk / 2

    rx_ub = (x1_ub - x0_ub) / 2
    ry_ub = (y1_ub - y0_ub) / 2
    rx_lb = (x1_lb - x0_lb) / 2
    ry_lb = (y1_lb - y0_lb) / 2

    hc_ub = max(rx_ub, ry_ub)
    hc_lb = max(rx_lb, ry_lb)

    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb

    for i in range(len(x)):
        xi, yi = x[i], y[i]
        xd_ub = x0_ub + (x1_ub - x0_ub) / (y1_ub - y0_ub) * (yi - y0_ub)
        yd_ub = y0_ub + (y1_ub - y0_ub) / (x1_ub - x0_ub) * (xi - x0_ub)
        hxd_ub = math.sqrt((rx_ub) ** 2 - ((xd_ub - x0_ub) - rx_ub) ** 2)
        hyd_ub = math.sqrt((ry_ub) ** 2 - ((yd_ub - y0_ub) - ry_ub) ** 2)

        intrados = None
        outside_intrados_corner = (yi > y1_lb or yi < y0_lb) and (xi > x1_lb or xi < x0_lb)
        if not outside_intrados_corner:
            yi_intra = yi
            xi_intra = xi
            if yi > y1_lb:
                yi_intra = y1_lb
            if yi < y0_lb:
                yi_intra = y0_lb
            elif xi > x1_lb:
                xi_intra = x1_lb
            elif xi < x0_lb:
                xi_intra = x0_lb

            xd_lb = x0_lb + (x1_lb - x0_lb) / (y1_lb - y0_lb) * (yi_intra - y0_lb)
            yd_lb = y0_lb + (y1_lb - y0_lb) / (x1_lb - x0_lb) * (xi_intra - x0_lb)
            hxd_lb = _sqrt(((rx_lb) ** 2 - ((xd_lb - x0_lb) - rx_lb) ** 2))
            hyd_lb = _sqrt(((ry_lb) ** 2 - ((yd_lb - y0_lb) - ry_lb) ** 2))

            intrados = xi_intra, yi_intra, hxd_lb, hyd_lb

        if yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q1
            ub[i] = hc_ub * (hxd_ub + math.sqrt((ry_ub) ** 2 - ((yi - y0_ub) - ry_ub) ** 2)) / (rx_ub + ry_ub)
            if intrados is not None:
                xi_intra, yi_intra, hxd_lb, hyd_lb = intrados
                lb[i] = hc_lb * (hxd_lb + math.sqrt((ry_lb) ** 2 - ((yi_intra - y0_lb) - ry_lb) ** 2)) / (rx_lb + ry_lb)
        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q3
            ub[i] = hc_ub * (hyd_ub + math.sqrt((rx_ub) ** 2 - ((xi - x0_ub) - rx_ub) ** 2)) / (rx_ub + ry_ub)
            if intrados is not None:
                xi_intra, yi_intra, hxd_lb, hyd_lb = intrados
                lb[i] = hc_lb * (hyd_lb + math.sqrt((rx_lb) ** 2 - ((xi_intra - x0_lb) - rx_lb) ** 2)) / (rx_lb + ry_lb)
        elif yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q2
            ub[i] = hc_ub * (hxd_ub + math.sqrt((ry_ub) ** 2 - ((yi - y0_ub) - ry_ub) ** 2)) / (rx_ub + ry_ub)
            if intrados is not None:
                xi_intra, yi_intra, hxd_lb, hyd_lb = intrados
                lb[i] = hc_lb * (hxd_lb + math.sqrt((ry_lb) ** 2 - ((yi_intra - y0_lb) - ry_lb) ** 2)) / (rx_lb + ry_lb)
        elif yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q4
            ub[i] = hc_ub * (hyd_ub + math.sqrt((rx_ub) ** 2 - ((xi - x0_ub) - rx_ub) ** 2)) / (rx_ub + ry_ub)
            if intrados is not None:
                xi_intra, yi_intra, hxd_lb, hyd_lb = intrados
                lb[i] = hc_lb * (hyd_lb + math.sqrt((rx_lb) ** 2 - ((xi_intra - x0_lb) - rx_lb) ** 2)) / (rx_lb + ry_lb)
        else:
            print("Error Q. (x,y) = ({0},{1})".format(xi, yi))

    return ub, lb


def crossvault_bounds_derivatives(
    x: Coordinates, y: Coordinates, thk: float, min_lb: float, x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0), tol: float = 1e-6
) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]:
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
    tol
        Tolerance, by default 1e-6

    Returns
    -------
    tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]
        Upper and lower thickness derivatives, then upper X and Y derivatives,
        then lower X and Y derivatives, all in sample order.
    """

    y1 = y_span[1]
    y0 = y_span[0]
    x1 = x_span[1]
    x0 = x_span[0]

    y1_ub = y1 + thk / 2
    y0_ub = y0 - thk / 2
    x1_ub = x1 + thk / 2
    x0_ub = x0 - thk / 2

    y1_lb = y1 - thk / 2
    y0_lb = y0 + thk / 2
    x1_lb = x1 - thk / 2
    x0_lb = x0 + thk / 2

    rx_ub = (x1_ub - x0_ub) / 2
    ry_ub = (y1_ub - y0_ub) / 2
    rx_lb = (x1_lb - x0_lb) / 2
    ry_lb = (y1_lb - y0_lb) / 2

    hc_ub = max(rx_ub, ry_ub)
    hc_lb = max(rx_lb, ry_lb)

    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb
    dub = zeros((len(x), 1))  # dzub / dt
    dlb = zeros((len(x), 1))  # dzlb / dt

    dubdx = zeros((len(x), len(x)))
    dubdy = zeros((len(x), len(x)))
    dlbdx = zeros((len(x), len(x)))
    dlbdy = zeros((len(x), len(x)))

    yc = ry_ub + y0_ub  # Only works for square
    xc = rx_ub + x0_ub

    for i in range(len(x)):
        xi, yi = x[i], y[i]
        xd_ub = x0_ub + (x1_ub - x0_ub) / (y1_ub - y0_ub) * (yi - y0_ub)
        yd_ub = y0_ub + (y1_ub - y0_ub) / (x1_ub - x0_ub) * (xi - x0_ub)
        hxd_ub = math.sqrt((rx_ub) ** 2 - ((xd_ub - x0_ub) - rx_ub) ** 2)
        hyd_ub = math.sqrt((ry_ub) ** 2 - ((yd_ub - y0_ub) - ry_ub) ** 2)

        intrados = None
        outside_intrados_corner = (yi > y1_lb or yi < y0_lb) and (xi > x1_lb or xi < x0_lb)
        if not outside_intrados_corner:
            yi_intra = yi
            xi_intra = xi
            if yi > y1_lb:
                yi_intra = y1_lb
            elif yi < y0_lb:
                yi_intra = y0_lb
            if xi > x1_lb:
                xi_intra = x1_lb
            elif xi < x0_lb:
                xi_intra = x0_lb

            xd_lb = x0_lb + (x1_lb - x0_lb) / (y1_lb - y0_lb) * (yi_intra - y0_lb)
            yd_lb = y0_lb + (y1_lb - y0_lb) / (x1_lb - x0_lb) * (xi_intra - x0_lb)
            hxd_lb = _sqrt(((rx_lb) ** 2 - ((xd_lb - x0_lb) - rx_lb) ** 2))
            hyd_lb = _sqrt(((ry_lb) ** 2 - ((yd_lb - y0_lb) - ry_lb) ** 2))

            intrados = xi_intra, yi_intra, hxd_lb, hyd_lb

        if yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q1
            ub[i, 0] = hc_ub * (hxd_ub + math.sqrt((ry_ub) ** 2 - ((yi - y0_ub) - ry_ub) ** 2)) / (rx_ub + ry_ub)
            dub[i, 0] = 1 / 2 * ry_ub / ub[i, 0] * hc_ub / ((rx_ub + ry_ub) / 2)
            # dubdx[i, i] += 0.0
            dubdy[i, i] += -(yi - yc) / ub[i, 0]
            if intrados is not None:
                xi_intra, yi_intra, hxd_lb, hyd_lb = intrados
                lb[i, 0] = hc_lb * (hxd_lb + math.sqrt((ry_lb) ** 2 - ((yi_intra - y0_lb) - ry_lb) ** 2)) / (rx_lb + ry_lb)
                dlb[i, 0] = -1 / 2 * ry_lb / lb[i, 0] * hc_lb / ((rx_lb + ry_lb) / 2)
                # dlbdx[i, i] += 0.0
                dlbdy[i, i] += -(yi - yc) / lb[i, 0]
        if yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi >= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) - tol:  # Q3
            ub[i, 0] = hc_ub * (hyd_ub + math.sqrt((rx_ub) ** 2 - ((xi - x0_ub) - rx_ub) ** 2)) / (rx_ub + ry_ub)
            dub[i, 0] = 1 / 2 * rx_ub / ub[i, 0] * hc_ub / ((rx_ub + ry_ub) / 2)
            # dubdy[i, i] += 0.0
            dubdx[i, i] += -(xi - xc) / ub[i, 0]
            if intrados is not None:
                xi_intra, yi_intra, hxd_lb, hyd_lb = intrados
                lb[i, 0] = hc_lb * (hyd_lb + math.sqrt((rx_lb) ** 2 - ((xi_intra - x0_lb) - rx_lb) ** 2)) / (rx_lb + ry_lb)
                dlb[i, 0] = -1 / 2 * rx_lb / lb[i, 0] * hc_lb / ((rx_lb + ry_lb) / 2)
                # dlbdy[i, i] += 0.0
                dlbdx[i, i] += -(xi - xc) / lb[i, 0]
        if yi >= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) - tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q2
            ub[i, 0] = hc_ub * (hxd_ub + math.sqrt((ry_ub) ** 2 - ((yi - y0_ub) - ry_ub) ** 2)) / (rx_ub + ry_ub)
            dub[i, 0] = 1 / 2 * ry_ub / ub[i, 0] * hc_ub / ((rx_ub + ry_ub) / 2)
            # dubdx[i, i] += 0.0
            dubdy[i, i] += -(yi - yc) / ub[i, 0]
            if intrados is not None:
                xi_intra, yi_intra, hxd_lb, hyd_lb = intrados
                lb[i, 0] = hc_lb * (hxd_lb + math.sqrt((ry_lb) ** 2 - ((yi_intra - y0_lb) - ry_lb) ** 2)) / (rx_lb + ry_lb)
                dlb[i, 0] = -1 / 2 * ry_lb / lb[i, 0] * hc_lb / ((rx_lb + ry_lb) / 2)
                # dlbdx[i, i] += 0.0
                dlbdy[i, i] += -(yi - yc) / lb[i, 0]
        if yi <= y0 + (y1 - y0) / (x1 - x0) * (xi - x0) + tol and yi <= y1 - (y1 - y0) / (x1 - x0) * (xi - x0) + tol:  # Q4
            ub[i, 0] = hc_ub * (hyd_ub + math.sqrt((rx_ub) ** 2 - ((xi - x0_ub) - rx_ub) ** 2)) / (rx_ub + ry_ub)
            dub[i, 0] = 1 / 2 * rx_ub / ub[i, 0] * hc_ub / ((rx_ub + ry_ub) / 2)
            # dubdy[i, i] += 0.0
            dubdx[i, i] += -(xi - xc) / ub[i, 0]
            if intrados is not None:
                xi_intra, yi_intra, hxd_lb, hyd_lb = intrados
                lb[i, 0] = hc_lb * (hyd_lb + math.sqrt((rx_lb) ** 2 - ((xi_intra - x0_lb) - rx_lb) ** 2)) / (rx_lb + ry_lb)
                dlb[i, 0] = -1 / 2 * rx_lb / lb[i, 0] * hc_lb / ((rx_lb + ry_lb) / 2)
                # dlbdy[i, i] += 0.0
                dlbdx[i, i] += -(xi - xc) / lb[i, 0]
        # else:
        #     print('Error Q. (x,y) = ({0},{1})'.format(xi, yi))

    return dub, dlb, dubdx, dubdy, dlbdx, dlbdy


def crossvault_bound_react(
    x: Coordinates, y: Coordinates, thk: float, min_lb: float, x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0), tol: float = 1e-6
) -> None:
    """Compute the bounds on the reaction vector of the crossvault."""
    pass


def crossvault_bound_react_derivatives(
    x: Coordinates, y: Coordinates, thk: float, min_lb: float, x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0), tol: float = 1e-6
) -> None:
    """Compute the sensitivities of the bounds on the reaction vector of the crossvault."""
    pass


def _sqrt(x: float) -> float:
    try:
        sqrt_x = math.sqrt(x)
    except BaseException:
        if x > -10e4:
            sqrt_x = math.sqrt(abs(x))
        else:
            sqrt_x = 0.0
            print("Problems to sqrt: ", x)
    return sqrt_x


class CrossVaultEnvelope(ParametricEnvelope):
    """Rounded cross vault formed by the intersection of two barrels.

    Geometry is defined by the X and Y spans and mesh resolution.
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
        **kwargs: Any,
    ) -> None:
        super().__init__(thickness=thickness, **kwargs)
        self.x_span = x_span
        self.y_span = y_span
        self.min_lb = min_lb
        self.n = n

        self.update_envelope()  # Generate the intra/extra/middle meshes

    @property
    def __data__(self) -> dict[str, Any]:
        data = super().__data__
        data["x_span"] = self.x_span
        data["y_span"] = self.y_span
        data["min_lb"] = self.min_lb
        data["n"] = self.n
        return data

    def __str__(self) -> str:
        return f"CrossVaultEnvelope(name={self.name})"

    def update_envelope(self) -> None:
        """Regenerate the intrados, extrados, and middle meshes in place."""
        intrados, extrados, middle = crossvault_envelope(x_span=self.x_span, y_span=self.y_span, thickness=self.thickness, min_lb=self.min_lb, n=self.n)
        self.intrados = intrados
        self.extrados = extrados
        self.middle = middle

    def compute_middle(self, x: Coordinates, y: Coordinates) -> FloatArray:
        """Return middle-surface elevations in an (n, 1) array in sample order."""
        return crossvault_middle(x, y, self.min_lb, self.x_span, self.y_span, tol=1e-6)

    def compute_bounds(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return the upper and lower elevations as two (n, 1) arrays.

        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return crossvault_bounds(x, y, thickness, self.min_lb, self.x_span, self.y_span, tol=1e-6)

    def compute_bounds_derivatives(
        self, x: Coordinates, y: Coordinates, thickness: float | None = None
    ) -> tuple[FloatArray, FloatArray, FloatArray, FloatArray, FloatArray, FloatArray]:
        """Return thickness and XY derivatives of the upper and lower elevations.

        Arrays are returned in this order: upper/lower thickness, upper X/Y,
        lower X/Y. Each has shape (n, 1).
        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return crossvault_bounds_derivatives(x, y, thickness, self.min_lb, self.x_span, self.y_span, tol=1e-6)

    def compute_bound_react(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> None:
        """Reaction bounds are currently unimplemented and return `None`."""
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return crossvault_bound_react(x, y, thickness, self.min_lb, self.x_span, self.y_span, tol=1e-6)

    def compute_bound_react_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> None:
        """Reaction-bound thickness derivatives are currently unimplemented and return `None`."""
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return crossvault_bound_react_derivatives(x, y, thickness, self.min_lb, self.x_span, self.y_span, tol=1e-6)
