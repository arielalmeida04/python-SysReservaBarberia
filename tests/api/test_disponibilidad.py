import re
from datetime import timedelta

from tests.comunes import cabecera, login, registrar
from utils import tiempo


def _headers(entorno_api):
    registrar(entorno_api.cliente, "disponibilidad@ejemplo.com")
    return cabecera(login(entorno_api.cliente, "disponibilidad@ejemplo.com"))


def test_disponibilidad_requiere_sesion(entorno_api):
    fecha = tiempo.fecha_local(tiempo.ahora_utc()).isoformat()
    respuesta = entorno_api.cliente.get(
        "/disponibilidad", params={"fecha": fecha}
    )
    assert respuesta.status_code == 401


def test_disponibilidad_devuelve_horarios_con_formato_hh_mm(entorno_api):
    headers = _headers(entorno_api)
    hoy = tiempo.fecha_local(tiempo.ahora_utc())
    for desplazamiento in range(1, 8):
        fecha = hoy + timedelta(days=desplazamiento)
        if fecha.isoweekday() not in tiempo.DIAS_ATENCION:
            continue
        respuesta = entorno_api.cliente.get(
            "/disponibilidad", params={"fecha": fecha.isoformat()}, headers=headers
        )
        assert respuesta.status_code == 200
        assert respuesta.json()["fecha"] == fecha.isoformat()
        franjas = respuesta.json()["franjas"]
        assert franjas
        assert all(re.fullmatch(r"\d{2}:\d{2}", f["hora"]) for f in franjas)
        assert all(f["franja_horaria_id"] > 0 for f in franjas)
        return
    raise AssertionError("No se encontró un día hábil en la ventana de prueba.")


def test_disponibilidad_vacia_en_domingo_y_lunes(entorno_api):
    headers = _headers(entorno_api)
    hoy = tiempo.fecha_local(tiempo.ahora_utc())
    for weekday in (6, 0):  # domingo y lunes de Python
        fecha = hoy + timedelta(days=(weekday - hoy.weekday()) % 7 or 7)
        respuesta = entorno_api.cliente.get(
            "/disponibilidad", params={"fecha": fecha.isoformat()}, headers=headers
        )
        assert respuesta.status_code == 200, respuesta.text
        assert respuesta.json()["franjas"] == []


def test_disponibilidad_rechaza_fuera_de_rango(entorno_api):
    headers = _headers(entorno_api)
    hoy = tiempo.fecha_local(tiempo.ahora_utc())

    for fecha in (hoy - timedelta(days=1), hoy + timedelta(days=31)):
        respuesta = entorno_api.cliente.get(
            "/disponibilidad", params={"fecha": fecha.isoformat()}, headers=headers
        )
        assert respuesta.status_code == 400
        assert respuesta.json()["detail"]["codigo"] == "fecha_fuera_de_rango"
