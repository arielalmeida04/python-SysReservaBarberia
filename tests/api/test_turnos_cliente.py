import re
from datetime import datetime, timedelta, timezone

from model.turno import Turno
from tests.comunes import (
    cabecera,
    crear_turno,
    dia_y_franja_libre,
    login,
    registrar,
    tipo_corte_inicial,
)
from utils import tiempo


def _token(headers):
    return headers["Authorization"].removeprefix("Bearer ")


def _cliente_con_token(entorno_api, email="turnos@ejemplo.com"):
    registrar(entorno_api.cliente, email)
    return cabecera(login(entorno_api.cliente, email))


def _actualizar(entorno_api, turno_id, **campos):
    with entorno_api.fabrica_sesion() as sesion:
        turno = sesion.get(Turno, turno_id)
        for nombre, valor in campos.items():
            setattr(turno, nombre, valor)
        sesion.commit()


def test_crear_turno_devuelve_pendiente_y_envia_codigo(entorno_api):
    headers = _cliente_con_token(entorno_api)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, _token(headers))

    turno = crear_turno(entorno_api.cliente, _token(headers), fecha, franja_id)

    assert turno["id"] > 0
    assert turno["estado"] == "pendiente"
    assert datetime.fromisoformat(turno["vence_en"]).tzinfo is not None
    assert turno["correo_enviado"] is True
    assert len(entorno_api.correos) == 1
    assert re.fullmatch(r"\d{6}", entorno_api.correos[0]["codigo"])

    disponibles = entorno_api.cliente.get(
        "/disponibilidad", params={"fecha": fecha}, headers=headers
    ).json()["franjas"]
    assert all(f["franja_horaria_id"] != franja_id for f in disponibles)


def test_confirmar_con_codigo_correcto_invalida_el_codigo(entorno_api):
    headers = _cliente_con_token(entorno_api)
    token = _token(headers)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    turno = crear_turno(entorno_api.cliente, token, fecha, franja_id)

    respuesta = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/confirmar",
        json={"codigo": entorno_api.correos[-1]["codigo"]},
        headers=headers,
    )
    assert respuesta.status_code == 200
    assert respuesta.json() == {"id": turno["id"], "estado": "confirmado"}

    otra_vez = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/confirmar",
        json={"codigo": entorno_api.correos[-1]["codigo"]},
        headers=headers,
    )
    assert otra_vez.status_code == 409
    assert otra_vez.json()["detail"]["codigo"] == "estado_invalido"

    reenvio = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/reenviar-codigo", headers=headers
    )
    assert reenvio.status_code == 409


def test_codigo_incorrecto_cuenta_intentos_y_vence_al_quinto(entorno_api):
    headers = _cliente_con_token(entorno_api)
    token = _token(headers)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    turno = crear_turno(entorno_api.cliente, token, fecha, franja_id)

    for intento, restantes in enumerate([4, 3, 2, 1], start=1):
        respuesta = entorno_api.cliente.post(
            f"/turnos/{turno['id']}/confirmar",
            json={"codigo": "000000"},
            headers=headers,
        )
        assert respuesta.status_code == 400, respuesta.text
        assert respuesta.json()["detail"]["codigo"] == "codigo_invalido"
        assert respuesta.json()["detail"]["intentos_restantes"] == restantes

    agotado = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/confirmar",
        json={"codigo": "000000"},
        headers=headers,
    )
    assert agotado.status_code == 409
    assert agotado.json()["detail"]["codigo"] == "codigo_agotado"

    con_codigo_correcto = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/confirmar",
        json={"codigo": entorno_api.correos[-1]["codigo"]},
        headers=headers,
    )
    assert con_codigo_correcto.status_code == 409

    disponibles = entorno_api.cliente.get(
        "/disponibilidad", params={"fecha": fecha}, headers=headers
    ).json()["franjas"]
    assert any(f["franja_horaria_id"] == franja_id for f in disponibles)


def test_reenvio_inmediato_devuelve_429_sin_cambiar_plazo(entorno_api):
    headers = _cliente_con_token(entorno_api)
    token = _token(headers)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    turno = crear_turno(entorno_api.cliente, token, fecha, franja_id)

    respuesta = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/reenviar-codigo", headers=headers
    )
    assert respuesta.status_code == 429
    detalle = respuesta.json()["detail"]
    assert detalle["codigo"] == "reenvio_reciente"
    assert detalle["segundos_restantes"] > 0
    assert len(entorno_api.correos) == 1


