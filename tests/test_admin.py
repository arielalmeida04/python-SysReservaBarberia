from datetime import datetime, time, timezone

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


def test_admin_lista_las_70_franjas(cliente_api, admin):
    cabecera_admin = autorizacion_admin(cliente_api, admin)

    respuesta = cliente_api.get("/admin/franjas", headers=cabecera_admin)

    assert respuesta.status_code == 200, respuesta.text
    franjas = respuesta.json()
    assert len(franjas) == 70
    assert franjas[0]["dia"] == 2
    assert franjas[0]["hora"] == "09:30"
    assert franjas[-1]["dia"] == 6
    assert franjas[-1]["hora"] == "19:30"


def test_cliente_no_accede_a_rutas_de_admin(cliente_api, admin):
    cabecera = autorizacion(cliente_api)

    assert cliente_api.get("/admin/franjas", headers=cabecera).status_code == 403
    assert (
        cliente_api.patch(
            "/admin/franjas/1",
            json={"habilitada": False},
            headers=cabecera,
        ).status_code
        == 403
    )
    assert (
        cliente_api.post(
            "/admin/turnos/1/cancelar", headers=cabecera
        ).status_code
        == 403
    )


def test_admin_con_contrasena_incorrecta_no_entra(cliente_api, admin):
    respuesta = cliente_api.post(
        "/auth/login",
        json={"email": admin.email, "contrasena": "incorrecta"},
    )

    assert respuesta.status_code == 401


def test_deshabilitar_franja_afecta_solo_nuevas_reservas(
    cliente_api, correos, admin, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja_manana = buscar_franja(franjas, 2, HORA_MANANA)
    franja_siguiente = buscar_franja(franjas, 2, time(10, 0))

    turno_id = reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja_siguiente.id, correos
    )

    respuesta = cliente_api.patch(
        f"/admin/franjas/{franja_manana.id}",
        json={"habilitada": False},
        headers=cabecera_admin,
    )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["habilitada"] is False
    assert respuesta.json()["hora"] == "09:30"

    horas = _horas_disponibles(cliente_api, cabecera, FECHA_MARTES)
    assert "09:30" not in horas

    # El turno existente conserva su horario y su estado.
    respuesta = cliente_api.get("/mis-turnos", headers=cabecera)
    turno = next(
        t for t in respuesta.json()["proximos"] if t["id"] == turno_id
    )
    assert turno["hora"] == "10:00"
    assert turno["estado"] == "confirmado"

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera
    )
    assert respuesta.status_code == 200, respuesta.text

    respuesta = cliente_api.patch(
        f"/admin/franjas/{franja_manana.id}",
        json={"habilitada": True},
        headers=cabecera_admin,
    )
    assert respuesta.status_code == 200
    horas = _horas_disponibles(cliente_api, cabecera, FECHA_MARTES)
    assert "09:30" in horas


def test_admin_patch_franja_inexistente(cliente_api, admin):
    cabecera_admin = autorizacion_admin(cliente_api, admin)

    respuesta = cliente_api.patch(
        "/admin/franjas/999999",
        json={"habilitada": False},
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["detail"]["codigo"] == "franja_no_encontrada"


def test_agenda_admin_del_dia(cliente_api, correos, admin, franjas):
    cabecera_a = autorizacion(cliente_api)
    cabecera_b = autorizacion(cliente_api, email="otro@test.com")
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja_1 = buscar_franja(franjas, 2, HORA_MANANA)
    franja_2 = buscar_franja(franjas, 2, time(10, 0))

    respuesta = crear_turno(
        cliente_api, cabecera_a, FECHA_MARTES, franja_1.id
    )
    assert respuesta.status_code == 201
    turno_1 = respuesta.json()["id"]
    respuesta = crear_turno(
        cliente_api, cabecera_b, FECHA_MARTES, franja_2.id
    )
    assert respuesta.status_code == 201

    respuesta = cliente_api.get(
        "/admin/turnos",
        params={"fecha": FECHA_MARTES.isoformat()},
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["fecha"] == FECHA_MARTES.isoformat()
    assert [t["hora"] for t in cuerpo["turnos"]] == ["09:30", "10:00"]
    assert cuerpo["turnos"][0]["cliente"]["email"] == "cliente@test.com"
    assert cuerpo["turnos"][0]["cliente"]["nombre"] == "Ana"
    assert cuerpo["turnos"][0]["estado"] == "pendiente"

    # Cancelar el primero se refleja en la agenda.
    cliente_api.post(
        f"/admin/turnos/{turno_1}/cancelar", headers=cabecera_admin
    )
    respuesta = cliente_api.get(
        "/admin/turnos",
        params={"fecha": FECHA_MARTES.isoformat()},
        headers=cabecera_admin,
    )
    estados = {t["id"]: t["estado"] for t in respuesta.json()["turnos"]}
    assert estados[turno_1] == "cancelado"


def test_agenda_admin_vacia_y_otra_fecha(cliente_api, admin, franjas):
    cabecera_admin = autorizacion_admin(cliente_api, admin)

    respuesta = cliente_api.get(
        "/admin/turnos",
        params={"fecha": FECHA_MIERCOLES.isoformat()},
        headers=cabecera_admin,
    )

    assert respuesta.status_code == 200
    assert respuesta.json()["turnos"] == []


def test_admin_ve_pendiente_vencido_como_vencido(
    cliente_api, correos, reloj, admin, franjas
):
    cabecera = autorizacion(cliente_api)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )
    turno_id = respuesta.json()["id"]

    reloj["ahora"] = datetime(2026, 12, 1, 12, 31, tzinfo=timezone.utc)
    cabecera_admin = autorizacion_admin(cliente_api, admin)
    respuesta = cliente_api.get(
        "/admin/turnos",
        params={"fecha": FECHA_MARTES.isoformat()},
        headers=cabecera_admin,
    )

    turno = respuesta.json()["turnos"][0]
    assert turno["id"] == turno_id
    assert turno["estado"] == "vencido"
