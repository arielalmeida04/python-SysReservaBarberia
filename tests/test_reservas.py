from datetime import date, datetime, time, timedelta, timezone

from app.models.tipos import EstadoTurno
from app.repositories import franjas as repo_franjas
from app.repositories import turnos as repo_turnos
from app.services import correo
from tests.ayudas import (
    autorizacion,
    buscar_franja,
    crear_turno,
)
from tests.conftest import (
    FECHA_FUERA_DE_RANGO,
    FECHA_LUNES,
    FECHA_MARTES,
    FECHA_MIERCOLES,
    HORA_MANANA,
)

FECHA_HOY = date(2026, 11, 27)


def _vence(respuesta) -> datetime:
    return datetime.fromisoformat(
        respuesta.json()["vence_en"].replace("Z", "+00:00")
    )


def test_crear_turno_devuelve_201_y_envia_codigo(
    cliente_api, correos, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)

    respuesta = crear_turno(
        cliente_api,
        cabecera,
        FECHA_MARTES,
        franja.id,
        detalle="Corte de pelo",
    )

    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["estado"] == "pendiente"
    assert cuerpo["correo_enviado"] is True
    assert cuerpo["vence_en"]
    assert _vence(respuesta) == datetime(
        2026, 11, 27, 12, 10, tzinfo=timezone.utc
    )
    assert len(correos) == 1
    assert correos[0]["destinatario"] == "cliente@test.com"
    assert len(correos[0]["codigo"]) == 6
    assert correos[0]["codigo"].isdigit()


def test_vence_al_inicio_si_falta_menos_de_10_minutos(
    cliente_api, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 5, HORA_MANANA)
    # 09:25 local: el turno de 09:30 vence a las 09:30, no a las 09:35.
    reloj["ahora"] = datetime(2026, 11, 27, 12, 25, tzinfo=timezone.utc)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_HOY, franja.id
    )

    assert respuesta.status_code == 201, respuesta.text
    assert _vence(respuesta) == datetime(
        2026, 11, 27, 12, 30, tzinfo=timezone.utc
    )


def test_si_falla_el_correo_la_reserva_se_crea_igual(
    cliente_api, monkeypatch, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    monkeypatch.setattr(
        correo, "enviar_codigo", lambda *args, **kwargs: False
    )

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )

    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["correo_enviado"] is False

    listado = cliente_api.get("/mis-turnos", headers=cabecera)
    assert len(listado.json()["proximos"]) == 1


def test_mismo_horario_ocupado_por_otro_cliente(
    cliente_api, franjas
):
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    cabecera_a = autorizacion(cliente_api)
    respuesta = crear_turno(
        cliente_api, cabecera_a, FECHA_MARTES, franja.id
    )
    assert respuesta.status_code == 201, respuesta.text

    cabecera_b = autorizacion(cliente_api, email="otro@test.com")
    respuesta = crear_turno(
        cliente_api, cabecera_b, FECHA_MARTES, franja.id
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "horario_ocupado"


def test_limite_de_dos_turnos_activos(cliente_api, franjas):
    cabecera = autorizacion(cliente_api)
    franjas_martes = [
        buscar_franja(franjas, 2, hora)
        for hora in (time(9, 30), time(10, 0), time(10, 30))
    ]

    for franja in franjas_martes[:2]:
        respuesta = crear_turno(
            cliente_api, cabecera, FECHA_MARTES, franja.id
        )
        assert respuesta.status_code == 201, respuesta.text

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franjas_martes[2].id
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "limite_turnos"


def test_turnos_vencidos_no_cuentan_para_el_cupo(
    cliente_api, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    franja_1 = buscar_franja(franjas, 2, HORA_MANANA)
    franja_2 = buscar_franja(franjas, 2, time(10, 0))
    franja_3 = buscar_franja(franjas, 2, time(10, 30))

    for franja in (franja_1, franja_2):
        respuesta = crear_turno(
            cliente_api, cabecera, FECHA_MARTES, franja.id
        )
        assert respuesta.status_code == 201, respuesta.text

    reloj["ahora"] += timedelta(minutes=11)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja_3.id
    )
    assert respuesta.status_code == 201, respuesta.text

    respuesta = cliente_api.get("/mis-turnos", headers=cabecera)
    estados = {
        turno["id"]: turno["estado"]
        for turno in respuesta.json()["proximos"]
    }
    assert EstadoTurno.vencido.value in estados.values()


def test_pendiente_vencido_libera_el_mismo_horario(
    cliente_api, reloj, sesion, franjas
):
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    cabecera_a = autorizacion(cliente_api)
    respuesta = crear_turno(
        cliente_api, cabecera_a, FECHA_MARTES, franja.id
    )
    turno_a_id = respuesta.json()["id"]

    reloj["ahora"] += timedelta(minutes=11)

    cabecera_b = autorizacion(cliente_api, email="otro@test.com")
    respuesta = crear_turno(
        cliente_api, cabecera_b, FECHA_MARTES, franja.id
    )
    assert respuesta.status_code == 201, respuesta.text

    sesion.expire_all()
    turno_a = repo_turnos.obtener_por_id(sesion, turno_a_id)
    assert turno_a is not None
    assert turno_a.estado == EstadoTurno.vencido
    assert turno_a.codigo_verificacion_hash is None


def test_misma_franja_en_fechas_distintas(cliente_api, franjas):
    cabecera = autorizacion(cliente_api)
    franja_martes = buscar_franja(franjas, 2, HORA_MANANA)
    franja_miercoles = buscar_franja(franjas, 3, HORA_MANANA)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja_martes.id
    )
    assert respuesta.status_code == 201, respuesta.text

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MIERCOLES, franja_miercoles.id
    )
    assert respuesta.status_code == 201, respuesta.text