def test_reenvio_tras_el_minuto_renueva_codigo_y_mantiene_plazo(entorno_api):
    headers = _cliente_con_token(entorno_api)
    token = _token(headers)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    turno = crear_turno(entorno_api.cliente, token, fecha, franja_id)
    codigo_viejo = entorno_api.correos[-1]["codigo"]
    vence_en = turno["vence_en"]

    _actualizar(
        entorno_api,
        turno["id"],
        ultimo_envio_codigo_en=datetime.now(timezone.utc) - timedelta(seconds=61),
    )

    reenvio = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/reenviar-codigo", headers=headers
    )
    assert reenvio.status_code == 200, reenvio.text
    assert reenvio.json()["correo_enviado"] is True
    assert reenvio.json()["vence_en"] == vence_en
    codigo_nuevo = entorno_api.correos[-1]["codigo"]

    viejo = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/confirmar",
        json={"codigo": codigo_viejo},
        headers=headers,
    )
    assert viejo.status_code == 400

    nuevo = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/confirmar",
        json={"codigo": codigo_nuevo},
        headers=headers,
    )
    assert nuevo.status_code == 200
    assert nuevo.json()["estado"] == "confirmado"


def test_plazo_vencido_devuelve_409_y_libera_el_cupo(entorno_api):
    headers = _cliente_con_token(entorno_api)
    token = _token(headers)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    turno = crear_turno(entorno_api.cliente, token, fecha, franja_id)

    _actualizar(
        entorno_api,
        turno["id"],
        vence_en=datetime.now(timezone.utc) - timedelta(seconds=1),
    )

    respuesta = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/confirmar",
        json={"codigo": entorno_api.correos[-1]["codigo"]},
        headers=headers,
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "plazo_vencido"

    disponibles = entorno_api.cliente.get(
        "/disponibilidad", params={"fecha": fecha}, headers=headers
    ).json()["franjas"]
    assert any(f["franja_horaria_id"] == franja_id for f in disponibles)

    mios = entorno_api.cliente.get("/mis-turnos", headers=headers).json()
    assert any(t["id"] == turno["id"] and t["estado"] == "vencido" for t in mios["proximos"])


def test_turno_ajeno_responde_404_en_rutas_del_cliente(entorno_api):
    headers = _cliente_con_token(entorno_api, "dueno@ejemplo.com")
    token = _token(headers)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    turno = crear_turno(entorno_api.cliente, token, fecha, franja_id)

    registrar(entorno_api.cliente, "otro@ejemplo.com")
    ajeno = cabecera(login(entorno_api.cliente, "otro@ejemplo.com"))

    rutas = [
        entorno_api.cliente.post(
            f"/turnos/{turno['id']}/confirmar",
            json={"codigo": "123456"},
            headers=ajeno,
        ),
        entorno_api.cliente.post(
            f"/turnos/{turno['id']}/reenviar-codigo", headers=ajeno
        ),
        entorno_api.cliente.post(
            f"/turnos/{turno['id']}/solicitar-cancelacion", headers=ajeno
        ),
    ]
    for respuesta in rutas:
        assert respuesta.status_code == 404, respuesta.text
        assert respuesta.json()["detail"]["codigo"] == "turno_no_encontrado"


def test_limite_de_dos_turnos_activos(entorno_api):
    headers = _cliente_con_token(entorno_api)
    token = _token(headers)
    fecha, primera = dia_y_franja_libre(entorno_api.cliente, token)
    crear_turno(entorno_api.cliente, token, fecha, primera)

    _, segunda = dia_y_franja_libre(entorno_api.cliente, token)
    crear_turno(entorno_api.cliente, token, fecha, segunda)

    _, tercera = dia_y_franja_libre(entorno_api.cliente, token)
    respuesta = entorno_api.cliente.post(
        "/turnos",
        json={
            "fecha": fecha,
            "franja_horaria_id": tercera,
            "tipo_corte_id": tipo_corte_inicial(
                entorno_api.cliente, token
            ),
        },
        headers=headers,
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "limite_turnos"


def test_mis_turnos_separa_proximos_e_historial(entorno_api):
    headers = _cliente_con_token(entorno_api)
    token = _token(headers)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    turno = crear_turno(entorno_api.cliente, token, fecha, franja_id)

    mios = entorno_api.cliente.get("/mis-turnos", headers=headers).json()
    assert [t["id"] for t in mios["proximos"]] == [turno["id"]]
    assert mios["historial"] == []
    assert mios["proximos"][0]["hora"]

    ayer = tiempo.fecha_local(tiempo.ahora_utc()) - timedelta(days=1)
    _actualizar(entorno_api, turno["id"], fecha=ayer)

    mios = entorno_api.cliente.get("/mis-turnos", headers=headers).json()
    assert mios["proximos"] == []
    assert [t["id"] for t in mios["historial"]] == [turno["id"]]
