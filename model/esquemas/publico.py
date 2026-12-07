from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from model.tipos import EstadoTurno
from utils.emails import normalizar_email


class ContactoEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str = Field(min_length=1, max_length=161)
    celular: str = Field(min_length=1, max_length=30)
    email: EmailStr

    @field_validator("nombre", "celular")
    @classmethod
    def limpiar_texto(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("El campo no puede estar vacío")
        return valor

    @field_validator("email")
    @classmethod
    def limpiar_email(cls, valor: EmailStr) -> str:
        return normalizar_email(str(valor))


class ReservaPublicaEntrada(ContactoEntrada):
    fecha: date
    franja_horaria_id: int = Field(gt=0)
    tipo_corte_id: int = Field(gt=0)


class ConfirmarPublicoEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    codigo: str = Field(pattern=r"^[0-9]{6}$")


class ReservaPublicaSalida(BaseModel):
    id: int
    estado: EstadoTurno
    vence_en: datetime
    reenviar_desde: datetime | None
    correo_enviado: bool
    fecha: date
    hora: str
    servicio: str
    precio: float
    nombre: str
    celular: str
    email: str


class ClienteContactoSalida(ContactoEntrada):
    model_config = ConfigDict(from_attributes=True)
    id: int
    creado_en: datetime


class PresencialClienteEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cliente_id: int = Field(gt=0)
    fecha: date
    franja_horaria_id: int = Field(gt=0)
    tipo_corte_id: int = Field(gt=0)
    detalle: str | None = Field(default=None, max_length=500)
