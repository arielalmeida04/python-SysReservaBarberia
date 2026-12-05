from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from model.tipos import EstadoTurno


class TurnoCrearEntrada(BaseModel):
    fecha: date
    franja_horaria_id: int = Field(gt=0)
    tipo_corte_id: int = Field(gt=0)
    detalle: str | None = Field(default=None, max_length=500)

    @field_validator("detalle")
    @classmethod
    def limpiar_detalle(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        valor = valor.strip()
        return valor or None


class TurnoCreadoSalida(BaseModel):
    id: int
    estado: EstadoTurno
    vence_en: datetime
    correo_enviado: bool


class TurnoPresencialEntrada(TurnoCrearEntrada):
    model_config = ConfigDict(extra="forbid")

    usuario_id: int = Field(gt=0)


class ConfirmarEntrada(BaseModel):
    codigo: str = Field(pattern=r"^\d{6}$")


class TurnoSalida(BaseModel):
    id: int
    fecha: date
    hora: str
    estado: EstadoTurno
    tipo_corte_id: int
    detalle: str | None
    vence_en: datetime


class MisTurnosSalida(BaseModel):
    proximos: list[TurnoSalida]
    historial: list[TurnoSalida]


class ConfirmacionSalida(BaseModel):
    id: int
    estado: EstadoTurno


class ReenvioSalida(BaseModel):
    correo_enviado: bool
    vence_en: datetime


class CancelacionSalida(BaseModel):
    id: int
    estado: EstadoTurno
