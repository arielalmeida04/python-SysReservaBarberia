from datetime import timedelta

from model.turno import Turno
from tests.comunes import (
    cabecera,
    crear_turno,
    crear_y_confirmar,
    dia_y_franja_libre,
    login,
    registrar,
    token_admin,
)
from utils import tiempo


def _cliente(entorno_api, email="admin-cliente@ejemplo.com"):
    registrar(entorno_api.cliente, email)
    token = login(entorno_api.cliente, email)
    return token, cabecera(token)


def _esta_libre(entorno_api, headers, fecha, franja_id):
    franjas = entorno_api.cliente.get(
        "/disponibilidad", params={"fecha": fecha}, headers=headers
    ).json()["franjas"]
    return any(f["franja_horaria_id"] == franja_id for f in franjas)


def test_admin_ve_70_franjas_y_puede_deshabilitar(entorno_api):
    token, headers = _cliente(entorno_api)
    admin = cabecera(token_admin(entorno_api.cliente))

    respuesta = entorno_api.cliente.get("/admin/franjas", headers=admin)
    assert respuesta.status_code == 200
    franjas = respuesta.json()
    assert len(franjas) == 70
    assert {f["dia"] for f in franjas} == {2, 3, 4, 5, 6}

    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    assert _esta_libre(entorno_api, headers, fecha, franja_id)

    deshabilitada = entorno_api.cliente.patch(
        f"/admin/franjas/{franja_id}",
        json={"habilitada": False},
        headers=admin,
    )
    assert deshabilitada.status_code == 200
    assert deshabilitada.json()["habilitada"] is False
    assert not _esta_libre(entorno_api, headers, fecha, franja_id)

    habilitada = entorno_api.cliente.patch(
        f"/admin/franjas/{franja_id}",
        json={"habilitada": True},
        headers=admin,
    )
    assert habilitada.status_code == 200
    assert _esta_libre(entorno_api, headers, fecha, franja_id)


def test_agenda_admin_muestra_el_cliente_y_su_estado(entorno_api):
    token, _headers = _cliente(entorno_api)
    turno = crear_y_confirmar(entorno_api, token)
    admin = cabecera(token_admin(entorno_api.cliente))

    respuesta = entorno_api.cliente.get(
        "/admin/turnos", params={"fecha": turno["fecha"]}, headers=admin
    )
    assert respuesta.status_code == 200, respuesta.text
    agenda = respuesta.json()
    assert agenda["fecha"] == turno["fecha"]
    filas = [f for f in agenda["turnos"] if f["id"] == turno["id"]]
    assert len(filas) == 1
    assert filas[0]["estado"] == "confirmado"
    assert filas[0]["cliente"]["email"] == "admin-cliente@ejemplo.com"
    assert filas[0]["hora"]


def test_admin_cancela_y_libera_el_cupo(entorno_api):
    token, headers = _cliente(entorno_api)
    turno = crear_y_confirmar(entorno_api, token)
    admin = cabecera(token_admin(entorno_api.cliente))

    respuesta = entorno_api.cliente.post(
        f"/admin/turnos/{turno['id']}/cancelar", headers=admin
    )
    assert respuesta.status_code == 200
    assert respuesta.json()["estado"] == "cancelado"

    # La franja sigue habilitada: el horario vuelve a ofrecerse.
    assert _esta_libre(entorno_api, headers, turno["fecha"], turno["franja_id"])


def test_solicitud_de_cancelacion_no_libera_cupo_y_rechazar_lo_mantiene(entorno_api):
    token, headers = _cliente(entorno_api)
    turno = crear_y_confirmar(entorno_api, token)
    admin = cabecera(token_admin(entorno_api.cliente))

    solicitud = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/solicitar-cancelacion", headers=headers
    )
    assert solicitud.status_code == 200
    assert solicitud.json()["estado"] == "cancelacion_solicitada"
    assert not _esta_libre(entorno_api, headers, turno["fecha"], turno["franja_id"])

    rechazo = entorno_api.cliente.post(
        f"/admin/turnos/{turno['id']}/rechazar-cancelacion", headers=admin
    )
    assert rechazo.status_code == 200
    assert rechazo.json()["estado"] == "confirmado"
    assert not _esta_libre(entorno_api, headers, turno["fecha"], turno["franja_id"])

    entorno_api.cliente.post(
        f"/turnos/{turno['id']}/solicitar-cancelacion", headers=headers
    )
    aceptacion = entorno_api.cliente.post(
        f"/admin/turnos/{turno['id']}/cancelar", headers=admin
    )
    assert aceptacion.status_code == 200
    assert aceptacion.json()["estado"] == "cancelado"
    assert _esta_libre(entorno_api, headers, turno["fecha"], turno["franja_id"])


def test_no_se_puede_cancelar_un_turno_ya_iniciado(entorno_api):
    token, headers = _cliente(entorno_api)
    turno = crear_y_confirmar(entorno_api, token)
    admin = cabecera(token_admin(entorno_api.cliente))

    ayer = tiempo.fecha_local(tiempo.ahora_utc()) - timedelta(days=1)
    with entorno_api.fabrica_sesion() as sesion:
        fila = sesion.get(Turno, turno["id"])
        fila.fecha = ayer
        sesion.commit()

    cliente = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/solicitar-cancelacion", headers=headers
    )
    admin_respuesta = entorno_api.cliente.post(
        f"/admin/turnos/{turno['id']}/cancelar", headers=admin
    )
    for respuesta in (cliente, admin_respuesta):
        assert respuesta.status_code == 409
        assert respuesta.json()["detail"]["codigo"] == "turno_iniciado"


def test_cliente_no_puede_solicitar_cancelacion_de_pendiente(entorno_api):
    token, headers = _cliente(entorno_api)
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    turno = crear_turno(entorno_api.cliente, token, fecha, franja_id)
    respuesta = entorno_api.cliente.post(
        f"/turnos/{turno['id']}/solicitar-cancelacion", headers=headers
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "estado_invalido"


def test_admin_turno_inexistente_devuelve_404(entorno_api):
    admin = cabecera(token_admin(entorno_api.cliente))
    respuesta = entorno_api.cliente.post(
        "/admin/turnos/999999/cancelar", headers=admin
    )
    assert respuesta.status_code == 404
    assert respuesta.json()["detail"]["codigo"] == "turno_no_encontrado"
