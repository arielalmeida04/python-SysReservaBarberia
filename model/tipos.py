from datetime import datetime, timezone
from enum import Enum, IntEnum

from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator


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


class Genero(str, Enum):
    UNISEX = "UNISEX"
    MASCULINO = "MASCULINO"
    FEMENINO = "FEMENINO"


class DiaSemana(IntEnum):
    lunes = 1
    martes = 2
    miercoles = 3
    jueves = 4
    viernes = 5
    sabado = 6
    domingo = 7


class FechaHoraUTC(TypeDecorator):
    """Guarda instantes como ``timestamptz`` y los devuelve siempre en UTC."""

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
