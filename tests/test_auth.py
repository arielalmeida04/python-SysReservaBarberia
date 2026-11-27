from datetime import timedelta

import jwt

from app.config import configuracion
from app.security.tokens import crear_token_acceso
from tests.ayudas import (
    autorizacion,
    datos_registro,
    registrar,
)
from tests.conftest import FECHA_MARTES


def test_registro_crea_cliente_y_normaliza_email(cliente_api):
    respuesta = registrar(cliente_api, email="Cliente@Test.COM")

    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["email"] == "cliente@test.com"
    assert cuerpo["rol"] == "cliente"
    assert cuerpo["nombre"] == "Ana"
    assert "contrasena" not in cuerpo
    assert "contrasena_hash" not in cuerpo


def test_registro_no_acepta_rol_elegido(cliente_api):
    datos = datos_registro()
    datos["rol"] = "admin"

    respuesta = cliente_api.post("/auth/registro", json=datos)

    assert respuesta.status_code == 422


def test_registro_email_duplicado(cliente_api):
    assert registrar(cliente_api).status_code == 201

    respuesta = registrar(cliente_api, email="CLIENTE@test.com")

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "email_duplicado"


def test_login_ok_y_email_case_insensitive(cliente_api):
    assert registrar(cliente_api, email="Cliente@Test.com").status_code == 201

    respuesta = cliente_api.post(
        "/auth/login",
        json={
            "email": "cliente@TEST.com",
            "contrasena": "Clave12345",
        },
    )

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["token_type"] == "bearer"
    assert cuerpo["access_token"]


def test_login_credenciales_invalidas(cliente_api):
    assert registrar(cliente_api).status_code == 201

    respuesta = cliente_api.post(
        "/auth/login",
        json={
            "email": "cliente@test.com",
            "contrasena": "incorrecta",
        },
    )

    assert respuesta.status_code == 401
    assert respuesta.json()["detail"]["codigo"] == "credenciales_invalidas"


def test_rutas_protegidas(cliente_api):
    assert cliente_api.get("/mis-turnos").status_code == 401
    assert (
        cliente_api.get(
            "/disponibilidad", params={"fecha": FECHA_MARTES.isoformat()}
        ).status_code
        == 401
    )
    assert (
        cliente_api.get(
            "/admin/turnos", params={"fecha": FECHA_MARTES.isoformat()}
        ).status_code
        == 401
    )

    cabecera = autorizacion(cliente_api)
    respuesta = cliente_api.get(
        "/admin/turnos",
        params={"fecha": FECHA_MARTES.isoformat()},
        headers=cabecera,
    )
    assert respuesta.status_code == 403
    assert respuesta.json()["detail"]["codigo"] == "sin_permiso"


def test_token_lleva_sub_y_dura_30_minutos(cliente_api):
    respuesta = registrar(cliente_api)
    usuario_id = respuesta.json()["id"]
    respuesta = cliente_api.post(
        "/auth/login",
        json={
            "email": "cliente@test.com",
            "contrasena": "Clave12345",
        },
    )
    token = respuesta.json()["access_token"]

    payload = jwt.decode(
        token,
        configuracion.secreto_jwt,
        algorithms=[configuracion.algoritmo_jwt],
        options={"verify_exp": False, "verify_iat": False},
    )

    assert payload["sub"] == str(usuario_id)
    assert payload["exp"] - payload["iat"] == 30 * 60
    assert "rol" not in payload
    assert "permisos" not in payload


def test_token_expirado_no_autentica(cliente_api, reloj):
    respuesta = registrar(cliente_api)
    usuario_id = respuesta.json()["id"]
    token, _ = crear_token_acceso(
        usuario_id, ahora=reloj["ahora"] - timedelta(minutes=31)
    )

    respuesta = cliente_api.get(
        "/mis-turnos",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert respuesta.status_code == 401
    assert respuesta.json()["detail"]["codigo"] == "token_invalido"


def test_token_con_firma_incorrecta_no_autentica(cliente_api):
    respuesta = registrar(cliente_api)
    usuario_id = respuesta.json()["id"]
    token = jwt.encode(
        {"sub": str(usuario_id), "exp": 9999999999},
        "otro-secreto",
        algorithm="HS256",
    )

    respuesta = cliente_api.get(
        "/mis-turnos",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert respuesta.status_code == 401
    assert respuesta.json()["detail"]["codigo"] == "token_invalido"
