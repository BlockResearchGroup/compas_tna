import math
from collections.abc import Sequence
from typing import Any

from numpy import array
from numpy import ones
from numpy import zeros

from compas.datastructures import Mesh
from compas_tna._typing import Coordinates
from compas_tna._typing import FloatArray
from compas_tna.diagrams.diagram_rectangular import create_ortho_mesh
from compas_tna.envelope.parametricenvelope import ParametricEnvelope


def barrelvault_envelope(
    rise: float = 1.0,
    span: float = 10.0,
    x0: float = 0.0,
    y_span: Coordinates = (0.0, 10.0),
    thickness: float = 0.50,
    min_lb: float = 0.0,
    nx: int = 20,
    ny: int = 10,
) -> tuple[Mesh, Mesh, Mesh]:
    """Create an envelope for a barrel vault (semi-circular arch) geometry with given parameters.

    Parameters
    ----------
    rise
        Height of the arch, by default 1.0
    span
        Span of the arch, by default 10.0
    x0
        Starting coordinate of the arch, by default 0.0
    y_span
        Span of the vault in y direction (perpendicular to arch), by default (0.0, 10.0)
    thickness
        Thickness of the vault, by default 0.50
    min_lb
        Parameter for lower bound in nodes in the boundary, by default 0.0
    nx
        Number of vertices in x direction, by default 20
    ny
        Number of vertices in y direction, by default 10

    Returns
    -------
    tuple[Mesh, Mesh, Mesh]
        The intrados, extrados, and middle meshes, in that order.
    """
    # Create base topology (rectangular mesh)
    x_span = (x0, x0 + span)
    base_topology = create_ortho_mesh(x_span=x_span, y_span=y_span, nx=nx, ny=ny)
    xyz0, faces_i = base_topology.to_vertices_and_faces()
    xi, yi, _ = array(xyz0).transpose()

    # Create middle surface
    zt = barrelvault_middle(xi, yi, rise, span, x0, min_lb)
    xyzt = array([xi, yi, zt.flatten()]).transpose()
    middle = Mesh.from_vertices_and_faces(xyzt, faces_i)
    middle.update_default_vertex_attributes(thickness=thickness)

    # Create upper and lower bounds
    zub, zlb = barrelvault_bounds(xi, yi, rise, span, x0, thickness, min_lb)
    xyzub = array([xi, yi, zub.flatten()]).transpose()
    xyzlb = array([xi, yi, zlb.flatten()]).transpose()

    extrados = Mesh.from_vertices_and_faces(xyzub, faces_i)
    intrados = Mesh.from_vertices_and_faces(xyzlb, faces_i)

    return intrados, extrados, middle


def barrelvault_middle(x: Coordinates, y: Coordinates, rise: float, span: float, x0: float, min_lb: float) -> FloatArray:
    """Compute middle of a barrel vault based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points (not used, but kept for consistency)
    rise
        Height of the arch
    span
        Span of the arch
    x0
        Starting coordinate of the arch
    min_lb
        Parameter for lower bound in nodes in the boundary

    Returns
    -------
    numpy.typing.NDArray[numpy.float64]
        An (n, 1) array of middle elevations in sample order.
    """
    # Calculate arch geometry
    radius = rise / 2 + (span**2 / (8 * rise))
    zc = radius - rise
    xc = span / 2 + x0

    z = zeros((len(x), 1))

    for i in range(len(x)):
        xi = x[i]
        # Clamp x to valid range
        if xi < x0:
            xi = x0
        elif xi > x0 + span:
            xi = x0 + span

        # Calculate z from circular arch equation
        radicand = radius**2 - (xi - xc) ** 2
        if radicand > 0:
            z[i] = math.sqrt(radicand) - zc
        else:
            z[i] = -min_lb

    return z


def barrelvault_bounds(x: Coordinates, y: Coordinates, rise: float, span: float, x0: float, thk: float, min_lb: float) -> tuple[FloatArray, FloatArray]:
    """Compute upper and lower bounds of a barrel vault based on the parameters.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points (not used, but kept for consistency)
    rise
        Height of the arch
    span
        Span of the arch
    x0
        Starting coordinate of the arch
    thk
        Thickness of the vault
    min_lb
        Parameter for lower bound in nodes in the boundary

    Returns
    -------
    tuple[numpy.typing.NDArray[numpy.float64], numpy.typing.NDArray[numpy.float64]]
        Two (n, 1) arrays in sample order, with upper bounds first.
    """
    # Calculate arch geometry
    radius = rise / 2 + (span**2 / (8 * rise))
    ri = radius - thk / 2  # intrados radius
    re = radius + thk / 2  # extrados radius
    zc = radius - rise
    xc = span / 2 + x0

    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb

    for i in range(len(x)):
        xi = x[i]
        # Clamp x to valid range
        if xi < x0:
            xi = x0
        elif xi > x0 + span:
            xi = x0 + span

        # Upper bound (extrados)
        radicand_ub = re**2 - (xi - xc) ** 2
        if radicand_ub > 0:
            ub[i] = math.sqrt(radicand_ub) - zc
        else:
            ub[i] = -min_lb

        # Lower bound (intrados)
        radicand_lb = ri**2 - (xi - xc) ** 2
        if radicand_lb > 0:
            lb[i] = math.sqrt(radicand_lb) - zc
        # else: lb[i] already set to -min_lb

    return ub, lb


