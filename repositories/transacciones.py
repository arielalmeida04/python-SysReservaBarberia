from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session


@contextmanager
def transaccion(sesion: Session) -> Iterator[Session]:
    """Confirma al salir o revierte si ocurre cualquier excepción."""
    try:
        yield sesion
        sesion.commit()
    except Exception:
        sesion.rollback()
        raise
