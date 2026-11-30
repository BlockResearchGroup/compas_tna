from typing import Any

from compas.geometry import Brep
from compas_tna.envelope import Envelope


class BrepEnvelope(Envelope):
    """Store boundary representations for the intrados, extrados, and middle.

    This class stores geometry. It inherits the base envelope's unimplemented
    numerical evaluation methods.
    """

    def __init__(self, intrados: Brep | None = None, extrados: Brep | None = None, middle: Brep | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.intrados = intrados
        self.extrados = extrados
        self.middle = middle
