import math
from collections.abc import Sequence
from typing import Any
from typing import Literal
from typing import Never
from typing import Optional
from typing import Self

import numpy as np
from compas_cgal.projection import pull_points_on_mesh
from numpy import any
from numpy import asarray
from numpy import isnan
from numpy import nan
from scipy.interpolate import griddata

from compas.datastructures import Mesh
from compas_tna._typing import Coordinates
from compas_tna.diagrams import FormDiagram
from compas_tna.envelope import Envelope


def griddata_project(xy: list[list[float]], xyz_target: list[list[float]]) -> list[float]:
    """Project a set of XY points onto a target point cloud using griddata interpolation.

    Parameters
    ----------
    xy : list[list[float]]
        The XY coordinates of the points to project.
    xyz_target : list[list[float]]
        The XYZ coordinates of the target points.

    Returns
    -------
    list[float]
        The interpolated (projected) Z coordinates.
    """
    xy = np.asarray(xy)
    xy_target = np.asarray(xyz_target)[:, :2]
    z_target = np.asarray(xyz_target)[:, 2]

    # Initial interpolation
    z_proj = griddata(xy_target, z_target, xy, method="linear", fill_value=nan)

    # Handle NaNs (outside convex hull)
    mask = isnan(z_proj)
    if any(mask):
        z_proj[mask] = griddata(xy_target, z_target, xy[mask], method="nearest")

    return z_proj.tolist()


def sanitize_envelope_mesh(mesh: Mesh, precision: Optional[int] = None) -> Mesh:
    """Prepare an input mesh for use as an envelope surface.

    The input mesh is copied, coincident vertices are welded, the resulting
    topology is validated, adjacent face cycles are unified, and the mesh is
    oriented such that its area-weighted average normal points upward.

    This function does not remesh the surface or modify the input mesh. It also
    does not verify that the surface is single-valued in the vertical direction.

    Parameters
    ----------
    mesh : :class:`compas.datastructures.Mesh`
        The envelope mesh to sanitize.
    precision : int, optional
        The precision used by :meth:`Mesh.weld` to identify coincident vertices.

    Returns
    -------
    :class:`compas.datastructures.Mesh`
        A sanitized copy of the input mesh.

    Raises
    ------
    ValueError
        If welding produces degenerate faces, or if the resulting mesh is
        disconnected, non-manifold, or cannot be cycle-unified.

    """
    mesh_ = mesh.copy(cls=Mesh)
    mesh_.weld(precision=precision)

    degenerate = [face for face in mesh_.faces() if len(mesh_.face_vertices(face)) < 3 or mesh_.face_area(face) <= 0.0]
    if degenerate:
        raise ValueError(f"Envelope mesh has degenerate faces after welding: {degenerate}")

    if not mesh_.is_connected():
        raise ValueError("Envelope mesh must be connected after welding.")

    if not mesh_.is_manifold():
        raise ValueError("Envelope mesh must be manifold after welding.")

    try:
        mesh_.unify_cycles()
    except Exception as error:
        raise ValueError("Envelope mesh face cycles could not be unified.") from error

    if mesh_.normal()[2] < 0.0:
        mesh_.flip_cycles()

    return mesh_


