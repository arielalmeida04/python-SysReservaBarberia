from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from model.esquemas.auth import RolResumen


class UsuarioCrearEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str = Field(min_length=1, max_length=80)
    apellido: str = Field(min_length=1, max_length=80)
    celular: str = Field(min_length=1, max_length=30)
    email: EmailStr
    contrasena: str = Field(min_length=8, max_length=128)
    roles_ids: list[int] = Field(default_factory=list)

    @field_validator("nombre", "apellido", "celular")
    @classmethod
    def limpiar_texto(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("El campo no puede estar vacío")
        return valor

    @field_validator("email")
    @classmethod
    def normalizar_email(cls, valor: EmailStr) -> str:
        return str(valor).strip().lower()


class UsuarioActualizarEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str | None = Field(default=None, min_length=1, max_length=80)
    apellido: str | None = Field(default=None, min_length=1, max_length=80)
    celular: str | None = Field(default=None, min_length=1, max_length=30)
    email: EmailStr | None = None
    contrasena: str | None = Field(default=None, min_length=8, max_length=128)
    roles_ids: list[int] | None = None

    @field_validator("nombre", "apellido", "celular")
    @classmethod
    def limpiar_texto(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        valor = valor.strip()
        if not valor:
            raise ValueError("El campo no puede estar vacío")
        return valor

    @field_validator("email")
    @classmethod
    def normalizar_email(cls, valor: EmailStr | None) -> str | None:
        if valor is None:
            return None
        return str(valor).strip().lower()


class UsuarioAdminSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    apellido: str
    celular: str
    email: str
    creado_en: datetime
    roles: list[RolResumen]
