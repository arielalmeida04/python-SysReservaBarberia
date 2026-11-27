from collections.abc import Callable
from typing import TypeVar

F = TypeVar("F", bound=Callable)


def protected(func: F | None = None, *, permiso: str | None = None):
    """Marca un endpoint para que el middleware global valide el JWT.

    Uso:
        @protected
        @protected(permiso="gestionar_turnos")
    """

    def decorar(objetivo: F) -> F:
        objetivo.__protected__ = True  # type: ignore[attr-defined]
        objetivo.__permiso__ = permiso  # type: ignore[attr-defined]
        return objetivo

    if func is not None:
        return decorar(func)
    return decorar
