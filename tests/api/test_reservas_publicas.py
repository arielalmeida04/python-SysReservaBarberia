from datetime import datetime, timedelta, timezone
from secrets import token_hex

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func

from main import app
from model.cliente import Cliente
from model.turno import Turno
from model.usuario import Usuario
from services.correo import CorreoService
from tests.comunes import cabecera, registrar, login, token_admin
from utils import tiempo


@pytest.fixture
def reloj_publico(monkeypatch):
    reloj = [datetime(2030, 6, 4, 12, tzinfo=timezone.utc)]  # martes, 09:00 local
    monkeypatch.setattr(tiempo, "ahora_utc", lambda: reloj[0])
    return reloj


def datos_publicos(cliente, email="contacto@example.com", indice=0):
    fecha = tiempo.fecha_local(tiempo.ahora_utc()).isoformat()
    franjas = cliente.get("/publico/disponibilidad", params={"fecha": fecha}).json()["franjas"]
    servicio = cliente.get("/publico/servicios").json()[0]
    return dict(nombre="Contacto Nuevo", celular="3435550101", email=email,
                fecha=fecha, franja_horaria_id=franjas[indice]["franja_horaria_id"], tipo_corte_id=servicio["id"])


def crear_publica(entorno, datos=None, referencia=None):
    datos = datos or datos_publicos(entorno.cliente)
    headers = {"X-Reserva-Token": referencia or token_hex(32)}
    respuesta = entorno.cliente.post("/publico/reservas", json=datos, headers=headers)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json(), headers


def test_catalogo_y_disponibilidad_sin_login_solo_datos_publicos(entorno_api, reloj_publico):
    cliente = entorno_api.cliente
    servicios = cliente.get("/publico/servicios")
    assert servicios.status_code == 200
    assert servicios.json()[0]["precio"] == 12000
    assert set(servicios.json()[0]) == {"id", "nombre", "precio", "genero"}
    franjas = cliente.get("/publico/disponibilidad?fecha=2030-06-04").json()["franjas"]
    assert len(franjas) == 14
    assert franjas[-1]["hora"] == "19:30"
    assert all(set(f) == {"franja_horaria_id", "hora"} for f in franjas)
    assert cliente.get("/publico/disponibilidad?fecha=2030-06-09").json()["franjas"] == []
    assert cliente.get("/publico/disponibilidad?fecha=2030-07-05").status_code == 400
    assert servicios.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("campo,valor", [("nombre", " "), ("celular", ""), ("email", "invalido"), ("roles", ["admin"]), ("usuario_id", 1), ("contrasena", "no-crear-cuenta")])
def test_datos_obligatorios_y_sin_roles_ni_credenciales(entorno_api, reloj_publico, campo, valor):
    datos = datos_publicos(entorno_api.cliente)
    datos[campo] = valor
    respuesta = entorno_api.cliente.post("/publico/reservas", json=datos, headers={"X-Reserva-Token": token_hex(32)})
    assert respuesta.status_code == 422
    assert "input" not in respuesta.json()["detail"]
    assert not entorno_api.correos


def test_crear_confirmar_exige_codigo_y_no_crea_cuenta(entorno_api, reloj_publico):
    datos = datos_publicos(entorno_api.cliente, "CONTACTO@EXAMPLE.COM")
    turno, headers = crear_publica(entorno_api, datos)
    assert turno["email"] == "contacto@example.com"
    assert turno["estado"] == "pendiente"
    assert turno["correo_enviado"] is True
    assert datetime.fromisoformat(turno["vence_en"]) == reloj_publico[0] + timedelta(minutes=10)
    assert not {"roles", "permisos", "usuario_id", "access_token", "codigo", "referencia_publica_hash"} & turno.keys()
    with entorno_api.fabrica_sesion() as sesion:
        assert sesion.scalar(select(Usuario).where(Usuario.email == datos["email"].lower())) is None
        fila = sesion.get(Turno, turno["id"])
        assert fila.usuario_id is None and fila.cliente_id is not None
        assert fila.referencia_publica_hash != headers["X-Reserva-Token"]
        assert fila.codigo_verificacion_hash != entorno_api.correos[-1]["codigo"]
    cliente = entorno_api.cliente
    for cuerpo in ({}, {"codigo": "abc"}, {"codigo": "123456", "id": turno["id"]}):
        assert cliente.post("/publico/reservas/confirmar", json=cuerpo, headers=headers).status_code == 422
    codigo = entorno_api.correos[-1]["codigo"]
    assert cliente.post("/publico/reservas/confirmar", json={"codigo": codigo}).status_code == 404
    confirmada = cliente.post("/publico/reservas/confirmar", json={"codigo": codigo}, headers=headers)
    assert confirmada.status_code == 200 and confirmada.json()["estado"] == "confirmado"
    assert cliente.post("/publico/reservas/confirmar", json={"codigo": codigo}, headers=headers).status_code == 409
    assert cliente.get("/publico/reservas/actual", headers=headers).json()["estado"] == "confirmado"
    for ruta in ("/auth/me", "/mis-turnos", "/clientes", "/admin/turnos?fecha=2030-06-04"):
        assert cliente.get(ruta, headers=cabecera(headers["X-Reserva-Token"])).status_code == 401


