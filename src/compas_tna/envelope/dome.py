import math
from collections.abc import Sequence
from typing import Any

from numpy import array
from numpy import ones
from numpy import zeros

from compas.datastructures import Mesh
from compas_tna._typing import Coordinates
from compas_tna._typing import FloatArray
from compas_tna.diagrams.diagram_circular import create_circular_radial_spaced_mesh
from compas_tna.envelope.parametricenvelope import ParametricEnvelope


def dome_envelope(
    center: Coordinates = (5.0, 5.0),
    radius: float = 5.0,
    thickness: float = 0.50,
    min_lb: float = 0.0,
    n_hoops: int = 24,
    n_parallels: int = 40,
    r_oculus: float = 0.0,
) -> tuple[Mesh, Mesh, Mesh]:
    """Create an envelope for a dome geometry with given parameters.

    Parameters
    ----------
    center
        x, y coordinates of the center of the dome, by default (5.0, 5.0)
    radius
        The radius of the dome, by default 5.0
    thickness
        Thickness of the dome, by default 0.50
    min_lb
        Parameter for lower bound in nodes in the boundary, by default 0.0
    n_hoops
        Number of hoops for the mesh, by default 24
    n_parallels
        Number of parallels for the mesh, by default 40
    r_oculus
        Radius of the oculus (opening at the top), by default 0.0

    Returns
    -------
    tuple[Mesh, Mesh, Mesh]
        The intrados, extrados, and middle meshes, in that order.
    """
    # Create meshes for different radii
    middle = intrados = extrados = None
    for radius_current in [radius, radius - thickness / 2, radius + thickness / 2]:
        base_topology = create_circular_radial_spaced_mesh(
            center=center,
            radius=radius_current,
            n_hoops=n_hoops,
            n_parallels=n_parallels,
            r_oculus=r_oculus,
        )
        xyz0, faces_i = base_topology.to_vertices_and_faces()
        xi, yi, _ = array(xyz0).transpose()
        zt = dome_middle(xi, yi, radius_current, center=center)
        xyzt = array([xi, yi, zt.flatten()]).transpose()

        if radius_current == radius:
            middle = Mesh.from_vertices_and_faces(xyzt, faces_i)
        elif radius_current == radius - thickness / 2:
            intrados = Mesh.from_vertices_and_faces(xyzt, faces_i)
        elif radius_current == radius + thickness / 2:
            extrados = Mesh.from_vertices_and_faces(xyzt, faces_i)

    if middle is None or intrados is None or extrados is None:
        raise ValueError("The middle, intrados and extrados must have distinct radii.")

    # Set thickness attributes
    middle.update_default_vertex_attributes(thickness=thickness)
    intrados.update_default_vertex_attributes(thickness=thickness)
    extrados.update_default_vertex_attributes(thickness=thickness)

    return intrados, extrados, middle


def dome_middle(x: Coordinates, y: Coordinates, radius: float, center: Coordinates = (5.0, 5.0)) -> FloatArray:
    """Compute middle of the dome based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    radius
        The radius of the dome, by default 5.0
    center
        x, y coordinates of the center of the dome, by default (5.0, 5.0)

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        An (n, 1) array of middle elevations in sample order.
    """

    xc = center[0]
    yc = center[1]
    zt = ones((len(x), 1))

    for i in range(len(x)):
        zt2 = radius**2 - (x[i] - xc) ** 2 - (y[i] - yc) ** 2
        if zt2 > 0:
            zt[i] = math.sqrt(zt2)
        else:
            zt[i] = 0.0

    return zt


def dome_bounds(x: Coordinates, y: Coordinates, thk: float, min_lb: float, center: Coordinates = (5.0, 5.0), radius: float = 5.0) -> tuple[FloatArray, FloatArray]:
    """Compute upper and lower bounds of the dome based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the dome
    min_lb
        Parameter for lower bound in nodes in the boundary
    center
        x, y coordinates of the center of the dome, by default (5.0, 5.0)
    radius
        The radius of the dome, by default 5.0

    Returns
    -------
    tuple[numpy.typing.NDArray[numpy.float64], numpy.typing.NDArray[numpy.float64]]
        Two (n, 1) arrays in sample order, with upper bounds first.
    """

    xc = center[0]
    yc = center[1]
    ri = radius - thk / 2
    re = radius + thk / 2
    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb

    for i in range(len(x)):
        zi2 = ri**2 - (x[i] - xc) ** 2 - (y[i] - yc) ** 2
        ze2 = re**2 - (x[i] - xc) ** 2 - (y[i] - yc) ** 2
        ub[i] = math.sqrt(ze2)
        if zi2 > 0.0:
            lb[i] = math.sqrt(zi2)

    return ub, lb


def dome_bounds_derivatives(x: Coordinates, y: Coordinates, thk: float, min_lb: float, center: Coordinates = (5.0, 5.0), radius: float = 5.0) -> tuple[FloatArray, FloatArray]:
    """Compute sensitivities of upper and lower bounds of the dome based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the dome
    min_lb
        Parameter for lower bound in nodes in the boundary
    center
        x, y coordinates of the center of the dome, by default (5.0, 5.0)
    radius
        The radius of the dome, by default 5.0

    Returns
    -------
    tuple[numpy.typing.NDArray[numpy.float64], numpy.typing.NDArray[numpy.float64]]
        Upper and lower thickness derivatives as two (n, 1) arrays in sample order.
    """

    xc = center[0]
    yc = center[1]
    ri = radius - thk / 2
    re = radius + thk / 2
    dub = zeros((len(x), 1))
    dlb = zeros((len(x), 1))
    dubdx = zeros((len(x), len(x)))
    dubdy = zeros((len(x), len(x)))
    dlbdx = zeros((len(x), len(x)))
    dlbdy = zeros((len(x), len(x)))

    for i in range(len(x)):
        zi2 = ri**2 - (x[i] - xc) ** 2 - (y[i] - yc) ** 2
        ze2 = re**2 - (x[i] - xc) ** 2 - (y[i] - yc) ** 2
        ze = math.sqrt(ze2)
        dub[i] = 1 / 2 * re / ze
        dubdx[i, i] = 1 / 2 / ze * -2 * (x[i] - xc)
        dubdy[i, i] = 1 / 2 / ze * -2 * (y[i] - yc)
        if zi2 > 0.0:
            zi = math.sqrt(zi2)
            dlb[i] = -1 / 2 * ri / zi
            dlbdx[i, i] = 1 / 2 / zi * -2 * (x[i] - xc)
            dlbdy[i, i] = 1 / 2 / zi * -2 * (y[i] - yc)

    return dub, dlb


