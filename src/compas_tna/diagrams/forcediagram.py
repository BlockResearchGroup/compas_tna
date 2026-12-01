from typing import Any
from typing import Generator
from typing import cast
from typing import overload

from compas_tna.diagrams import Diagram
from compas_tna.diagrams import FormDiagram


class ForceDiagram(Diagram):
    """Planar force diagram paired with a TNA form diagram.

    Parameters
    ----------
    *args
        Positional arguments forwarded to the mesh constructor.
    name
        Name for the diagram.
    **kwargs
        Keyword arguments forwarded to the mesh constructor.

    Attributes
    ----------
    primal : FormDiagram or None
        The linked form diagram, if created from one.

    Notes
    -----
    In TNA, a pair of form and force diagrams describe the horizontal equilibrium of a 3D network of forces
    with vertical loads applied to its nodes, if they are reciprocal.
    This means they are each others dual and that corresponding edge pairs are at a constant angle.
    Typically this angle is 0 or 90 degrees, but any other constant angle is sufficient.

    When the force diagram is created from the form diagram, both diagrams are dual.
    However, the reciprocal relationship has to be established separately,
    using one of the horizontal equilibrium solvers.

    """

    def __init__(self, *args: Any, name: str = "ForceDiagram", **kwargs: Any) -> None:
        super().__init__(*args, name=name, **kwargs)

        self.primal = None
        self.attributes["scale"] = 1.0

        self.default_vertex_attributes.update(
            {
                "x": 0.0,
                "y": 0.0,
                "z": 0.0,
                "is_fixed": False,
            }
        )
        self.update_default_edge_attributes(
            {
                "lmin": 0.0,
                "lmax": 1e7,
                "_a": 0.0,
            }
        )

    # --------------------------------------------------------------------------
    # Constructors
    # --------------------------------------------------------------------------

    @classmethod
    def from_formdiagram(cls, formdiagram: FormDiagram) -> "ForceDiagram":
        """Construct a force diagram from a given form diagram.

        Parameters
        ----------
        formdiagram
            A form diagram with its boundary faces prepared.

        Returns
        -------
        ForceDiagram
            The planar dual. The two diagrams reference each other through
            `primal` and `dual`.

        """
        dual: ForceDiagram = formdiagram.dual_diagram(cls)  # type: ignore
        dual.vertices_attribute("z", 0.0)
        dual.primal = formdiagram
        formdiagram.dual = dual  # type: ignore
        return dual

    # --------------------------------------------------------------------------
    # Vertices
    # --------------------------------------------------------------------------

    def fixed(self) -> Generator[int, None, None]:
        """Vertices with ``is_fixed`` set to ``True``.

        Returns
        -------
        Generator[int, None, None]
            A generator object for iteration over vertex keys that are fixed.

        """
        return self.vertices_where(is_fixed=True)  # type: ignore

    # --------------------------------------------------------------------------
    # Helpers
    # --------------------------------------------------------------------------

    @overload
    def uv_index(self, form: None = None) -> dict[tuple[int, int], int]: ...

    @overload
    def uv_index(self, form: FormDiagram) -> dict[tuple[int | None, int | None], int]: ...

    def uv_index(self, form: FormDiagram | None = None) -> dict[tuple[int, int], int] | dict[tuple[int | None, int | None], int]:
        """Construct a map relating edge uv pairs to their index in an edge list.

        Parameters
        ----------
        form
            If provided, this maps edge uv's to the index in a list
            matching the ordering of corresponding edges in the form diagram.

        Returns
        -------
        dict
            A dict mapping edge uv tuples to indices in an (ordered) edge list.

        """
        if not form:
            return {uv: index for index, uv in enumerate(self.edges())}  # type: ignore
        uv_index: dict[tuple[int | None, int | None], int] = {}
        for index, (u, v) in enumerate(form.edges_where(_is_edge=True)):
            f1 = form.halfedge[u][v]
            f2 = form.halfedge[v][u]
            uv_index[(f1, f2)] = index
        return uv_index

    def ordered_edges(self, form: FormDiagram) -> list[tuple[int, int]]:
        """Return the force edges in the order of the form's structural edges.

        Parameters
        ----------
        form
            The corresponding form diagram. Edges marked `_is_edge=False`
            are excluded.

        Returns
        -------
        list[tuple[int, int]]
            Force edge pairs in the order of the corresponding form edges.

        """
        uv_index = self.uv_index(form=form)
        index_uv = {index: uv for uv, index in iter(uv_index.items())}
        # Prepared form diagrams have two incident faces per structural edge.
        edges = [cast(tuple[int, int], index_uv[index]) for index in range(self.number_of_edges())]
        return edges

    def form_edge_attribute(self, form: FormDiagram, edge: tuple[int, int], name: str, value: Any = None) -> Any:
        """Get or set an attribute on the form edge dual to a force edge.

        Parameters
        ----------
        form
            The form diagram.
        edge
            The identifier of the edge.
        name
            The name of the attribute.
        value
            A new value. Pass `None` to read the attribute.

        Returns
        -------
        Any

        """
        f1, f2 = edge
        u = None
        v = None
        for u, v in form.face_halfedges(f1):
            if form.halfedge[v][u] == f2:
                break
        if u is not None and v is not None:
            return form.edge_attribute((u, v), name, value=value)