def interpolate_middle_mesh(intrados: Mesh, extrados: Mesh) -> Mesh:
    """Interpolate a middle mesh between intrados and extrados meshes.

    The intrados vertices are projected vertically onto the extrados. The
    resulting middle mesh therefore retains the XY coordinates and topology of
    the intrados, including at creases. Local thickness is obtained by
    correcting the vertical separation with the Z component of the middle-mesh
    vertex normal.

    Parameters
    ----------
    intrados : Mesh
        The intrados surface mesh.
    extrados : Mesh
        The extrados surface mesh.

    Returns
    -------
    Mesh
        The interpolated middle mesh with normal-corrected thickness stored.
    """

    points, faces = intrados.to_vertices_and_faces()

    directions = [[0.0, 0.0, 1.0] for _ in points]
    pulled_points = pull_points_on_mesh(points, directions, extrados)

    midpoints = []
    vertical_gaps = []

    for lower, upper in zip(points, pulled_points):
        vertical_gap = upper[2] - lower[2]
        if vertical_gap <= 1e-8:
            raise ValueError("Extrados must be vertically above the intrados at every intrados vertex.")
        midpoints.append([lower[0], lower[1], 0.5 * (lower[2] + upper[2])])
        vertical_gaps.append(vertical_gap)

    middle = Mesh.from_vertices_and_faces(midpoints, faces)

    for vertex, vertical_gap in zip(middle.vertices(), vertical_gaps):
        nz = abs(middle.vertex_normal(vertex)[2])
        middle.vertex_attribute(vertex, "thickness", vertical_gap * nz)

    return middle


def offset_from_middle(middle: Mesh, fixed_xy: bool = True) -> tuple[Mesh, Mesh]:
    """
    Offset a middle surface mesh to obtain extrados and intrados meshes using thickness attributes.

    This function properly handles curved surfaces by using the normal vector
    and the thickness measured perpendicular to the surface.

    Parameters
    ----------
    middle : Mesh
        The middle surface mesh with thickness attributes per vertex.
    fixed_xy : bool, optional
        If True, extrados/intrados will have the same XY as the middle mesh,
        and only Z will be offset (with normal correction).
        If False, full 3D normal offset is used.

    Returns
    -------
    tuple[Mesh, Mesh]
        (intrados, extrados) offset meshes.
    """
    extrados = middle.copy()
    intrados = middle.copy()

    for key in middle.vertices():
        x, y, z = middle.vertex_coordinates(key)
        nx, ny, nz = middle.vertex_normal(key)

        # Get thickness for this specific vertex (should be normal-based)
        thickness = middle.vertex_attribute(key, "thickness")
        if thickness is None:
            thickness = 0.5
        half_thick = 0.5 * thickness

        if fixed_xy:
            # Prevent division by zero for horizontal normals
            if abs(nz) < 1e-8:
                raise ValueError(f"Normal at vertex {key} is (almost) horizontal: {nx, ny, nz}")
            dz = half_thick / nz
            extrados_z = z + dz
            intrados_z = z - dz
            extrados.vertex_attribute(key, "z", extrados_z)
            intrados.vertex_attribute(key, "z", intrados_z)
        else:
            # Full 3D normal offset - this is the most accurate for curved surfaces
            extrados.vertex_attributes(
                key,
                "xyz",
                [x + half_thick * nx, y + half_thick * ny, z + half_thick * nz],
            )
            intrados.vertex_attributes(
                key,
                "xyz",
                [x - half_thick * nx, y - half_thick * ny, z - half_thick * nz],
            )

    return intrados, extrados


def project_mesh_to_target_vertical(mesh: Mesh, target: Mesh) -> None:
    """Project a mesh vertically (in Z direction) onto a target mesh.

    Parameters
    ----------
    mesh : Mesh
        The mesh to be projected.
    target : Mesh
        The target mesh to project onto.

    Returns
    -------
    None
        The mesh is modified in place.
    """
    z_target = griddata_project(mesh.vertices_attributes("xy"), target.vertices_attributes("xyz"))

    for key, i in enumerate(mesh.vertices()):
        mesh.vertex_attribute(key, "z", z_target[i])


