import os

# Debe ejecutarse antes de importar cualquier módulo de la aplicación.
os.environ["URL_BASE_DATOS"] = "sqlite:///./barberia_pruebas_import.db"
os.environ["SECRETO_JWT"] = "secreto-de-pruebas-con-mas-de-32-bytes-123456"
os.environ["ALGORITMO_JWT"] = "HS256"
os.environ["MINUTOS_TOKEN_ACCESO"] = "30"
os.environ["PEPPER_CODIGO"] = "pepper-de-pruebas-con-mas-de-32-bytes-123456"
os.environ["SMTP_HOST"] = ""
os.environ["ADMIN_EMAIL"] = "admin@barberia.local"
os.environ["ADMIN_CONTRASENA"] = "Admin123456"

from datetime import date, datetime, time, timezone  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app import tiempo  # noqa: E402
from app.db import Base, crear_engine, obtener_sesion  # noqa: E402
from app.main import app  # noqa: E402
from app.repositories import franjas as repo_franjas  # noqa: E402
from app.scripts.inicializar import HORAS_MANANA, HORAS_TARDE  # noqa: E402
from app.services import correo  # noqa: E402
from app.services.autenticacion import crear_o_actualizar_admin  # noqa: E402

AHORA = datetime(2026, 11, 27, 12, 0, tzinfo=timezone.utc)  # viernes 09:00 local
FECHA_MARTES = date(2026, 12, 1)
FECHA_MIERCOLES = date(2026, 12, 2)
FECHA_LUNES = date(2026, 11, 30)
FECHA_DOMINGO = date(2026, 12, 27)
FECHA_FUERA_DE_RANGO = date(2026, 12, 28)
HORA_MANANA = time(9, 30)
HORA_TARDE = time(19, 30)

ADMIN_EMAIL = "admin@test.local"
ADMIN_CONTRASENA = "Admin123456"


@pytest.fixture()
def motor(tmp_path):
    motor = crear_engine(f"sqlite:///{tmp_path / 'pruebas.db'}")
    Base.metadata.create_all(motor)
    yield motor
    motor.dispose()


@pytest.fixture()
def fabrica_sesiones(motor):
    return sessionmaker(
        bind=motor,
        class_=Session,
        autoflush=False,
        expire_on_commit=False,
    )


@pytest.fixture()
def sesion(fabrica_sesiones):
    sesion = fabrica_sesiones()
    try:
        yield sesion
    finally:
        sesion.close()


@pytest.fixture()
def reloj(monkeypatch):
    estado = {"ahora": AHORA}
    monkeypatch.setattr(tiempo, "ahora_utc", lambda: estado["ahora"])
    return estado


@pytest.fixture()
def correos(monkeypatch):
    enviados: list[dict] = []

    def falso(destinatario, codigo, nombre, vence_en):
        enviados.append(
            {
                "destinatario": destinatario,
                "codigo": codigo,
                "nombre": nombre,
                "vence_en": vence_en,
            }
        )
        return True

    monkeypatch.setattr(correo, "enviar_codigo", falso)
    return enviados


@pytest.fixture()
def franjas(sesion):
    for dia in (2, 3, 4, 5, 6):
        for hora in HORAS_MANANA + HORAS_TARDE:
            repo_franjas.crear(sesion, dia=dia, hora=hora)
    sesion.commit()
    return repo_franjas.listar_todas(sesion)


@pytest.fixture()
def cliente_api(fabrica_sesiones, reloj, correos, franjas):
    def _obtener_sesion():
        sesion = fabrica_sesiones()
        try:
            yield sesion
        finally:
            sesion.close()

    app.dependency_overrides[obtener_sesion] = _obtener_sesion
    with TestClient(app) as cliente:
        yield cliente
    app.dependency_overrides.clear()


@pytest.fixture()
def admin(sesion, franjas):
    return crear_o_actualizar_admin(
        sesion,
        email=ADMIN_EMAIL,
        contrasena=ADMIN_CONTRASENA,
        nombre="Admin",
        apellido="Prueba",
        celular="0000000000",
    )