def test_reintento_misma_referencia_no_duplica_turno_ni_correo(entorno_api, reloj_publico):
    datos = datos_publicos(entorno_api.cliente)
    turno, headers = crear_publica(entorno_api, datos)
    repetido = entorno_api.cliente.post("/publico/reservas", json=datos, headers=headers)
    assert repetido.status_code == 201 and repetido.json()["id"] == turno["id"]
    assert len(entorno_api.correos) == 1
    cambio = entorno_api.cliente.post("/publico/reservas", json={**datos, "nombre": "Otro"}, headers=headers)
    assert cambio.status_code == 409 and cambio.json()["detail"]["codigo"] == "referencia_utilizada"
    assert entorno_api.cliente.get("/publico/reservas/actual", headers={"X-Reserva-Token": token_hex(32)}).status_code == 404


def test_correo_falla_despues_del_commit_sin_perder_reserva(entorno_api, reloj_publico, monkeypatch, caplog):
    def falla(self, destinatario, codigo, nombre, vence_en):
        with entorno_api.fabrica_sesion() as sesion:
            assert sesion.scalar(select(func.count()).select_from(Turno)) == 1
        raise RuntimeError("SMTP rechazó CODIGO-SENSIBLE-DE-PRUEBA")
    monkeypatch.setattr(CorreoService, "enviar_codigo", falla)
    datos = datos_publicos(entorno_api.cliente)
    turno, headers = crear_publica(entorno_api, datos)
    assert turno["correo_enviado"] is False
    repetido = entorno_api.cliente.post("/publico/reservas", json=datos, headers=headers)
    assert repetido.json()["id"] == turno["id"]
    assert repetido.json()["correo_enviado"] is False
    assert "CODIGO-SENSIBLE-DE-PRUEBA" not in caplog.text
    assert headers["X-Reserva-Token"] not in caplog.text


def test_reenvio_cambia_codigo_conserva_plazo_e_intentos(entorno_api, reloj_publico, monkeypatch):
    cliente = entorno_api.cliente
    turno, headers = crear_publica(entorno_api)
    anterior = entorno_api.correos[-1]["codigo"]
    nuevo = "654321" if anterior != "654321" else "123456"
    monkeypatch.setattr("services.verificacion_turnos.generar_codigo", lambda: nuevo)
    incorrecto = "000000" if anterior != "000000" else "111111"
    assert cliente.post("/publico/reservas/confirmar", json={"codigo": incorrecto}, headers=headers).status_code == 400
    assert cliente.post("/publico/reservas/reenviar-codigo", headers=headers).status_code == 429
    reloj_publico[0] += timedelta(seconds=61)
    respuesta = cliente.post("/publico/reservas/reenviar-codigo", headers=headers)
    assert respuesta.status_code == 200 and respuesta.json()["vence_en"] == turno["vence_en"]
    with entorno_api.fabrica_sesion() as sesion:
        assert sesion.get(Turno, turno["id"]).intentos_codigo == 1
    assert cliente.post("/publico/reservas/confirmar", json={"codigo": anterior}, headers=headers).status_code == 400
    assert cliente.post("/publico/reservas/confirmar", json={"codigo": entorno_api.correos[-1]["codigo"]}, headers=headers).status_code == 200