def pattern_inverse_height_thickness(pattern: Mesh, tmin: Optional[float] = None, tmax: Optional[float] = None) -> None:
    """Set variable thickness based on inverse height.

    Parameters
    ----------
    pattern : Mesh
        The mesh to apply thickness to.
    tmin : float, optional
        Minimum thickness. If None, will be calculated as 3/1000 of the diagonal of the xy bounding box.
    tmax : float, optional
        Maximum thickness. If None, will be calculated as 50/1000 of the diagonal of the xy bounding box.
    """
    x: list[float] = pattern.vertices_attribute(name="x")
    xmin = min(x)
    xmax = max(x)
    dx = xmax - xmin

    y: list[float] = pattern.vertices_attribute(name="y")
    ymin = min(y)
    ymax = max(y)
    dy = ymax - ymin

    d = (dx**2 + dy**2) ** 0.5

    tmin = tmin or 3 * d / 1000
    tmax = tmax or 50 * d / 1000

    pattern.update_default_vertex_attributes(thickness=0)
    zvalues: list[float] = pattern.vertices_attribute(name="z")
    zmin = min(zvalues)
    zmax = max(zvalues)

    for vertex in pattern.vertices():
        point = pattern.vertex_point(vertex)
        z = (point.z - zmin) / (zmax - zmin)
        thickness = (1 - z) * (tmax - tmin) + tmin
        pattern.vertex_attribute(vertex, name="thickness", value=thickness)


