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


def pavillionvault_envelope(
    x_span: Coordinates = (0.0, 10.0),
    y_span: Coordinates = (0.0, 10.0),
    thickness: float = 0.50,
    min_lb: float = 0.0,
    n: int = 100,
    spr_angle: float = 0.0,
) -> tuple[Mesh, Mesh, Mesh]:
    """Create an envelope for a pavillion vault geometry with given parameters.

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
    spr_angle
        Springing angle, by default 0.0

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
    zt = pavillionvault_middle(xi, yi, x_span=x_span, y_span=y_span, spr_angle=spr_angle, tol=1e-6)
    xyzt = array([xi, yi, zt.flatten()]).transpose()
    middle = Mesh.from_vertices_and_faces(xyzt, faces_i)
    middle.update_default_vertex_attributes(thickness=thickness)

    # Create upper and lower bounds
    zub, zlb = pavillionvault_bounds(xi, yi, thickness, min_lb, x_span=x_span, y_span=y_span, spr_angle=spr_angle, tol=1e-6)
    xyzlb = array([xi, yi, zlb.flatten()]).transpose()
    intrados = Mesh.from_vertices_and_faces(xyzlb, faces_i)

    x_span_extra = (x_span[0] - thickness / 2 / math.cos(math.radians(spr_angle)), x_span[1] + thickness / 2 / math.cos(math.radians(spr_angle)))
    y_span_extra = (y_span[0] - thickness / 2 / math.cos(math.radians(spr_angle)), y_span[1] + thickness / 2 / math.cos(math.radians(spr_angle)))
    extra_topology = create_cross_mesh(x_span=x_span_extra, y_span=y_span_extra, n=n)
    xyz0, faces_i = extra_topology.to_vertices_and_faces()
    xi, yi, _ = array(xyz0).transpose()
    zub, zlb = pavillionvault_bounds(xi, yi, thickness, min_lb, x_span=x_span, y_span=y_span, spr_angle=spr_angle, tol=1e-6)
    xyzub = array([xi, yi, zub.flatten()]).transpose()
    extrados = Mesh.from_vertices_and_faces(xyzub, faces_i)

    return intrados, extrados, middle


def pavillionvault_middle(
    x: Coordinates, y: Coordinates, x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0), spr_angle: float = 0.0, tol: float = 1e-6
) -> FloatArray:
    """Compute middle of a pavillion vault based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    x_span
        Span of the vault in x direction, by default (0.0, 10.0)
    y_span
        Span of the vault in y direction, by default (0.0, 10.0)
    spr_angle
        Springing angle, by default 0.0
    tol
        Tolerance, by default 1e-6

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        An (n, 1) array of middle elevations in sample order.
    """

    x0, x1 = x_span
    y0, y1 = y_span

    if spr_angle == 0.0:
        z_ = 0.0
    else:
        alpha = 1 / math.cos(math.radians(spr_angle))
        z_ = (x1 - x0) / 2 * math.tan(math.radians(spr_angle))
        L = x1 * alpha
        Ldiff = L - x1
        x0, x1 = -Ldiff / 2, x1 + Ldiff / 2
        y0, y1 = -Ldiff / 2, y1 + Ldiff / 2

    rx = (x1 - x0) / 2
    ry = (y1 - y0) / 2

    z = zeros((len(x), 1))

    for i in range(len(x)):
        xi, yi = x[i], y[i]
        if (yi - y0) <= y1 / x1 * (xi - x0) + tol and (yi - y0) <= (y1 - y0) - (xi - x0) + tol:  # Q1
            z[i] = math.sqrt((ry) ** 2 - ((yi - y0) - ry) ** 2) - z_
        elif (yi - y0) >= y1 / x1 * (xi - x0) - tol and (yi - y0) >= (y1 - y0) - (xi - x0) - tol:  # Q3
            z[i] = math.sqrt((ry) ** 2 - ((yi - y0) - ry) ** 2) - z_
        elif (yi - y0) <= y1 / x1 * (xi - x0) + tol and (yi - y0) >= (y1 - y0) - (xi - x0) - tol:  # Q2
            z[i] = math.sqrt((rx) ** 2 - ((xi - x0) - rx) ** 2) - z_
        elif (yi - y0) >= y1 / x1 * (xi - x0) - tol and (yi - y0) <= (y1 - y0) - (xi - x0) + tol:  # Q4
            z[i] = math.sqrt((rx) ** 2 - ((xi - x0) - rx) ** 2) - z_
        else:
            print("Error Q. (x,y) = ({0},{1})".format(xi, yi))

    return z


def pavillionvault_bounds(
    x: Coordinates, y: Coordinates, thk: float, min_lb: float, x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0), spr_angle: float = 0.0, tol: float = 1e-6
) -> tuple[FloatArray, FloatArray]:
    """Compute upper and lower bounds of a pavillionvault based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the vault
    min_lb
        Parameter for lower bound in nodes in the boundary
    x_span
        Span of the vault in x direction, by default (0.0, 10.0)
    y_span
        Span of the vault in y direction, by default (0.0, 10.0)
    spr_angle
        Springing angle, by default 0.0
    tol
        Tolerance, by default 1e-6

    Returns
    -------
    tuple[numpy.typing.NDArray[numpy.float64], numpy.typing.NDArray[numpy.float64]]
        Two (n, 1) arrays in sample order, with upper bounds first.
    """

    x0, x1 = x_span
    y0, y1 = y_span

    if spr_angle == 0.0:
        z_ = 0.0
    else:
        alpha = 1 / math.cos(math.radians(spr_angle))
        z_ = (x1 - x0) / 2 * math.tan(math.radians(spr_angle))
        L = x1 * alpha
        Ldiff = L - x1
        x0, x1 = -Ldiff / 2, x1 + Ldiff / 2
        y0, y1 = -Ldiff / 2, y1 + Ldiff / 2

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

    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb

    for i in range(len(x)):
        xi, yi = x[i], y[i]
        intrados_null = False
        if yi > y1_lb or xi > x1_lb or xi < x0_lb or yi < y0_lb:
            intrados_null = True
        if (yi - y0) <= y1 / x1 * (xi - x0) + tol and (yi - y0) <= (y1 - y0) - (xi - x0) + tol:  # Q1
            ub[i] = math.sqrt((ry_ub) ** 2 - ((yi - y0_ub) - ry_ub) ** 2) - z_
            if not intrados_null:
                lb[i] = math.sqrt((ry_lb) ** 2 - ((yi - y0_lb) - ry_lb) ** 2) - z_
        elif (yi - y0) >= y1 / x1 * (xi - x0) - tol and (yi - y0) >= (y1 - y0) - (xi - x0) - tol:  # Q3
            ub[i] = math.sqrt((ry_ub) ** 2 - ((yi - y0_ub) - ry_ub) ** 2) - z_
            if not intrados_null:
                lb[i] = math.sqrt((ry_lb) ** 2 - ((yi - y0_lb) - ry_lb) ** 2) - z_
        elif (yi - y0) <= y1 / x1 * (xi - x0) + tol and (yi - y0) >= (y1 - y0) - (xi - x0) - tol:  # Q2
            ub[i] = math.sqrt((rx_ub) ** 2 - ((xi - x0_ub) - rx_ub) ** 2) - z_
            if not intrados_null:
                lb[i] = math.sqrt((rx_lb) ** 2 - ((xi - x0_lb) - rx_lb) ** 2) - z_
        elif (yi - y0) >= y1 / x1 * (xi - x0) - tol and (yi - y0) <= (y1 - y0) - (xi - x0) + tol:  # Q4
            ub[i] = math.sqrt((rx_ub) ** 2 - ((xi - x0_ub) - rx_ub) ** 2) - z_
            if not intrados_null:
                lb[i] = math.sqrt((rx_lb) ** 2 - ((xi - x0_lb) - rx_lb) ** 2) - z_
        else:
            print("Error Q. (x,y) = ({0},{1})".format(xi, yi))

    return ub, lb


def pavillionvault_bounds_derivatives(
    x: Coordinates, y: Coordinates, thk: float, min_lb: float, x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0), tol: float = 1e-6
) -> tuple[FloatArray, FloatArray]:
    """Computes the sensitivities of upper and lower bounds in the x, y coordinates and thickness specified.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the vault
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
    tuple[numpy.typing.NDArray[numpy.float64], numpy.typing.NDArray[numpy.float64]]
        Upper and lower thickness derivatives as two (n, 1) arrays in sample order.
    """

    x0, x1 = x_span
    y0, y1 = y_span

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

    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb
    dub = zeros((len(x), 1))
    dlb = zeros((len(x), 1))

    for i in range(len(x)):
        xi, yi = x[i], y[i]
        intrados_null = False
        if yi > y1_lb or xi > x1_lb or xi < x0_lb or yi < y0_lb:
            intrados_null = True
        if (yi - y0) <= y1 / x1 * (xi - x0) + tol and (yi - y0) <= (y1 - y0) - (xi - x0) + tol:  # Q1
            ub[i] = math.sqrt((ry_ub) ** 2 - ((yi - y0_ub) - ry_ub) ** 2)
            dub[i] = 1 / 2 * ry_ub / ub[i]
            if not intrados_null:
                lb[i] = math.sqrt((ry_lb) ** 2 - ((yi - y0_lb) - ry_lb) ** 2)
                dlb[i] = -1 / 2 * ry_lb / lb[i]
        elif (yi - y0) >= y1 / x1 * (xi - x0) - tol and (yi - y0) >= (y1 - y0) - (xi - x0) - tol:  # Q3
            ub[i] = math.sqrt((ry_ub) ** 2 - ((yi - y0_ub) - ry_ub) ** 2)
            dub[i] = 1 / 2 * ry_ub / ub[i]
            if not intrados_null:
                lb[i] = math.sqrt((ry_lb) ** 2 - ((yi - y0_lb) - ry_lb) ** 2)
                dlb[i] = -1 / 2 * ry_lb / lb[i]
        elif (yi - y0) <= y1 / x1 * (xi - x0) + tol and (yi - y0) >= (y1 - y0) - (xi - x0) - tol:  # Q2
            ub[i] = math.sqrt((rx_ub) ** 2 - ((xi - x0_ub) - rx_ub) ** 2)
            dub[i] = 1 / 2 * rx_ub / ub[i]
            if not intrados_null:
                lb[i] = math.sqrt((rx_lb) ** 2 - ((xi - x0_lb) - rx_lb) ** 2)
                dlb[i] = -1 / 2 * rx_lb / lb[i]
        elif (yi - y0) >= y1 / x1 * (xi - x0) - tol and (yi - y0) <= (y1 - y0) - (xi - x0) + tol:  # Q4
            ub[i] = math.sqrt((rx_ub) ** 2 - ((xi - x0_ub) - rx_ub) ** 2)
            dub[i] = 1 / 2 * rx_ub / ub[i]
            if not intrados_null:
                lb[i] = math.sqrt((rx_lb) ** 2 - ((xi - x0_lb) - rx_lb) ** 2)
                dlb[i] = -1 / 2 * rx_lb / lb[i]
        else:
            print("Error Q. (x,y) = ({0},{1})".format(xi, yi))

    return dub, dlb  # ub, lb


def pavillionvault_bound_react(
    x: Coordinates, y: Coordinates, thk: float, fixed: Sequence[int], x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0)
) -> FloatArray:
    """Computes the reaction bounds of a pavillion vault for a given thickness

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the vault
    fixed
        The list with indexes of the fixed vertices
    x_span
        Span of the vault in x direction, by default (0.0, 10.0)
    y_span
        Span of the vault in y direction, by default (0.0, 10.0)

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        An (s, 2) array in support order with X and Y components, respectively.
    """

    x0, x1 = x_span
    y0, y1 = y_span
    b = zeros((len(fixed), 2))

    for i in range(len(fixed)):
        index = fixed[i]
        xi, yi = x[index], y[index]
        if xi == x0:
            b[[i], :] += [-thk / 2, 0]
        elif xi == x1:
            b[i, :] += [+thk / 2, 0]
        if yi == y0:
            b[i, :] += [0, -thk / 2]
        elif yi == y1:
            b[i, :] += [0, +thk / 2]

    return abs(b)


def pavillionvault_bound_react_derivatives(
    x: Coordinates, y: Coordinates, thk: float, fixed: Sequence[int], x_span: Coordinates = (0.0, 10.0), y_span: Coordinates = (0.0, 10.0)
) -> FloatArray:
    """Computes the sensitivities of the reaction bounds of a pavillion vault for a given thickness

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the vault
    fixed
        The list with indexes of the fixed vertices
    x_span
        Span of the vault in x direction, by default (0.0, 10.0)
    y_span
        Span of the vault in y direction, by default (0.0, 10.0)

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        An (s, 2) array in support order with X and Y components, respectively.
    """

    x0, x1 = x_span
    y0, y1 = y_span
    db = zeros((len(fixed), 2))

    for i in range(len(fixed)):
        index = fixed[i]
        xi, yi = x[index], y[index]
        if xi == x0:
            db[i, :] += [-1 / 2, 0]
        elif xi == x1:
            db[i, :] += [+1 / 2, 0]
        if yi == y0:
            db[i, :] += [0, -1 / 2]
        elif yi == y1:
            db[i, :] += [0, +1 / 2]

    return abs(db)


class PavillionVaultEnvelope(ParametricEnvelope):
    """Pavilion vault over a rectangular plan.

    Geometry is defined by the X and Y spans, mesh resolution, and springing angle in degrees.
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
        spr_angle: float = 0.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(thickness=thickness, **kwargs)
        self.x_span = x_span
        self.y_span = y_span
        self.min_lb = min_lb
        self.n = n
        self.spr_angle = spr_angle

        self.update_envelope()  # Generate the intra/extra/middle meshes

    @property
    def __data__(self) -> dict[str, Any]:
        data = super().__data__
        data["x_span"] = self.x_span
        data["y_span"] = self.y_span
        data["min_lb"] = self.min_lb
        data["n"] = self.n
        data["spr_angle"] = self.spr_angle
        return data

    def __str__(self) -> str:
        return f"PavillionVaultEnvelope(name={self.name})"

    def update_envelope(self) -> None:
        """Regenerate the intrados, extrados, and middle meshes in place."""
        intrados, extrados, middle = pavillionvault_envelope(
            x_span=self.x_span, y_span=self.y_span, thickness=self.thickness, min_lb=self.min_lb, n=self.n, spr_angle=self.spr_angle
        )
        self.intrados = intrados
        self.extrados = extrados
        self.middle = middle

    def compute_middle(self, x: Coordinates, y: Coordinates) -> FloatArray:
        """Return middle-surface elevations in an (n, 1) array in sample order."""
        return pavillionvault_middle(x, y, x_span=self.x_span, y_span=self.y_span, spr_angle=self.spr_angle, tol=1e-6)

    def compute_bounds(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return the upper and lower elevations as two (n, 1) arrays.

        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return pavillionvault_bounds(x, y, thickness, self.min_lb, x_span=self.x_span, y_span=self.y_span, spr_angle=self.spr_angle, tol=1e-6)

    def compute_bounds_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return thickness derivatives of the upper and lower elevations.

        The two arrays have shape (n, 1) and are returned upper first.
        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return pavillionvault_bounds_derivatives(x, y, thickness, self.min_lb, x_span=self.x_span, y_span=self.y_span, tol=1e-6)

    def compute_bound_react(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> FloatArray:
        """Evaluate reaction bounds for the pavilion vault.

        Pass the support indices in the desired output order. The result
        is an (n, 2) array with one row per support.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        if fixed is None:
            raise TypeError("Support indices are required.")
        return pavillionvault_bound_react(x, y, thickness, fixed, x_span=self.x_span, y_span=self.y_span)

    def compute_bound_react_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> FloatArray:
        """Evaluate reaction-bound thickness derivatives for the pavilion vault.

        Pass the support indices in the desired output order. The result
        is an (n, 2) array with one row per support.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        if fixed is None:
            raise TypeError("Support indices are required.")
        return pavillionvault_bound_react_derivatives(x, y, thickness, fixed, x_span=self.x_span, y_span=self.y_span)
