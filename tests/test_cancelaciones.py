from datetime import datetime, timezone

from tests.ayudas import (
    autorizacion,
    autorizacion_admin,
    buscar_franja,
    crear_turno,
    reservar_y_confirmar,
)
from tests.conftest import FECHA_MARTES, FECHA_MIERCOLES, HORA_MANANA


def _horas_disponibles(cliente_api, cabecera, fecha):
    respuesta = cliente_api.get(
        "/disponibilidad",
        params={"fecha": fecha.isoformat()},
        headers=cabecera,
    )
    return [franja["hora"] for franja in respuesta.json()["franjas"]]


def test_cliente_solicita_cancelacion_de_confirmado(
    cliente_api, correos, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "cancelacion_solicitada"

    # La solicitud abierta conserva el cupo.
    assert "09:30" not in _horas_disponibles(
        cliente_api, cabecera, FECHA_MARTES
    )


def test_no_se_solicita_cancelacion_de_pendiente(
    cliente_api, correos, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )
    turno_id = respuesta.json()["id"]

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "estado_invalido"


def test_no_se_solicita_cancelacion_de_turno_ajeno(
    cliente_api, correos, franjas
):
    cabecera_a = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera_a, FECHA_MARTES, franja.id, correos
    )

    cabecera_b = autorizacion(cliente_api, email="otro@test.com")
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera_b
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["detail"]["codigo"] == "turno_no_encontrado"


def test_no_se_solicita_cancelacion_de_turno_iniciado(
    cliente_api, correos, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )

    # 09:31 local del día del turno.
    reloj["ahora"] = datetime(2026, 12, 1, 12, 31, tzinfo=timezone.utc)
    cabecera = autorizacion(cliente_api)
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "turno_iniciado"


def test_admin_acepta_solicitud_y_libera_cupo(
    cliente_api, correos, admin, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )
    cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera
    )

    respuesta = cliente_api.post(
        f"/admin/turnos/{turno_id}/cancelar", headers=cabecera_admin
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "cancelado"
    assert "09:30" in _horas_disponibles(
        cliente_api, cabecera, FECHA_MARTES
    )


def test_admin_rechaza_solicitud_y_mantiene_reserva(
    cliente_api, correos, admin, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )
    cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera
    )

    respuesta = cliente_api.post(
        f"/admin/turnos/{turno_id}/rechazar-cancelacion",
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "confirmado"
    assert "09:30" not in _horas_disponibles(
        cliente_api, cabecera, FECHA_MARTES
    )


def test_admin_cancela_pendiente_directamente(
    cliente_api, correos, admin, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )
    turno_id = respuesta.json()["id"]

    respuesta = cliente_api.post(
        f"/admin/turnos/{turno_id}/cancelar", headers=cabecera_admin
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "cancelado"


def test_admin_cancela_confirmado_directamente(
    cliente_api, correos, admin, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )

    respuesta = cliente_api.post(
        f"/admin/turnos/{turno_id}/cancelar", headers=cabecera_admin
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "cancelado"


def test_admin_no_cancela_turno_iniciado(
    cliente_api, correos, admin, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )

    reloj["ahora"] = datetime(2026, 12, 1, 12, 31, tzinfo=timezone.utc)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    respuesta = cliente_api.post(
        f"/admin/turnos/{turno_id}/cancelar", headers=cabecera_admin
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "turno_iniciado"


def test_admin_no_cancela_turno_ya_cancelado(
    cliente_api, correos, admin, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )
    turno_id = respuesta.json()["id"]
    cliente_api.post(
        f"/admin/turnos/{turno_id}/cancelar", headers=cabecera_admin
    )

    respuesta = cliente_api.post(
        f"/admin/turnos/{turno_id}/cancelar", headers=cabecera_admin
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "estado_invalido"


def test_admin_no_rechaza_si_no_hay_solicitud(
    cliente_api, correos, admin, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )

    respuesta = cliente_api.post(
        f"/admin/turnos/{turno_id}/rechazar-cancelacion",
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "estado_invalido"


def test_mis_turnos_separa_proximos_e_historial(
    cliente_api, correos, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    franja_martes = buscar_franja(franjas, 2, HORA_MANANA)
    franja_miercoles = buscar_franja(franjas, 3, HORA_MANANA)

    turno_confirmado = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja_martes.id, correos
    )
    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MIERCOLES, franja_miercoles.id
    )
    turno_pendiente = respuesta.json()["id"]

    respuesta = cliente_api.get("/mis-turnos", headers=cabecera)
    cuerpo = respuesta.json()
    assert {t["id"] for t in cuerpo["proximos"]} == {
        turno_confirmado,
        turno_pendiente,
    }
    assert cuerpo["historial"] == []

    # Miércoles 09:31 local: ambos turnos ya empezaron.
    reloj["ahora"] = datetime(2026, 12, 2, 12, 31, tzinfo=timezone.utc)
    cabecera = autorizacion(cliente_api)
    respuesta = cliente_api.get("/mis-turnos", headers=cabecera)
    cuerpo = respuesta.json()

    assert cuerpo["proximos"] == []
    historial = {t["id"]: t for t in cuerpo["historial"]}
    assert historial[turno_confirmado]["estado"] == "confirmado"
    assert historial[turno_pendiente]["estado"] == "vencido"


def test_solicitud_abierta_sale_de_acciones_pendientes_al_iniciar(
    cliente_api, correos, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )
    cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera
    )

    reloj["ahora"] = datetime(2026, 12, 1, 12, 31, tzinfo=timezone.utc)
    cabecera = autorizacion(cliente_api)
    respuesta = cliente_api.get("/mis-turnos", headers=cabecera)

    historial = {t["id"]: t for t in respuesta.json()["historial"]}
    assert historial[turno_id]["estado"] == "cancelacion_solicitada"