def test_cinco_intentos_liberan_horario_y_no_admiten_codigo_viejo(entorno_api, reloj_publico):
    datos = datos_publicos(entorno_api.cliente)
    turno, headers = crear_publica(entorno_api, datos)
    codigo = entorno_api.correos[-1]["codigo"]
    incorrecto = "000000" if codigo != "000000" else "111111"
    for intento in range(5):
        resultado = entorno_api.cliente.post("/publico/reservas/confirmar", headers=headers, json={"codigo": incorrecto})
        assert resultado.status_code == (400 if intento < 4 else 409)
    assert resultado.json()["detail"]["codigo"] == "codigo_agotado"
    assert entorno_api.cliente.post("/publico/reservas/confirmar", headers=headers, json={"codigo": codigo}).status_code == 409
    nuevo, _ = crear_publica(entorno_api, datos)
    assert nuevo["id"] != turno["id"]


def test_expiracion_invalida_referencia_y_libera_horario(entorno_api, reloj_publico):
    datos = datos_publicos(entorno_api.cliente)
    turno, headers = crear_publica(entorno_api, datos)
    reloj_publico[0] += timedelta(minutes=10)
    assert entorno_api.cliente.get("/publico/reservas/actual", headers=headers).status_code == 410
    assert entorno_api.cliente.post("/publico/reservas", json=datos, headers=headers).status_code == 410
    assert entorno_api.cliente.post("/publico/reservas/confirmar", json={"codigo": entorno_api.correos[-1]["codigo"]}, headers=headers).status_code == 410
    nuevo, _ = crear_publica(entorno_api, datos)
    assert nuevo["id"] != turno["id"]


def test_codigo_vence_al_inicio_cercano(entorno_api, reloj_publico):
    reloj_publico[0] = reloj_publico[0].replace(minute=27)
    turno, _ = crear_publica(entorno_api)
    assert datetime.fromisoformat(turno["vence_en"]) == reloj_publico[0].replace(minute=30)


def test_contacto_existente_no_se_sobrescribe_ni_expone_cuenta(entorno_api, reloj_publico):
    cliente = entorno_api.cliente
    cuenta = registrar(cliente, "cliente@example.com", nombre="Nombre Original")
    token = login(cliente, "cliente@example.com")
    datos = datos_publicos(cliente, "CLIENTE@example.com")
    turno, headers = crear_publica(entorno_api, datos)
    assert turno["nombre"] == datos["nombre"]
    assert cliente.get("/mis-turnos", headers=cabecera(token)).json()["proximos"] == []
    assert cliente.post(f"/turnos/{turno['id']}/confirmar", headers=cabecera(token), json={"codigo": entorno_api.correos[-1]["codigo"]}).status_code == 404
    with entorno_api.fabrica_sesion() as sesion:
        contacto = sesion.scalar(select(Cliente).where(Cliente.email == "cliente@example.com"))
        assert contacto.nombre == "Nombre Original Prueba"
        assert sesion.get(Usuario, cuenta["id"]).nombre == "Nombre Original"
    otros = datos_publicos(cliente, "cliente@example.com")
    assert cliente.post("/turnos", headers=cabecera(token), json={k: otros[k] for k in ("fecha", "franja_horaria_id", "tipo_corte_id")}).status_code == 201
    tercero = datos_publicos(cliente, "cliente@example.com")
    respuesta = cliente.post("/publico/reservas", json=tercero, headers={"X-Reserva-Token": token_hex(32)})
    assert respuesta.status_code == 409 and respuesta.json()["detail"]["codigo"] == "limite_turnos"


def test_email_del_personal_no_autentica_ni_expone_datos(entorno_api, reloj_publico):
    cliente = entorno_api.cliente
    admin = cabecera(token_admin(cliente))
    # La cuenta seeded usa un dominio .local, no admitido por EmailStr.
    with entorno_api.fabrica_sesion() as sesion:
        usuario = sesion.scalar(select(Usuario).where(Usuario.email == "admin@pruebas.local"))
        usuario.email = "personal@example.com"
        sesion.commit()
    turno, headers = crear_publica(entorno_api, datos_publicos(cliente, "personal@example.com"))
    assert turno["nombre"] == "Contacto Nuevo"
    assert cliente.get("/auth/me", headers=admin).json()["es_dueno"] is True
    assert cliente.get("/auth/me", headers=headers).status_code == 401
    assert all(c["email"] != "personal@example.com" for c in cliente.get("/clientes", headers=admin).json())
    assert cliente.post("/publico/reservas/confirmar", headers=headers, json={"codigo": entorno_api.correos[-1]["codigo"]}).status_code == 200
    assert cliente.get("/auth/me", headers=headers).status_code == 401


