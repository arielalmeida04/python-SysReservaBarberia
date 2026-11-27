from datetime import datetime, timezone
from enum import Enum, IntEnum

from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator


class Rol(str, Enum):
    cliente = "cliente"
    admin = "admin"


class EstadoTurno(str, Enum):
    pendiente = "pendiente"
    confirmado = "confirmado"
    cancelacion_solicitada = "cancelacion_solicitada"
    cancelado = "cancelado"
    vencido = "vencido"


ESTADOS_ACTIVOS = (
    EstadoTurno.pendiente,
    EstadoTurno.confirmado,
    EstadoTurno.cancelacion_solicitada,
)


class DiaSemana(IntEnum):
    lunes = 1
    martes = 2
    miercoles = 3
    jueves = 4
    viernes = 5
    sabado = 6
    domingo = 7


class FechaHoraUTC(TypeDecorator):
    """Guarda instantes en UTC y los devuelve siempre con zona horaria.

    En SQLite el valor queda como texto UTC sin zona (SQLite no la conserva);
    en PostgreSQL se mapea a ``timestamptz``.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Se requiere una fecha-hora con zona horaria")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
