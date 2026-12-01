from numpy import array

from compas_tna._scipy import griddata
from compas_tna.diagrams import FormDiagram


def distribute_thickness(formdiagram: FormDiagram) -> None:
    """Distribute thickness by interpolating provided values over the vertex grid.

    Parameters
    ----------
    formdiagram

    Notes
    -----
    The missing thickness values are updated directly in the FormDiagram.
    """
    points: list[list[float]] = []
    values: list[float] = []
    xi: list[list[float]] = []
    index_key: dict[int, int] = {}
    index = 0
    for key in formdiagram.vertices():
        t = formdiagram.vertex_attribute(key, "t")
        xy = formdiagram.vertex_attributes(key, "xy")
        if t:
            points.append(xy)
            values.append(t)
        else:
            xi.append(xy)
            index_key[index] = key
            index += 1
    thicknesses = griddata(array(points), array(values), array(xi), method="linear")
    for index, value in enumerate(thicknesses.flatten().tolist()):
        key = index_key[index]
        formdiagram.vertex_attribute(key, "t", value)
