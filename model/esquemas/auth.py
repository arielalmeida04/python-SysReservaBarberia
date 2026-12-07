from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegistroEntrada(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str = Field(min_length=1, max_length=80)
    apellido: str = Field(min_length=1, max_length=80)
    celular: str = Field(min_length=1, max_length=30)
    email: EmailStr
    contrasena: str = Field(min_length=8, max_length=128)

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


class LoginEntrada(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    contrasena: str = Field(min_length=1, max_length=128)


class RolResumen(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str


class UsuarioSalida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    apellido: str
    celular: str
    email: str
    roles: list[RolResumen]


class TokenSalida(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UsuarioActualSalida(UsuarioSalida):
    es_dueno: bool
    permisos: list[str]
