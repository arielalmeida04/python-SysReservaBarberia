from datetime import datetime, timedelta, timezone

from app.models.tipos import EstadoTurno
from app.repositories import turnos as repo_turnos
from tests.ayudas import (
    autorizacion,
    buscar_franja,
    crear_turno,
)
from tests.conftest import FECHA_MARTES, HORA_MANANA

FECHA_HOY = datetime(2026, 11, 27).date()


def _codigo_erroneo(codigo_correcto: str) -> str:
    return "000000" if codigo_correcto != "000000" else "111111"


def _crear_pendiente(cliente_api, cabecera, franjas, correos):
    franja = buscar_franja(franjas, 2, HORA_MANANA)
    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_MARTES, franja.id
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["id"], correos[-1]["codigo"], franja


def test_confirmar_con_codigo_valido(
    cliente_api, correos, sesion, franjas
):
    cabecera = autorizacion(cliente_api)
    turno_id, codigo, _franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo},
        headers=cabecera,
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "confirmado"

    sesion.expire_all()
    turno = repo_turnos.obtener_por_id(sesion, turno_id)
    assert turno.estado == EstadoTurno.confirmado
    assert turno.codigo_verificacion_hash is None

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo},
        headers=cabecera,
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "estado_invalido"


def test_cinco_intentos_fallidos_vencen_el_turno(
    cliente_api, correos, sesion, franjas
):
    cabecera = autorizacion(cliente_api)
    turno_id, codigo, franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )
    erroneo = _codigo_erroneo(codigo)

    for restantes in (4, 3, 2, 1):
        respuesta = cliente_api.post(
            f"/turnos/{turno_id}/confirmar",
            json={"codigo": erroneo},
            headers=cabecera,
        )
        assert respuesta.status_code == 400
        assert respuesta.json()["detail"]["codigo"] == "codigo_invalido"
        assert (
            respuesta.json()["detail"]["intentos_restantes"] == restantes
        )

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": erroneo},
        headers=cabecera,
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "codigo_agotado"

    sesion.expire_all()
    turno = repo_turnos.obtener_por_id(sesion, turno_id)
    assert turno.estado == EstadoTurno.vencido
    assert turno.codigo_verificacion_hash is None

    respuesta = cliente_api.get(
        "/disponibilidad",
        params={"fecha": FECHA_MARTES.isoformat()},
        headers=cabecera,
    )
    horas = [f["hora"] for f in respuesta.json()["franjas"]]
    assert "09:30" in horas

    cabecera_b = autorizacion(cliente_api, email="otro@test.com")
    respuesta = crear_turno(
        cliente_api, cabecera_b, FECHA_MARTES, franja.id
    )
    assert respuesta.status_code == 201, respuesta.text


def test_cuatro_fallos_y_luego_codigo_correcto(
    cliente_api, correos, franjas
):
    cabecera = autorizacion(cliente_api)
    turno_id, codigo, _franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )
    erroneo = _codigo_erroneo(codigo)

    for _ in range(4):
        respuesta = cliente_api.post(
            f"/turnos/{turno_id}/confirmar",
            json={"codigo": erroneo},
            headers=cabecera,
        )
        assert respuesta.status_code == 400

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo},
        headers=cabecera,
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "confirmado"


def test_plazo_vencido_no_confirma(
    cliente_api, correos, reloj, sesion, franjas
):
    cabecera = autorizacion(cliente_api)
    turno_id, codigo, franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )

    reloj["ahora"] += timedelta(minutes=10)

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo},
        headers=cabecera,
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "plazo_vencido"

    sesion.expire_all()
    turno = repo_turnos.obtener_por_id(sesion, turno_id)
    assert turno.estado == EstadoTurno.vencido
    assert turno.codigo_verificacion_hash is None

    cabecera_b = autorizacion(cliente_api, email="otro@test.com")
    respuesta = crear_turno(
        cliente_api, cabecera_b, FECHA_MARTES, franja.id
    )
    assert respuesta.status_code == 201, respuesta.text


def test_codigo_vence_al_inicio_del_turno(
    cliente_api, correos, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    franja = buscar_franja(franjas, 5, HORA_MANANA)
    reloj["ahora"] = datetime(2026, 11, 27, 12, 25, tzinfo=timezone.utc)
    respuesta = crear_turno(
        cliente_api, cabecera, FECHA_HOY, franja.id
    )
    assert respuesta.status_code == 201, respuesta.text
    turno_id = respuesta.json()["id"]
    codigo = correos[-1]["codigo"]

    # 09:31 local: el turno ya empezó, aunque pasaron 6 minutos.
    reloj["ahora"] = datetime(2026, 11, 27, 12, 31, tzinfo=timezone.utc)
    cabecera = autorizacion(cliente_api)
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo},
        headers=cabecera,
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "plazo_vencido"