def test_limites_por_destinatario_y_origen_sin_enviar_correo(entorno_api, reloj_publico):
    datos = {**datos_publicos(entorno_api.cliente), "fecha": "2030-06-03"}
    # Los intentos inválidos también consumen cupo; cambiar IP no elude el correo.
    for intento in range(4):
        with TestClient(app, client=(f"192.0.2.{intento + 1}", 40000)) as cliente:
            assert cliente.post("/publico/reservas", json=datos, headers={"X-Reserva-Token": token_hex(32)}).status_code == 400
    with TestClient(app, client=("192.0.2.9", 40000)) as cliente:
        assert cliente.post("/publico/reservas", json=datos, headers={"X-Reserva-Token": token_hex(32)}).status_code == 429
    for intento in range(12):
        resultado = entorno_api.cliente.post("/publico/reservas", json={**datos, "email": f"distinto{intento}@example.com"}, headers={"X-Reserva-Token": token_hex(32)})
        assert resultado.status_code == 400
    assert entorno_api.cliente.post("/publico/reservas", json={**datos, "email": "ultimo@example.com"}, headers={"X-Reserva-Token": token_hex(32)}).status_code == 429
    assert not entorno_api.correos


def test_agenda_y_alta_presencial_con_contactos_sin_password(entorno_api, reloj_publico):
    cliente = entorno_api.cliente
    turno, _ = crear_publica(entorno_api)
    admin = cabecera(token_admin(cliente))
    agenda = cliente.get("/admin/turnos?fecha=2030-06-04", headers=admin).json()["turnos"]
    assert agenda[0]["id"] == turno["id"] and agenda[0]["cliente"]["nombre"] == "Contacto Nuevo"
    contacto = cliente.post("/clientes", headers=admin, json={"nombre": "Presencial", "celular": "3435550202", "email": "presencial@example.com"})
    assert contacto.status_code == 201
    datos = datos_publicos(cliente)
    resultado = cliente.post("/admin/turnos-cliente", headers=admin, json={"cliente_id": contacto.json()["id"], **{k: datos[k] for k in ("fecha", "franja_horaria_id", "tipo_corte_id")}})
    assert resultado.status_code == 201 and resultado.json()["estado"] == "confirmado"
    assert len(entorno_api.correos) == 1
    assert cliente.post(f"/admin/turnos/{turno['id']}/cancelar", headers=admin).status_code == 200
    with entorno_api.fabrica_sesion() as sesion:
        assert sesion.scalar(select(Usuario).where(Usuario.email == "presencial@example.com")) is None


def test_referencia_no_permite_ver_ni_confirmar_otra_reserva(entorno_api, reloj_publico, monkeypatch):
    monkeypatch.setattr("services.reservas.generar_codigo", lambda: "123456")
    uno, referencia_uno = crear_publica(entorno_api)
    monkeypatch.setattr("services.reservas.generar_codigo", lambda: "654321")
    dos, referencia_dos = crear_publica(entorno_api, datos_publicos(entorno_api.cliente, "otra@example.com"))
    cliente = entorno_api.cliente
    estado = cliente.get("/publico/reservas/actual", headers=referencia_uno, params={"id": dos["id"], "email": dos["email"]})
    assert estado.json()["id"] == uno["id"] and dos["email"] not in estado.text
    assert cliente.post("/publico/reservas/confirmar", headers=referencia_dos, json={"codigo": "123456"}).status_code == 400
    assert cliente.get("/publico/reservas/actual", headers=referencia_dos).json()["estado"] == "pendiente"


def test_presencial_de_cliente_anterior_conserva_rutas_personales(entorno_api, reloj_publico):
    cliente = entorno_api.cliente
    registrar(cliente, "anterior@example.com")
    headers = cabecera(login(cliente, "anterior@example.com"))
    admin = cabecera(token_admin(cliente))
    contacto = next(c for c in cliente.get("/clientes", headers=admin).json() if c["email"] == "anterior@example.com")
    datos = datos_publicos(cliente)
    turno = cliente.post("/admin/turnos-cliente", headers=admin, json={"cliente_id": contacto["id"], **{k: datos[k] for k in ("fecha", "franja_horaria_id", "tipo_corte_id")}})
    assert turno.status_code == 201
    assert cliente.get("/mis-turnos", headers=headers).json()["proximos"][0]["id"] == turno.json()["id"]
    assert cliente.post(f"/turnos/{turno.json()['id']}/solicitar-cancelacion", headers=headers).status_code == 200
