from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from model.tipos import Genero


class TipoCorteCrearEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str = Field(min_length=1, max_length=80)
    precio: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    genero: Genero

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("El nombre no puede estar vacío")
        return valor


class TipoCorteActualizarEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    precio: Decimal | None = Field(
        default=None, ge=0, max_digits=10, decimal_places=2
    )
    genero: Genero | None = None

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        valor = valor.strip()
        if not valor:
            raise ValueError("El nombre no puede estar vacío")
        return valor


class TipoCorteSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    precio: float
    genero: Genero