def barrelvault_bounds_derivatives(x: Coordinates, y: Coordinates, rise: float, span: float, x0: float, thk: float, min_lb: float) -> tuple[FloatArray, FloatArray]:
    """Computes the sensitivities of upper and lower bounds in the x, y coordinates and thickness specified.

    Parameters
    ----------
    x
        x-coordinates of the points
    y
        y-coordinates of the points (not used, but kept for consistency)
    rise
        Height of the arch
    span
        Span of the arch
    x0
        Starting coordinate of the arch
    thk
        Thickness of the vault
    min_lb
        Parameter for lower bound in nodes in the boundary

    Returns
    -------
    tuple[numpy.typing.NDArray[numpy.float64], numpy.typing.NDArray[numpy.float64]]
        Upper and lower thickness derivatives as two (n, 1) arrays in sample order.
    """
    # Calculate arch geometry
    radius = rise / 2 + (span**2 / (8 * rise))
    ri = radius - thk / 2
    re = radius + thk / 2
    zc = radius - rise
    xc = span / 2 + x0

    ub = ones((len(x), 1))
    lb = ones((len(x), 1)) * -min_lb
    dub = zeros((len(x), 1))
    dlb = zeros((len(x), 1))

    for i in range(len(x)):
        xi = x[i]
        # Clamp x to valid range
        if xi < x0:
            xi = x0
        elif xi > x0 + span:
            xi = x0 + span

        # Upper bound (extrados)
        radicand_ub = re**2 - (xi - xc) ** 2
        if radicand_ub > 0:
            ze = math.sqrt(radicand_ub) - zc
            ub[i] = ze
            dub[i] = re / (2 * ze)

        # Lower bound (intrados)
        radicand_lb = ri**2 - (xi - xc) ** 2
        if radicand_lb > 0:
            zi = math.sqrt(radicand_lb) - zc
            lb[i] = zi
            dlb[i] = -ri / (2 * zi)

    return dub, dlb


def barrelvault_bound_react(x: Coordinates, y: Coordinates, rise: float, span: float, x0: float, thk: float, min_lb: float, fixed: Sequence[int] | None) -> None:
    """Compute the bounds on the reaction vector of the barrel vault."""
    # TODO: Implement if needed
    pass


def barrelvault_bound_react_derivatives(x: Coordinates, y: Coordinates, rise: float, span: float, x0: float, thk: float, min_lb: float, fixed: Sequence[int] | None) -> None:
    """Compute the sensitivities of the bounds on the reaction vector of the barrel vault."""
    # TODO: Implement if needed
    pass


class BarrelVaultEnvelope(ParametricEnvelope):
    """Circular barrel vault spanning in the X direction.

    Geometry is defined by width, span, rise, and the plan origin.
    Span, height, and thickness use a consistent model length unit. Surface
    meshes are generated at construction.
    """

    def __init__(
        self,
        rise: float = 1.0,
        span: float = 10.0,
        x0: float = 0.0,
        y_span: Coordinates = (0.0, 10.0),
        thickness: float = 0.50,
        min_lb: float = 0.0,
        nx: int = 20,
        ny: int = 10,
        **kwargs: Any,
    ) -> None:
        super().__init__(thickness=thickness, **kwargs)
        self.rise = rise
        self.span = span
        self.x0 = x0
        self.y_span = y_span
        self.min_lb = min_lb
        self.nx = nx
        self.ny = ny

        self.update_envelope()  # Generate the intra/extra/middle meshes

    @property
    def __data__(self) -> dict[str, Any]:
        data = super().__data__
        data["rise"] = self.rise
        data["span"] = self.span
        data["x0"] = self.x0
        data["y_span"] = self.y_span
        data["min_lb"] = self.min_lb
        data["nx"] = self.nx
        data["ny"] = self.ny
        return data

    def __str__(self) -> str:
        return f"BarrelVaultEnvelope(name={self.name})"

    def update_envelope(self) -> None:
        """Regenerate the intrados, extrados, and middle meshes in place."""
        intrados, extrados, middle = barrelvault_envelope(
            rise=self.rise,
            span=self.span,
            x0=self.x0,
            y_span=self.y_span,
            thickness=self.thickness,
            min_lb=self.min_lb,
            nx=self.nx,
            ny=self.ny,
        )
        self.intrados = intrados
        self.extrados = extrados
        self.middle = middle

    def compute_middle(self, x: Coordinates, y: Coordinates) -> FloatArray:
        """Return middle-surface elevations in an (n, 1) array in sample order."""
        return barrelvault_middle(x, y, self.rise, self.span, self.x0, self.min_lb)

    def compute_bounds(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return the upper and lower elevations as two (n, 1) arrays.

        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return barrelvault_bounds(x, y, self.rise, self.span, self.x0, thickness, self.min_lb)

    def compute_bounds_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return thickness derivatives of the upper and lower elevations.

        The two arrays have shape (n, 1) and are returned upper first.
        An explicit thickness also updates the stored thickness.
        """
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return barrelvault_bounds_derivatives(x, y, self.rise, self.span, self.x0, thickness, self.min_lb)

    def compute_bound_react(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> None:
        """Reaction bounds are currently unimplemented and return `None`."""
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return barrelvault_bound_react(x, y, self.rise, self.span, self.x0, thickness, self.min_lb, fixed)

    def compute_bound_react_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> None:
        """Reaction-bound thickness derivatives are currently unimplemented and return `None`."""
        if thickness is None:
            thickness = self.thickness
        else:
            self.thickness = thickness
        return barrelvault_bound_react_derivatives(x, y, self.rise, self.span, self.x0, thickness, self.min_lb, fixed)
