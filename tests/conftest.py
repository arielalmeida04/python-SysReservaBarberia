import os
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

# Las pruebas funcionales nunca se ejecutan contra la base de trabajo.
URL_PRUEBA = os.environ.get("URL_BASE_DATOS_PRUEBA")
if not URL_PRUEBA:
    raise RuntimeError(
        "Falta URL_BASE_DATOS_PRUEBA: usá una base PostgreSQL separada y descartable."
    )
os.environ["URL_BASE_DATOS"] = URL_PRUEBA
# La configuración se instancia al importar: hay que definir el entorno antes.
os.environ.setdefault("SECRETO_JWT", "secreto-de-pruebas-12345678901234567890")
os.environ.setdefault("PEPPER_CODIGO", "pepper-de-pruebas-12345678901234567890")
os.environ["SMTP_HOST"] = ""
os.environ["ADMIN_EMAIL"] = "admin@pruebas.local"
os.environ["ADMIN_CONTRASENA"] = "Admin123456"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from main import app
from model.base import Base
from repositories.database import crear_engine, obtener_sesion
from repositories.seed import sembrar_todo
from services.correo import CorreoService
from utils.configuracion import configuracion

URL_BASE = make_url(configuracion.url_base_datos)
if URL_BASE.database == "sysbarberia25dejunio":
    raise RuntimeError("La suite requiere una base separada de sysbarberia25dejunio.")
if URL_BASE.get_backend_name() != "postgresql":
    raise RuntimeError(
        "Los tests requieren PostgreSQL. Configurá URL_BASE_DATOS con una URL "
        "postgresql+psycopg://..."
    )

ESQUEMA = f"pytest_{uuid.uuid4().hex[:12]}"
OPCIONES_CONEXION = {
    "options": f"-c search_path={ESQUEMA} -c timezone=UTC"
}


@dataclass
class EntornoApi:
    cliente: TestClient
    correos: list[dict[str, object]] = field(default_factory=list)
    fabrica_sesion: sessionmaker | None = None


@pytest.fixture(scope="session", autouse=True)
def esquema_pruebas():
    """Crea un esquema temporal en la base separada y aplica las migraciones."""
    motor_admin = create_engine(URL_BASE, pool_pre_ping=True)
    try:
        with motor_admin.begin() as conexion:
            conexion.execute(text(f'CREATE SCHEMA "{ESQUEMA}"'))
        configuracion_alembic = Config(str(RAIZ / "alembic.ini"))
        configuracion_alembic.attributes["sqlalchemy_url"] = URL_BASE.render_as_string(
            hide_password=False
        )
        configuracion_alembic.attributes["connect_args"] = OPCIONES_CONEXION
        command.upgrade(configuracion_alembic, "head")
        yield
    finally:
        with motor_admin.begin() as conexion:
            conexion.execute(text(f'DROP SCHEMA IF EXISTS "{ESQUEMA}" CASCADE'))
        motor_admin.dispose()


@pytest.fixture(scope="session")
def motor_pruebas(esquema_pruebas):
    motor = crear_engine(
        URL_BASE.render_as_string(hide_password=False),
        connect_args=OPCIONES_CONEXION,
    )
    try:
        yield motor
    finally:
        motor.dispose()


@pytest.fixture
def entorno_api(motor_pruebas, monkeypatch):
    """App apuntando al esquema temporal, con correo interceptado."""
    tablas = ", ".join(
        f'"{tabla.name}"' for tabla in Base.metadata.sorted_tables
    )
    with motor_pruebas.begin() as conexion:
        conexion.execute(
            text(f"TRUNCATE {tablas} RESTART IDENTITY CASCADE")
        )

    fabrica = sessionmaker(
        bind=motor_pruebas, autoflush=False, expire_on_commit=False
    )
    with fabrica() as sesion:
        sembrar_todo(sesion)

    correos: list[dict[str, object]] = []

    def enviar_codigo(self, destinatario, codigo, nombre, vence_en):
        correos.append(
            {
                "destinatario": destinatario,
                "codigo": codigo,
                "nombre": nombre,
                "vence_en": vence_en,
            }
        )
        return True

    monkeypatch.setattr(CorreoService, "enviar_codigo", enviar_codigo)

    def obtener_sesion_prueba():
        with fabrica() as sesion:
            yield sesion

    app.dependency_overrides[obtener_sesion] = obtener_sesion_prueba
    entorno = EntornoApi(
        cliente=TestClient(app), correos=correos, fabrica_sesion=fabrica
    )
    try:
        yield entorno
    finally:
        app.dependency_overrides.clear()
