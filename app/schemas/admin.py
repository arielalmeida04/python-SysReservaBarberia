from datetime import date, datetime

from pydantic import BaseModel

from app.models.tipos import EstadoTurno


class ClienteSalida(BaseModel):
    id: int
    nombre: str
    apellido: str
    celular: str
    email: str


class AdminTurnoSalida(BaseModel):
    id: int
    fecha: date
    hora: str
    estado: EstadoTurno
    detalle: str | None
    vence_en: datetime
    cliente: ClienteSalida


class AgendaSalida(BaseModel):
    fecha: date
    turnos: list[AdminTurnoSalida]


class FranjaSalida(BaseModel):
    id: int
    dia: int
    hora: str
    habilitada: bool


class FranjaActualizarEntrada(BaseModel):
    habilitada: bool