def test_reenvio_invalida_codigo_anterior_y_conserva_plazo(
    cliente_api, correos, reloj, sesion, franjas
):
    cabecera = autorizacion(cliente_api)
    turno_id, codigo_viejo, _franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )
    vence_original = correos[-1]["vence_en"]

    reloj["ahora"] += timedelta(seconds=61)
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/reenviar-codigo", headers=cabecera
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["correo_enviado"] is True
    vence_reenvio = datetime.fromisoformat(
        respuesta.json()["vence_en"].replace("Z", "+00:00")
    )
    assert vence_reenvio == vence_original
    codigo_nuevo = correos[-1]["codigo"]
    assert codigo_nuevo != codigo_viejo

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo_viejo},
        headers=cabecera,
    )
    assert respuesta.status_code == 400
    assert respuesta.json()["detail"]["codigo"] == "codigo_invalido"

    sesion.expire_all()
    turno = repo_turnos.obtener_por_id(sesion, turno_id)
    assert turno.intentos_codigo == 1
    assert turno.vence_en == vence_original

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo_nuevo},
        headers=cabecera,
    )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "confirmado"


def test_reenvio_limitado_a_un_minuto(
    cliente_api, correos, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    turno_id, _codigo, _franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/reenviar-codigo", headers=cabecera
    )
    assert respuesta.status_code == 429
    assert respuesta.json()["detail"]["codigo"] == "reenvio_reciente"
    assert respuesta.json()["detail"]["segundos_restantes"] > 0

    reloj["ahora"] += timedelta(seconds=61)
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/reenviar-codigo", headers=cabecera
    )
    assert respuesta.status_code == 200, respuesta.text


def test_no_se_reenvia_codigo_de_turno_confirmado(
    cliente_api, correos, reloj, franjas
):
    cabecera = autorizacion(cliente_api)
    turno_id, codigo, _franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo},
        headers=cabecera,
    )
    assert respuesta.status_code == 200, respuesta.text

    reloj["ahora"] += timedelta(seconds=61)
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/reenviar-codigo", headers=cabecera
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "estado_invalido"


def test_reenvio_de_turno_vencido(
    cliente_api, correos, reloj, sesion, franjas
):
    cabecera = autorizacion(cliente_api)
    turno_id, _codigo, _franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )

    reloj["ahora"] += timedelta(minutes=11)
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/reenviar-codigo", headers=cabecera
    )

    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "plazo_vencido"

    sesion.expire_all()
    turno = repo_turnos.obtener_por_id(sesion, turno_id)
    assert turno.estado == EstadoTurno.vencido


def test_no_se_puede_confirmar_turno_ajeno(
    cliente_api, correos, franjas
):
    cabecera_a = autorizacion(cliente_api)
    turno_id, _codigo, _franja = _crear_pendiente(
        cliente_api, cabecera_a, franjas, correos
    )

    cabecera_b = autorizacion(cliente_api, email="otro@test.com")
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": "123456"},
        headers=cabecera_b,
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["detail"]["codigo"] == "turno_no_encontrado"


def test_no_se_reenvia_codigo_de_turno_ajeno(
    cliente_api, correos, reloj, franjas
):
    cabecera_a = autorizacion(cliente_api)
    turno_id, _codigo, _franja = _crear_pendiente(
        cliente_api, cabecera_a, franjas, correos
    )

    reloj["ahora"] += timedelta(seconds=61)
    cabecera_b = autorizacion(cliente_api, email="otro@test.com")
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/reenviar-codigo", headers=cabecera_b
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["detail"]["codigo"] == "turno_no_encontrado"


def test_confirmar_turno_inexistente(cliente_api):
    cabecera = autorizacion(cliente_api)

    respuesta = cliente_api.post(
        "/turnos/999999/confirmar",
        json={"codigo": "123456"},
        headers=cabecera,
    )

    assert respuesta.status_code == 404
    assert respuesta.json()["detail"]["codigo"] == "turno_no_encontrado"


def test_confirmar_sin_sesion(cliente_api):
    respuesta = cliente_api.post(
        "/turnos/1/confirmar", json={"codigo": "123456"}
    )

    assert respuesta.status_code == 401


def test_codigo_con_formato_invalido(cliente_api, correos, franjas):
    cabecera = autorizacion(cliente_api)
    turno_id, _codigo, _franja = _crear_pendiente(
        cliente_api, cabecera, franjas, correos
    )

    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": "abc"},
        headers=cabecera,
    )

    assert respuesta.status_code == 422