def test_horario_pasado_se_rechaza(cliente_api, reloj, franjas):
    franja = buscar_franja(franjas, 5, HORA_MANANA)
    reloj["ahora"] = datetime(2026, 11, 27, 13, 0, tzinfo=timezone.utc)
    cabecera = autorizacion(cliente_api)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_HOY, franja.id
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["detail"]["codigo"] == "horario_pasado"


def test_franja_de_otro_dia_se_rechaza(cliente_api, franjas):
    cabecera = autorizacion(cliente_api)
    franja_martes = buscar_franja(franjas, 2, HORA_MANANA)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MIERCOLES, franja_martes.id
    )

    assert respuesta.status_code == 400
    assert (
        respuesta.json()["detail"]["codigo"]
        == "franja_no_corresponde_al_dia"
    )


def test_no_se_reserva_en_dia_sin_atencion(
    cliente_api, sesion, franjas
):
    franja_lunes = repo_franjas.crear(
        sesion, dia=1, hora=time(9, 30)
    )
    sesion.commit()
    cabecera = autorizacion(cliente_api)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_LUNES, franja_lunes.id
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["detail"]["codigo"] == "dia_no_habilitado"


def test_franja_deshabilitada_se_rechaza(
    cliente_api, sesion, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    franja.habilitada = False
    sesion.commit()

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "franja_deshabilitada"


def test_fecha_fuera_de_rango_se_rechaza(cliente_api, franjas):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_FUERA_DE_RANGO, franja.id
    )

    assert respuesta.status_code == 400
    assert respuesta.json()["detail"]["codigo"] == "fecha_fuera_de_rango"


def test_franja_inexistente(cliente_api):
    cabecera = autorizacion(cliente_api)

    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, 999999
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["detail"]["codigo"] == "franja_no_encontrada"


def test_reserva_sin_sesion(cliente_api):
    respuesta = cliente_api.post(
        "/turnos",
        json={
            "fecha": FECHA_MARTES.isoformat(),
            "franja_horaria_id": 1,
        },
    )

    assert respuesta.status_code == 401


def test_detalle_se_guarda_y_se_lista(cliente_api, franjas):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    respuesta = crear_turno(
        cliente_api,
        cabecera,
        FECHA_MARTES,
        franja.id,
        detalle="Barba",
    )
    turno_id = respuesta.json()["id"]

    respuesta = cliente_api.get("/mis-turnos", headers=cabecera)

    turno = next(
        t for t in respuesta.json()["proximos"] if t["id"] == turno_id
    )
    assert turno["detalle"] == "Barba"
    assert turno["fecha"] == FECHA_MARTES.isoformat()
    assert turno["hora"] == "09:30"
