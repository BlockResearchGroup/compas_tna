from collections.abc import Sequence
from typing import Any
from typing import cast

import numpy as np

from compas.datastructures import Mesh
from compas_tna._typing import Coordinates
from compas_tna._typing import FloatArray
from compas_tna.diagrams import FormDiagram
from compas_tna.envelope import Envelope


class ParametricEnvelope(Envelope):
    """Base class for envelopes generated from geometric parameters.

    Concrete subclasses provide the middle, intrados, and extrados surfaces
    and implement the analytical evaluations. Use matching X and Y samples
    in model length units. Bounds are returned upper first.
    """

    middle: Mesh | None

    def __init__(self, thickness: float = 0.50, **kwargs: Any) -> None:
        super().__init__(**kwargs)

        self.is_parametric = True
        self._thickness = thickness

    def __str__(self) -> str:
        return f"ParametricEnvelope(name={self.name})"

    @property
    def __data__(self) -> dict[str, Any]:
        data = super().__data__
        data["thickness"] = self._thickness
        return data

    # =============================================================================
    # Parametric Common Prepoperties
    # =============================================================================

    @property
    def thickness(self) -> float:
        """Get the thickness of the envelope.

        Returns
        -------
        float
            The thickness of the envelope.
        """
        return self._thickness

    @thickness.setter
    def thickness(self, value: float) -> None:
        """Set the thickness of the envelope.

        Parameters
        -------
        value
            The thickness value to set.
        """
        self._thickness = value

    # =============================================================================
    # Envelope Generator
    # =============================================================================

    def update_envelope(self) -> None:
        """Update the envelope based on the appropriate method."""

        raise NotImplementedError("Implement update_envelope for specific envelope type.")

    # =============================================================================
    # Geometry operations
    # =============================================================================

    def compute_volume(self) -> float:
        """Compute and returns the volume of the structure based on the area and thickness in the data.

        Returns
        -------
        float
            The total volume of the structure.

        """
        if self.middle is None:
            self.update_envelope()

        return self.compute_area() * self.thickness

    def compute_selfweight(self) -> float:
        """Compute masonry volume times weight per unit volume.

        Returns
        -------
        float
            Total masonry weight in model force units.

        """
        if self.middle is None:
            self.update_envelope()

        return self.compute_volume() * cast(float, self.rho)

    def compute_area(self) -> float:
        """Compute the area of the middle surface.

        Returns
        -------
        float
            Area in squared model length units.
        """
        if self.middle is None:
            self.update_envelope()

        return cast(Mesh, self.middle).area()

    # =============================================================================
    # TNA-specific operations (accept formdiagram as parameter)
    # =============================================================================

    def apply_selfweight_to_formdiagram(self, formdiagram: FormDiagram, normalize: bool = True) -> None:
        """Apply selfweight to the nodes of a form diagram based on the middle surface and local thicknesses.

        Parameters
        ----------
        formdiagram
            The form diagram to apply selfweight to.
        normalize
            Whether or not normalize the selfweight to match the computed total selfweight, by default True

        Notes
        -----
        The form diagram's vertical loads are overwritten in place.
        """
        # Step 2: Compute the selfweight of the shell
        total_selfweight = self.compute_selfweight()

        # Step 3: Copy the form diagram and project it onto the middle mesh vertically
        form_: FormDiagram = formdiagram.copy()

        xy = np.array(form_.vertices_attributes("xy"))
        zt = list(self.compute_middle(xy[:, 0], xy[:, 1]).flatten().tolist())
        for i, key in enumerate(form_.vertices()):
            form_.vertex_attribute(key, "z", zt[i])

        for face in list(form_.faces_where(_is_loaded=False)):
            form_.delete_face(face)

        # Step 4: Compute and lump selfweight at vertices
        total_pz = 0.0
        for vertex in form_.vertices():
            vertex_area = form_.vertex_area(vertex)
            thickness = self.thickness
            pz = -vertex_area * thickness * cast(float, self.rho)
            formdiagram.vertex_attribute(vertex, "pz", pz)
            total_pz += abs(pz)

        # Step 5: Scale to match total selfweight if normalize=True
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

    def apply_bounds_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply envelope bounds to a form diagram based on the intrados and extrados surfaces.

        Parameters
        ----------
        formdiagram
            The form diagram to apply bounds to.

        Notes
        -----
        The FormDiagram is modified in place.
        """

        xy = np.array(formdiagram.vertices_attributes("xy"))
        zub, zlb = self.compute_bounds(xy[:, 0], xy[:, 1])
        for i, key in enumerate(formdiagram.vertices()):
            formdiagram.vertex_attribute(key, "ub", float(zub[i].item()))
            formdiagram.vertex_attribute(key, "lb", float(zlb[i].item()))
        # TODO: Future Cached properties could be added here

    def apply_target_heights_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Set the form diagram's vertex elevations to the middle surface.

        Parameters
        ----------
        formdiagram
            The form diagram to apply target heights to.

        Notes
        -----
        The vertex `z` attribute is overwritten in place.
        """

        xy = np.array(formdiagram.vertices_attributes("xy"))
        zt = list(self.compute_middle(xy[:, 0], xy[:, 1]).flatten().tolist())
        for i, key in enumerate(formdiagram.vertices()):
            formdiagram.vertex_attribute(key, "z", zt[i])
        # TODO: Future Cached properties could be added here

    def apply_reaction_bounds_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply reaction bounds the supports of the form diagram based on the Envelope.

        Parameters
        ----------
        formdiagram
            The form diagram to apply reaction bounds to.

        Notes
        -----
        The FormDiagram is modified in place.
        """
        fixed: list[int] = list(formdiagram.vertices_where({"is_support": True}))
        xy = np.array(formdiagram.vertices_attributes("xy"))
        bound_react = self.compute_bound_react(xy[:, 0], xy[:, 1], self.thickness, fixed)
        if bound_react is None:
            if fixed:
                raise TypeError("This envelope does not provide reaction bounds.")
            return
        for i, key in enumerate(fixed):
            formdiagram.vertex_attribute(key, "b", bound_react[i])

    def compute_middle(self, x: Coordinates, y: Coordinates) -> FloatArray:
        """Return the middle elevation at each of the matching plan samples."""
        raise NotImplementedError("Implement compute_middle for specific envelope type.")

    def compute_bounds(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Return upper and lower elevations, each as an (n, 1) array."""
        raise NotImplementedError("Implement compute_bounds for specific envelope type.")

    def compute_bounds_derivatives(self, x: Coordinates, y: Coordinates) -> tuple[FloatArray, ...]:
        """Return analytical bound derivatives for the concrete envelope."""
        raise NotImplementedError("Implement compute_bounds_derivatives for specific envelope type.")

    def compute_bound_react(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> FloatArray | None:
        """Evaluate reaction bounds in the order of the support indices."""
        raise NotImplementedError("Implement compute_bound_react for specific envelope type.")

    def compute_bound_react_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> FloatArray | None:
        """Evaluate reaction-bound derivatives in support order."""
        raise NotImplementedError("Implement compute_bound_react_derivatives for specific envelope type.")