class MeshEnvelope(Envelope):
    """Envelope sampled from intrados, extrados, and middle meshes.

    Use the factories to build the missing surfaces from paired meshes or a
    middle mesh. Lengths and thicknesses use the same model unit. The mesh
    operations project onto surfaces and write loads, bounds, or targets
    onto form diagrams in place.
    """

    def __init__(
        self,
        intrados: Mesh | None = None,
        extrados: Mesh | None = None,
        middle: Mesh | None = None,
        fill: Mesh | None = None,
        thickness: float = 0.5,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)

        self.intrados = intrados
        self.extrados = extrados
        self.middle = middle
        self.fill = fill

        # Thickness property
        self._thickness = thickness

    def __str__(self) -> str:
        return f"MeshEnvelope(name={self.name})"

    @property
    def __data__(self) -> dict[str, Any]:
        data = super().__data__
        data["intrados"] = self.intrados
        data["extrados"] = self.extrados
        data["middle"] = self.middle
        data["fill"] = self.fill
        data["thickness"] = self._thickness
        return data

    # =============================================================================
    # Factory methods
    # =============================================================================

    @classmethod
    def from_meshes(cls, intrados: Mesh, extrados: Mesh, middle: Mesh | None = None) -> Self:
        """Construct an envelope from intrados and extrados meshes.

        Parameters
        ----------
        intrados : Mesh
            The intrados surface mesh of the envelope.
        extrados : Mesh
            The extrados surface mesh of the envelope.
        middle : Mesh, optional
            The middle surface mesh of the envelope.

        Returns
        -------
        :class:`Envelope`

        """
        envelope = cls()
        envelope.intrados = sanitize_envelope_mesh(intrados)
        envelope.extrados = sanitize_envelope_mesh(extrados)
        if middle is not None:
            envelope.middle = sanitize_envelope_mesh(middle)
        else:
            envelope.middle = interpolate_middle_mesh(envelope.intrados, envelope.extrados)

        return envelope

    @classmethod
    def from_middle_mesh(cls, mesh: Mesh, thickness: float | None = None) -> Self:
        """Construct an envelope from a mesh with specified thickness.

        Parameters
        ----------
        mesh : :class:`compas.datastructures.Mesh`
            The middle mesh from which to create the envelope.
        thickness : float, optional
            The thickness of the envelope. If None, uses thickness values stored on the mesh vertices.

        Returns
        -------
        :class:`Envelope`

        """
        envelope = cls()

        envelope.middle = sanitize_envelope_mesh(mesh)

        if thickness is not None:
            envelope.thickness = thickness

            # Create intrados and extrados using thickness from middle mesh
            intrados, extrados = offset_from_middle(envelope.middle)
            envelope.intrados = sanitize_envelope_mesh(intrados)
            envelope.extrados = sanitize_envelope_mesh(extrados)

        return envelope

    @classmethod
    def from_formdiagram(cls, formdiagram: FormDiagram, thickness: float | None = None) -> Self:
        """Construct an envelope from a FormDiagram with specified thickness.

        Parameters
        ----------
        formdiagram : FormDiagram
            The form diagram to create the envelope from.
        thickness : float, optional
            The thickness of the envelope. If None, uses thickness values stored in formdiagram vertices.

        Returns
        -------
        :class:`Envelope`

        """
        return cls.from_middle_mesh(formdiagram, thickness)

    # =============================================================================
    # Properties
    # =============================================================================

    @property
    def thickness(self) -> float:
        """Get the average thickness of the envelope.

        Returns
        -------
        float
            The average thickness of the envelope.
        """
        if self.middle is not None:
            # Return average thickness from middle mesh vertices
            thicknesses = []
            for key in self.middle.vertices():
                thickness = self.middle.vertex_attribute(key, "thickness")
                if thickness is not None:
                    thicknesses.append(thickness)

            if thicknesses:
                return sum(thicknesses) / len(thicknesses)

        return self._thickness

    @thickness.setter
    def thickness(self, value: float) -> None:
        """Set a uniform thickness for all vertices of the envelope.

        Parameters
        -------
        value : float
            The thickness value to set for all vertices.
        """
        self._thickness = value

        # Update middle mesh if it exists
        if self.middle is not None:
            for key in self.middle.vertices():
                self.middle.vertex_attribute(key, "thickness", value)

    @property
    def is_parametric(self) -> bool:
        """Check if the envelope is parametric."""
        return False

    # =============================================================================
    # Geometric operations
    # =============================================================================

    def set_variable_thickness(self, tmin: Optional[float] = None, tmax: Optional[float] = None) -> None:
        """Set variable thickness based on inverse height using the pattern_inverse_height_thickness function.

        This method applies thickness variation based on the height of vertices in the middle mesh,
        where higher vertices get thinner thickness and lower vertices get thicker thickness.

        Parameters
        -------
        tmin : float, optional
            Minimum thickness. If None, will be calculated as 3/1000 of the diagonal of the xy bounding box.
        tmax : float, optional
            Maximum thickness. If None, will be calculated as 50/1000 of the diagonal of the xy bounding box.
        """
        if self.middle is None:
            raise ValueError("Middle mesh is not available. Cannot set variable thickness.")

        # Apply the pattern_inverse_height_thickness function to the middle mesh
        pattern_inverse_height_thickness(self.middle, tmin=tmin, tmax=tmax)

        # Update intrados and extrados meshes
        self.intrados, self.extrados = offset_from_middle(self.middle)

    def compute_volume(self) -> float:
        """Compute and returns the volume of the structure based on the area and thickness in the data.

        Returns
        -------
        float
            The total volume of the structure.

        """
        if self.middle is None:
            raise ValueError("Middle mesh is not available. Cannot compute volume.")

        middle = self.middle
        total_volume = 0.0

        # Use variable thickness from middle mesh vertices
        for vertex in middle.vertices():
            thickness = middle.vertex_attribute(vertex, "thickness")
            if thickness is None:
                thickness = self._thickness
            vertex_area = middle.vertex_area(vertex)  # should be projected area
            vertex_volume = thickness * vertex_area
            total_volume += vertex_volume

        return total_volume

    def compute_selfweight(self) -> float:
        """Compute and returns the total selfweight of the structure based on the area and thickness in the data.

        Returns
        -------
        float
            The total selfweight of the structure.

        """
        if self.middle is None:
            if self.intrados is not None and self.extrados is not None:
                self.middle = interpolate_middle_mesh(self.intrados, self.extrados)
            else:
                raise ValueError("Middle mesh is not available and cannot be interpolated.")

        middle = self.middle
        rho = self.rho
        total_selfweight = 0.0

        # Use variable thickness from middle mesh vertices
        for vertex in middle.vertices():
            thickness = middle.vertex_attribute(vertex, "thickness")
            if thickness is None:
                thickness = self._thickness
            vertex_area = middle.vertex_area(vertex)
            vertex_volume = thickness * vertex_area
            vertex_weight = vertex_volume * rho
            total_selfweight += vertex_weight

        return total_selfweight

    def compute_area(self) -> float:
        """Compute the area of the middle mesh in squared model length units.

        Returns
        -------
        float
            The middle mesh area.
        """
        if self.middle is None:
            raise ValueError("Middle mesh is not available. Cannot compute area.")

        return self.middle.area()

    # =============================================================================
    # Loads operations
    # =============================================================================

    def apply_selfweight_to_formdiagram(self, formdiagram: FormDiagram, normalize: bool = True) -> None:
        """Apply selfweight to the nodes of a form diagram based on the middle surface and local thicknesses.

        Parameters
        ----------
        formdiagram : FormDiagram
            The form diagram to apply selfweight to.
        normalize : bool, optional
            Whether or not normalize the selfweight to match the computed total selfweight, by default True

        Returns
        -------
        None
            The FormDiagram is modified in place

        """
        # Step 1: Check that middle mesh is present
        if self.middle is None:
            if self.intrados is not None and self.extrados is not None:
                self.middle = interpolate_middle_mesh(self.intrados, self.extrados)
            else:
                raise ValueError("Middle mesh is not set. Please set the middle mesh before applying selfweight.")

        # Step 2: Compute the selfweight of the shell
        total_selfweight = self.compute_selfweight()

        # Step 3: Sync thickness to the form diagram
        self.sync_thickness_to_formdiagram(formdiagram)

        # Step 4: Copy the form diagram and project it onto the middle mesh vertically
        form_ = formdiagram.copy()
        project_mesh_to_target_vertical(form_, self.middle)

        for face in list(form_.faces_where(_is_loaded=False)):
            form_.delete_face(face)

        # Step 5: Compute and lump selfweight at vertices
        total_pz = 0.0
        for vertex in form_.vertices():
            # Get vertex area and thickness
            vertex_area = form_.vertex_area(vertex)
            thickness = form_.vertex_attribute(vertex, "thickness")

            # Compute selfweight contribution (negative for downward direction)
            pz = -vertex_area * thickness * self.rho

            # Store in form diagram
            formdiagram.vertex_attribute(vertex, "pz", pz)
            total_pz += abs(pz)  # Sum absolute values for normalization

        # Step 6: Scale to match total selfweight if normalize=True
        scale_factor = total_selfweight / total_pz if total_pz > 0 else 1.0
        if normalize and total_pz > 0:
            for vertex in formdiagram.vertices():
                pz = formdiagram.vertex_attribute(vertex, "pz")
                formdiagram.vertex_attribute(vertex, "pz", pz * scale_factor)

        total_applied = sum(abs(formdiagram.vertex_attribute(vertex, "pz")) for vertex in formdiagram.vertices())
        print("Selfweight applied to form diagram.")
        print(f"Envelope selfweight: {total_selfweight:.1f}")
        print(f"Tributary selfweight before scaling: {total_pz:.1f}")
        print(f"Required scale factor: {scale_factor:.3f}")
        print(f"Normalization applied: {normalize}")
        print(f"Total applied load: {total_applied:.1f}")

    def apply_fill_weight_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply fill weight to the nodes of a form diagram based on the fill surface and local thicknesses."""
        if self.fill is None or self.extrados is None:
            raise ValueError("Fill mesh is not set. Please set the fill mesh and extrados before applying fill weight.")

        # Step 2: Copy the form diagram for projection
        form_fill = formdiagram.copy()  # For upper bound (extrados)
        form_ub = formdiagram.copy()  # For lower bound (intrados)
        form_zero = formdiagram.copy()  # For zero bound (extrados)
        form_zero.vertices_attribute("z", 0.0)
        for face in list(form_zero.faces_where(_is_loaded=False)):
            form_zero.delete_face(face)

        # Step 3: Project form diagram onto extrados (upper bound)
        project_mesh_to_target_vertical(form_fill, self.fill)
        project_mesh_to_target_vertical(form_ub, self.extrados)

        fill_weight = 0.0

        # Step 4: Collect heights and assign to form diagram
        for vertex in formdiagram.vertices():
            if vertex in form_ub.vertices() and vertex in form_fill.vertices():
                # Get z coordinates from projected meshes
                _, _, z_fill = form_fill.vertex_coordinates(vertex)
                _, _, z_ub = form_ub.vertex_coordinates(vertex)
                a0 = form_zero.vertex_area(vertex)

                if z_fill < z_ub:
                    z_fill = z_ub

                zdiff = z_fill - z_ub
                pz_fill = -a0 * zdiff * self.rho_fill
                pz0 = formdiagram.vertex_attribute(vertex, "pz")
                formdiagram.vertex_attribute(vertex, "pz", pz_fill + pz0)
                fill_weight += abs(pz_fill)

                # Store z_fill
                formdiagram.vertex_attribute(vertex, "zfill", z_fill)
            else:
                print(f"Warning: Vertex {vertex} not found in projected meshes")

        sum_pz = sum(abs(asarray(formdiagram.vertices_attribute("pz"))))

        print(f"Fill weight applied to form diagram. Fill load: {fill_weight:.1f}")
        print(f"Total Load: {sum_pz:.1f}")

    # =============================================================================
    # Envelope and target projection operations
    # =============================================================================

    def apply_bounds_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply envelope bounds to a form diagram based on the intrados and extrados surfaces.

        This method projects the form diagram onto both intrados and extrados surfaces
        and assigns the heights to 'ub' (upper bound) and 'lb' (lower bound) properties.

        Parameters
        ----------
        formdiagram : FormDiagram
            The form diagram to apply bounds to.

        Returns
        -------
        None
            The FormDiagram is modified in place.
        """
        # Step 1: Check that intrados and extrados are present
        if self.intrados is None or self.extrados is None:
            raise ValueError("Intra/Extrados not set. Please set them before applying bounds.")

        # Step 2: Copy the form diagram for projection
        form_ub = formdiagram.copy()  # For upper bound (extrados)
        form_lb = formdiagram.copy()  # For lower bound (intrados)

        # Step 3: Project form diagram onto extrados (upper bound)
        project_mesh_to_target_vertical(form_ub, self.extrados)
        project_mesh_to_target_vertical(form_lb, self.intrados)

        # Step 4: Collect heights and assign to form diagram
        for vertex in formdiagram.vertices():
            if vertex in form_ub.vertices() and vertex in form_lb.vertices():
                # Get z coordinates from projected meshes
                _, _, z_ub = form_ub.vertex_coordinates(vertex)
                _, _, z_lb = form_lb.vertex_coordinates(vertex)

                # Assign to form diagram
                formdiagram.vertex_attribute(vertex, "ub", z_ub)
                formdiagram.vertex_attribute(vertex, "lb", z_lb)
            else:
                print(f"Warning: Vertex {vertex} not found in projected meshes")
                # Set default values if vertex not found
                formdiagram.vertex_attribute(vertex, "ub", float("inf"))
                formdiagram.vertex_attribute(vertex, "lb", float("-inf"))

    def apply_target_heights_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply target heights to a form diagram based on the Envelope middle surface.

        This method projects the form diagram onto the Envelope middle surface
        and assigns the heights to 'target' property. This assignment can later be used to compute a bestfit optimization.
        """
        if self.middle is None:
            raise ValueError("Middle mesh is not set. Please set the middle mesh before applying target heights.")

        # Step 1: Copy the form diagram for projection
        form_target = formdiagram.copy()  # For upper bound (extrados)

        project_mesh_to_target_vertical(form_target, self.middle)

        # Step 2: Collect heights and assign to form diagram
        for vertex in formdiagram.vertices():
            if vertex in form_target.vertices():
                z_target = form_target.vertex_attribute(vertex, "z")
                formdiagram.vertex_attribute(vertex, "target", z_target)

    def apply_reaction_bounds_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Leave reaction bounds untouched. Mesh-based bounds are unimplemented."""

        # if not self.callable_bound_react:
        #     raise ValueError("Callable bound reaction is not set. Please set this limit manually.")

        ## TODO: Implement this

    def sync_thickness_to_formdiagram(
        self, formdiagram: FormDiagram, method: Literal["linear", "nearest", "cubic"] = "linear", extrapolate: bool = True
    ) -> None:
        """Synchronize thickness attributes from middle mesh to form diagram using continuous interpolation.

        This method creates a continuous thickness map from the middle mesh and interpolates
        thickness values at the form diagram vertex locations. This ensures compatibility
        even when the middle mesh and form diagram have different topologies.

        Parameters
        ----------
        formdiagram : FormDiagram
            The form diagram whose vertex thickness attributes are updated.
        method : {"linear", "nearest", "cubic"}, optional
            The SciPy interpolation method used in plan.
        extrapolate : bool, optional
            Compatibility argument. Where interpolation yields a missing value,
            the method uses the envelope's default thickness.

        Raises
        ------
        ValueError
            If the middle mesh or necessary sample attributes are missing.
        """
        if self.middle is None:
            raise ValueError("Middle mesh must be set to sync thickness.")

        # Get middle mesh XY coordinates and thickness values
        middle_xy = self.middle.vertices_attributes("xy")
        middle_thickness = self.middle.vertices_attribute("thickness")

        # Validate data
        if not middle_xy or not middle_thickness:
            raise ValueError("Middle mesh must have both 'xy' and 'thickness' attributes.")

        # Convert to numpy arrays
        middle_xy_array = asarray(middle_xy)
        middle_thickness_array = asarray(middle_thickness)

        # Get form diagram XY coordinates
        form_xy = formdiagram.vertices_attributes("xy")
        if not form_xy:
            raise ValueError("Form diagram must have 'xy' attributes.")

        form_xy_array = asarray(form_xy)

        # Use griddata for 2D interpolation
        interpolated_thickness = griddata(
            middle_xy_array,
            middle_thickness_array,
            form_xy_array,
            method=method,
            fill_value=self._thickness,  # Use default thickness for points outside convex hull
            # extrapolate=extrapolate
        )

        # Assign interpolated thickness values to form diagram vertices
        for i, vertex in enumerate(formdiagram.vertices()):
            thickness_value = float(interpolated_thickness[i])
            # Ensure thickness is positive and reasonable
            if thickness_value <= 0 or math.isnan(thickness_value):
                thickness_value = self._thickness
            formdiagram.vertex_attribute(vertex, "thickness", thickness_value)

    def compute_middle(self, x: Coordinates, y: Coordinates) -> Never:
        """Raise `NotImplementedError`. Use the mesh projection operations."""
        raise NotImplementedError("Implement compute_middle for specific envelope type.")

    def compute_bounds(self, x: Coordinates, y: Coordinates, thickness: float) -> Never:
        """Raise `NotImplementedError`. Use `apply_bounds_to_formdiagram`."""
        raise NotImplementedError("Implement compute_bounds for specific envelope type.")

    def compute_bounds_derivatives(self, x: Coordinates, y: Coordinates) -> Never:
        """Raise `NotImplementedError`. Mesh bounds have no analytical derivative."""
        raise NotImplementedError("Implement compute_bounds_derivatives for specific envelope type.")

    def compute_bound_react(self, x: Coordinates, y: Coordinates, thickness: float, fixed: Sequence[int]) -> Never:
        """Raise `NotImplementedError` for analytical mesh reaction bounds."""
        raise NotImplementedError("Implement compute_bound_react for specific envelope type.")

    def compute_bound_react_derivatives(self, x: Coordinates, y: Coordinates, thickness: float, fixed: Sequence[int]) -> Never:
        """Raise `NotImplementedError` for analytical mesh reaction derivatives."""
        raise NotImplementedError("Implement compute_bound_react_derivatives for specific envelope type.")
