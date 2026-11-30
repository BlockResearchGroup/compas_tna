from collections.abc import Sequence
from typing import Any

from numpy import float64
from numpy import floating
from numpy import integer
from numpy.typing import NDArray

type FloatArray = NDArray[float64]
type Coordinates = Sequence[float] | NDArray[floating[Any] | integer[Any]]
