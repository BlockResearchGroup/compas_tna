"""Types for the SciPy operations used by TNA's numerical solvers."""

from collections.abc import Callable
from typing import Protocol
from typing import cast
from typing import overload

from scipy.interpolate import griddata as _griddata  # pyright: ignore[reportUnknownVariableType]
from scipy.linalg import cho_factor  # pyright: ignore[reportUnknownVariableType]
from scipy.linalg import cho_solve  # pyright: ignore[reportUnknownVariableType]
from scipy.linalg import lstsq  # pyright: ignore[reportUnknownVariableType]
from scipy.linalg import norm  # pyright: ignore[reportUnknownVariableType]
from scipy.linalg import solve  # pyright: ignore[reportUnknownVariableType]
from scipy.sparse import diags  # pyright: ignore[reportUnknownVariableType]
from scipy.sparse.linalg import factorized  # pyright: ignore[reportUnknownVariableType]
from scipy.sparse.linalg import spsolve  # pyright: ignore[reportUnknownVariableType]

from compas_tna._typing import FloatArray


class SparseMatrix(Protocol):
    """Sparse matrix operations on real-valued matrices and dense arrays."""

    @property
    def shape(self) -> tuple[int, int]: ...

    def __getitem__(self, index: tuple[slice | list[int], slice | list[int]], /) -> "SparseMatrix": ...

    @overload
    def dot(self, other: "SparseMatrix", /) -> "SparseMatrix": ...

    @overload
    def dot(self, other: FloatArray, /) -> FloatArray: ...

    def transpose(self) -> "SparseMatrix": ...

    def toarray(self) -> FloatArray: ...

    def tocsc(self) -> "SparseMatrix": ...


def diagonal(values: FloatArray) -> SparseMatrix:
    return cast(SparseMatrix, diags([values.ravel()], [0]))  # pyright: ignore[reportArgumentType]


def sparse_solver(matrix: SparseMatrix) -> Callable[[FloatArray], FloatArray]:
    factor = cast(Callable[[SparseMatrix], Callable[[FloatArray], FloatArray]], factorized)
    return factor(matrix.tocsc())


def sparse_solve(matrix: SparseMatrix, rhs: FloatArray) -> FloatArray:
    return cast(Callable[[SparseMatrix, FloatArray], FloatArray], spsolve)(matrix, rhs)


def dense_solve(matrix: FloatArray, rhs: FloatArray) -> FloatArray:
    return cast(FloatArray, solve(matrix, rhs))


def least_squares(matrix: FloatArray, rhs: FloatArray) -> FloatArray:
    return cast(FloatArray, lstsq(matrix, rhs)[0])


def cholesky_solve(matrix: FloatArray, rhs: FloatArray) -> FloatArray:
    factors = cast(tuple[FloatArray, bool], cho_factor(matrix))
    return cast(FloatArray, cho_solve(factors, rhs))


def residual_norm(residual: FloatArray) -> float:
    return cast(float, norm(residual))


def griddata(points: FloatArray, values: FloatArray, samples: FloatArray, *, method: str, fill_value: float = float("nan")) -> FloatArray:
    return cast(FloatArray, _griddata(points, values, samples, method=method, fill_value=fill_value))
