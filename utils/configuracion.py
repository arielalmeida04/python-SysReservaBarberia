from pydantic_settings import BaseSettings, SettingsConfigDict


class Configuracion(BaseSettings):
    """Configuración de la aplicación leída desde variables de entorno o `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    url_base_datos: str = "sqlite:///./barberia.db"
    secreto_jwt: str
    algoritmo_jwt: str = "HS256"
    minutos_token_acceso: int = 30
    pepper_codigo: str

    smtp_host: str | None = None
    smtp_puerto: int = 587
    smtp_usuario: str | None = None
    smtp_contrasena: str | None = None
    smtp_remitente: str = "no-responder@barberia.local"
    smtp_tls: bool = True
    smtp_ssl: bool = False
    nombre_barberia: str = "Barbería"

    admin_email: str | None = None
    admin_contrasena: str | None = None
    admin_nombre: str = "Administrador"
    admin_apellido: str = "Barbería"
    admin_celular: str = "0000000000"


configuracion = Configuracion()