def dome_bound_react(x: Coordinates, y: Coordinates, thk: float, fixed: Sequence[int], center: Coordinates = (5.0, 5.0), radius: float = 5.0) -> FloatArray:
    """Computes the reaction bounds of a dome for a given thickness

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the dome
    fixed
        List with indexes of the fixed vertices
    center
        x, y coordinates of the center of the dome, by default (5.0, 5.0)
    radius
        The radius of the dome, by default 5.0

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        An (s, 2) array in support order with X and Y components, respectively.
    """
    [xc, yc] = center[:2]
    b = zeros((len(fixed), 2))

    for i in range(len(fixed)):
        i_ = fixed[i]
        theta = math.atan2((y[i_] - yc), (x[i_] - xc))
        x_ = thk / 2 * math.cos(theta)
        y_ = thk / 2 * math.sin(theta)
        b[i, 0] = x_
        b[i, 1] = y_

    return b


def dome_bound_react_derivatives(x: Coordinates, y: Coordinates, thk: float, fixed: Sequence[int], center: Coordinates = (5.0, 5.0), radius: float = 5.0) -> FloatArray:
    """Computes the reaction bounds derivatives of a dome for a given thickness

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points
    thk
        Thickness of the dome
    fixed
        List with indexes of the fixed vertices
    center
        x, y coordinates of the center of the dome, by default (5.0, 5.0)
    radius
        The radius of the dome, by default 5.0

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        An (s, 2) array in support order with X and Y components, respectively.
    """

    [xc, yc] = center[:2]
    db = zeros((len(fixed), 2))

    for i in range(len(fixed)):
        i_ = fixed[i]
        theta = math.atan2((y[i_] - yc), (x[i_] - xc))
        x_ = abs(1 / 2 * math.cos(theta))
        y_ = abs(1 / 2 * math.sin(theta))
        db[i, :] = [x_, y_]

    return db


class DomeEnvelope(ParametricEnvelope):
    """Spherical dome with a circular plan and an optional oculus.

    Geometry is defined by planar centre, radius, hoop and parallel counts, and oculus radius.
    Span, height, and thickness use a consistent model length unit. Surface
    meshes are generated at construction.
    """

    def __init__(
        self,
        center: Coordinates = (5.0, 5.0),
        radius: float = 5.0,
        thickness: float = 0.50,
        min_lb: float = 0.0,
        n_hoops: int = 24,
        n_parallels: int = 40,
        r_oculus: float = 0.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(thickness=thickness, **kwargs)
        self.center = center
        self.radius = radius
        self.min_lb = min_lb
        self.n_hoops = n_hoops
        self.n_parallels = n_parallels
        self.r_oculus = r_oculus

        self.update_envelope()  # Generate the intra/extra/middle meshes

    @property
    def __data__(self) -> dict[str, Any]:
        data = super().__data__
        data["center"] = self.center
        data["radius"] = self.radius
        data["min_lb"] = self.min_lb
        data["n_hoops"] = self.n_hoops
        data["n_parallels"] = self.n_parallels
        data["r_oculus"] = self.r_oculus
        return data

    def __str__(self) -> str:
        return f"DomeEnvelope(name={self.name})"

    def update_envelope(self) -> None:
        """Regenerate the intrados, extrados, and middle meshes in place."""
        intrados, extrados, middle = dome_envelope(
            center=self.center,
            radius=self.radius,
            thickness=self.thickness,
            min_lb=self.min_lb,
            n_hoops=self.n_hoops,
            n_parallels=self.n_parallels,
            r_oculus=self.r_oculus,
        )
        self.intrados = intrados
        self.extrados = extrados
        self.middle = middle

    def compute_middle(self, x: Coordinates, y: Coordinates) -> FloatArray:
        """Return middle-surface elevations in an (n, 1) array in sample order."""
        return dome_middle(x, y, self.radius, self.center)

    def compute_bounds(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return the upper and lower elevations as two (n, 1) arrays.

        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return dome_bounds(x, y, thickness, self.min_lb, self.center, self.radius)

    def compute_bounds_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return thickness derivatives of the upper and lower elevations.

        The two arrays have shape (n, 1) and are returned upper first.
        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return dome_bounds_derivatives(x, y, thickness, self.min_lb, self.center, self.radius)

    def compute_bound_react(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> FloatArray:
        """Return reaction bounds as an (s, 2) array.

        Supply the support indices in `fixed` to set the row order."""
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        if fixed is None:
            raise TypeError("Support indices are required.")
        return dome_bound_react(x, y, thickness, fixed, self.center, self.radius)

    def compute_bound_react_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> FloatArray:
        """Return reaction-bound thickness derivatives as an (s, 2) array.

        Supply the support indices in `fixed` to set the row order."""
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        if fixed is None:
            raise TypeError("Support indices are required.")
        return dome_bound_react_derivatives(x, y, thickness, fixed, self.center, self.radius)
