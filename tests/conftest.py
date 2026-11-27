import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

# La configuración se instancia al importar: hay que definir el entorno antes.
os.environ["URL_BASE_DATOS"] = f"sqlite:///{RAIZ / '.pytest-base.db'}"
os.environ.setdefault("SECRETO_JWT", "secreto-de-pruebas-12345678901234567890")
os.environ.setdefault("PEPPER_CODIGO", "pepper-de-pruebas-12345678901234567890")
os.environ["SMTP_HOST"] = ""
os.environ["ADMIN_EMAIL"] = "admin@pruebas.local"
os.environ["ADMIN_CONTRASENA"] = "Admin123456"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from main import app
from model.base import Base
from repositories.database import crear_engine, obtener_sesion
from repositories.seed import sembrar_todo
from services.correo import CorreoService


@dataclass
class EntornoApi:
    cliente: TestClient
    correos: list[dict[str, object]] = field(default_factory=list)
    fabrica_sesion: sessionmaker | None = None


@pytest.fixture
def entorno_api(tmp_path, monkeypatch):
    """App con una base SQLite propia por test y correo interceptado."""
    motor = crear_engine(f"sqlite:///{tmp_path / 'barberia.db'}")
    Base.metadata.create_all(motor)
    fabrica = sessionmaker(bind=motor, autoflush=False, expire_on_commit=False)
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
        motor.dispose()
