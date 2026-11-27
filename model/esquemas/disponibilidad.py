from datetime import date

from pydantic import BaseModel


class FranjaDisponible(BaseModel):
    franja_horaria_id: int
    hora: str


class DisponibilidadSalida(BaseModel):
    fecha: date
    franjas: list[FranjaDisponible]
