from datetime import date, datetime, timedelta, timezone

from tests.ayudas import (
    autorizacion,
    buscar_franja,
    crear_turno,
    horas_disponibles,
    reservar_y_confirmar,
)
from tests.conftest import (
    FECHA_DOMINGO,
    FECHA_FUERA_DE_RANGO,
    FECHA_LUNES,
    FECHA_MARTES,
    FECHA_MIERCOLES,
    HORA_MANANA,
    HORA_TARDE,
)

FECHA_HOY = date(2026, 11, 27)


def _disponibilidad(cliente_api, cabecera, fecha):
    return cliente_api.get(
        "/disponibilidad",
        params={"fecha": fecha.isoformat()},
        headers=cabecera,
    )


def test_martes_ofrece_las_14_franjas(cliente_api):
    cabecera = autorizacion(cliente_api)

    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MARTES)

    assert respuesta.status_code == 200, respuesta.text
    horas = horas_disponibles(respuesta)
    assert len(horas) == 14
    assert horas[0] == "09:30"
    assert horas[-1] == "19:30"


def test_lunes_y_domingo_no_tienen_franjas(cliente_api):
    cabecera = autorizacion(cliente_api)

    for fecha in (FECHA_LUNES, FECHA_DOMINGO):
        respuesta = _disponibilidad(cliente_api, cabecera, fecha)
        assert respuesta.status_code == 200, respuesta.text
        assert respuesta.json()["franjas"] == []


def test_fechas_fuera_de_rango(cliente_api):
    cabecera = autorizacion(cliente_api)

    for fecha in (date(2026, 11, 26), FECHA_FUERA_DE_RANGO):
        respuesta = _disponibilidad(cliente_api, cabecera, fecha)
        assert respuesta.status_code == 400
        assert respuesta.json()["detail"]["codigo"] == "fecha_fuera_de_rango"


def test_hoy_solo_ofrece_horarios_futuros(cliente_api, reloj):
    # 12:45 local: quedan solo las franjas de la tarde.
    reloj["ahora"] = datetime(2026, 11, 27, 15, 45, tzinfo=timezone.utc)
    cabecera = autorizacion(cliente_api)
    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_HOY)
    assert horas_disponibles(respuesta) == [
        "16:30",
        "17:00",
        "17:30",
        "18:00",
        "18:30",
        "19:00",
        "19:30",
    ]

    # 20:30 local: ya no queda ninguna.
    reloj["ahora"] = datetime(2026, 11, 27, 23, 30, tzinfo=timezone.utc)
    cabecera = autorizacion(cliente_api)
    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_HOY)
    assert horas_disponibles(respuesta) == []


def test_franja_deshabilitada_no_se_ofrece(cliente_api, sesion, franjas):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    franja.habilitada = False
    sesion.commit()

    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MARTES)

    assert "09:30" not in horas_disponibles(respuesta)
    assert len(horas_disponibles(respuesta)) == 13


def test_turnos_activos_ocupan_el_horario(cliente_api, correos, franjas):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )
    assert respuesta.status_code == 201, respuesta.text
    turno_id = respuesta.json()["id"]

    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MARTES)
    assert "09:30" not in horas_disponibles(respuesta)

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": correos[-1]["codigo"]},
        headers=cabecera,
    )
    assert respuesta.status_code == 200, respuesta.text
    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MARTES)
    assert "09:30" not in horas_disponibles(respuesta)

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/solicitar-cancelacion", headers=cabecera
    )
    assert respuesta.status_code == 200, respuesta.text
    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MARTES)
    assert "09:30" not in horas_disponibles(respuesta)


def test_pendiente_vencido_libera_el_horario(cliente_api, reloj, franjas):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )
    assert respuesta.status_code == 201, respuesta.text

    reloj["ahora"] += timedelta(minutes=11)
    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MARTES)

    assert "09:30" in horas_disponibles(respuesta)
    assert len(horas_disponibles(respuesta)) == 14


def test_misma_franja_en_fechas_distintas(cliente_api, franjas):
    cabecera = autorizacion(cliente_api)
    franja_martes = buscar_franja(franjas, 2, HORA_MANANA)
    franja_miercoles = buscar_franja(franjas, 3, HORA_MANANA)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja_martes.id
    )
    assert respuesta.status_code == 201, respuesta.text

    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MARTES)
    assert "09:30" not in horas_disponibles(respuesta)

    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MIERCOLES)
    assert "09:30" in horas_disponibles(respuesta)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MIERCOLES, franja_miercoles.id
    )
    assert respuesta.status_code == 201, respuesta.text


def test_reserva_confirmada_ocupa_el_horario(
    cliente_api, correos, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_TARDE)

    reservar_y_confirmar(
        cliente_api, cabecera, FECHA_MARTES, franja.id, correos
    )

    respuesta = _disponibilidad(cliente_api, cabecera, FECHA_MARTES)
    assert "19:30" not in horas_disponibles(respuesta)
