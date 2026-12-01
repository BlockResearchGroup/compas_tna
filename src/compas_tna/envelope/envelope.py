from collections.abc import Sequence
from typing import Any

from compas.data import Data
from compas_tna._typing import Coordinates
from compas_tna._typing import FloatArray
from compas_tna.diagrams import FormDiagram


class Envelope(Data):
    """Base envelope for the boundaries of a masonry structure.

    Parameters
    ----------
    rho
        Masonry weight per unit volume. Defaults to 20.
    rho_fill
        Fill weight per unit volume. Defaults to 14.
    is_parametric
        Whether the envelope is generated from geometric parameters.
    **kwargs
        Keyword arguments forwarded to COMPAS Data.

    Notes
    -----
    Use a concrete envelope to evaluate geometry or assign loads. The base
    evaluation methods raise `NotImplementedError`.
    """

    def __init__(self, rho: float | None = 20.0, rho_fill: float | None = 14.0, is_parametric: bool = False, **kwargs: Any) -> None:
        super().__init__(**kwargs)

        self.rho = rho
        self.fill = None
        self.rho_fill = rho_fill
        self._is_parametric = is_parametric

        # Computed properties (cached)
        self._area = 0.0
        self._volume = 0.0
        self._total_selfweight = 0.0

    @property
    def __data__(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        data["rho"] = self.rho
        data["rho_fill"] = self.rho_fill
        data["is_parametric"] = self.is_parametric
        return data

    def __str__(self) -> str:
        return f"Envelope(name={self.name})"

    # =============================================================================
    # Properties
    # =============================================================================

    @property
    def area(self) -> float:
        """Surface area in squared model length units."""
        if not self._area:
            self._area = self.compute_area()
        return self._area

    @property
    def volume(self) -> float:
        """Masonry volume in cubed model length units."""
        if not self._volume:
            self._volume = self.compute_volume()
        return self._volume

    @property
    def selfweight(self) -> float:
        """Total masonry weight in model force units."""
        if not self._total_selfweight:
            self._total_selfweight = self.compute_selfweight()
        return self._total_selfweight

    @property
    def is_parametric(self) -> bool:
        """Whether this envelope is generated from geometric parameters."""
        return self._is_parametric

    @is_parametric.setter
    def is_parametric(self, value: bool) -> None:
        self._is_parametric = value

    # =============================================================================
    # Geometry operations
    # =============================================================================

    def compute_area(self) -> float:
        """Compute and returns the total area of the structure based on the appropriate method."""

        raise NotImplementedError("Implement compute_area for specific envelope type.")

    def compute_volume(self) -> float:
        """Compute and returns the total volume of the structure based on the appropriate method."""

        raise NotImplementedError("Implement compute_volume for specific envelope type.")

    def compute_selfweight(self) -> float:
        """Compute and returns the total selfweight of the structure based on the appropriate method."""

        raise NotImplementedError("Implement compute_selfweight for specific envelope type.")

    # =============================================================================
    # TNA-related operations (accept formdiagram)
    # =============================================================================

    def apply_selfweight_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply selfweight to the nodes of a form diagram based on the appropriate method."""

        raise NotImplementedError("Implement apply_selfweight_to_formdiagram for specific envelope type.")

    def apply_fill_weight_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Add the weight of the fill to the loads already on a form diagram."""

        raise NotImplementedError("Implement apply_fill_weight_to_formdiagram for specific envelope type.")

    def apply_bounds_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply envelope bounds to a form diagram based on the appropriate method."""

        raise NotImplementedError("Implement apply_envelope_to_formdiagram for specific envelope type.")

    def apply_target_heights_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply target heights to a form diagram based on the appropriate method."""

        raise NotImplementedError("Implement apply_target_heights_to_formdiagram for specific envelope type.")

    def apply_reaction_bounds_to_formdiagram(self, formdiagram: FormDiagram) -> None:
        """Apply reaction bounds to a form diagram based on the appropriate method."""

        raise NotImplementedError("Implement apply_reaction_bounds_to_formdiagram for specific envelope type.")

    # =============================================================================
    # Numerical methods to be implemented at sub classes
    # =============================================================================

    def compute_middle(self, x: Coordinates, y: Coordinates) -> FloatArray:
        """Evaluate the middle-surface elevations in sample order.

        Pass matching one-dimensional arrays or sequences of plan coordinates
        in model length units. The result has shape (n, 1).
        """

        raise NotImplementedError("Implement compute_middle for specific envelope type.")

    def compute_bounds(self, x: Coordinates, y: Coordinates, thickness: float | None = None) -> tuple[FloatArray, FloatArray]:
        """Evaluate upper and lower elevations at matching plan samples.

        Both arrays have shape (n, 1). The upper array is returned first.
        """

        raise NotImplementedError("Implement compute_bounds for specific envelope type.")

    def compute_bounds_derivatives(self, x: Coordinates, y: Coordinates) -> tuple[FloatArray, ...]:
        """Evaluate derivatives of the upper and lower bounds in sample order."""

        raise NotImplementedError("Implement compute_bounds_derivatives for specific envelope type.")

    def compute_bound_react(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> FloatArray | None:
        """Evaluate support reaction bounds when the envelope provides them."""

        raise NotImplementedError("Implement compute_bound_react for specific envelope type.")

    def compute_bound_react_derivatives(self, x: Coordinates, y: Coordinates, thickness: float | None = None, fixed: Sequence[int] | None = None) -> FloatArray | None:
        """Evaluate reaction-bound derivatives when the envelope provides them."""

        raise NotImplementedError("Implement compute_bound_react_derivatives for specific envelope type.")
