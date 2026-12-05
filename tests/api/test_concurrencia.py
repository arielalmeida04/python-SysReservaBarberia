from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from tests.comunes import (
    cabecera,
    dia_y_franja_libre,
    login,
    registrar,
    tipo_corte_inicial,
)


def _token_y_cabecera(entorno_api, email: str) -> tuple[str, dict[str, str]]:
    registrar(entorno_api.cliente, email)
    token = login(entorno_api.cliente, email)
    return token, cabecera(token)


def _reservar_en_paralelo(entorno_api, peticiones):
    barrera = Barrier(len(peticiones))

    def ejecutar(peticion):
        barrera.wait(timeout=10)
        return entorno_api.cliente.post(
            "/turnos",
            json=peticion["json"],
            headers=peticion["headers"],
        )

    with ThreadPoolExecutor(max_workers=len(peticiones)) as ejecutor:
        return list(ejecutor.map(ejecutar, peticiones))


def test_dos_clientes_no_obtienen_el_mismo_horario(entorno_api):
    token_uno, cabecera_uno = _token_y_cabecera(
        entorno_api, "concurrente-uno@ejemplo.com"
    )
    _, cabecera_dos = _token_y_cabecera(
        entorno_api, "concurrente-dos@ejemplo.com"
    )
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token_uno)
    tipo_corte_id = tipo_corte_inicial(entorno_api.cliente, token_uno)

    respuestas = _reservar_en_paralelo(
        entorno_api,
        [
            {
                "headers": cabecera_uno,
                "json": {
                    "fecha": fecha,
                    "franja_horaria_id": franja_id,
                    "tipo_corte_id": tipo_corte_id,
                },
            },
            {
                "headers": cabecera_dos,
                "json": {
                    "fecha": fecha,
                    "franja_horaria_id": franja_id,
                    "tipo_corte_id": tipo_corte_id,
                },
            },
        ],
    )

    assert sorted(respuesta.status_code for respuesta in respuestas) == [201, 409]
    rechazada = next(
        respuesta for respuesta in respuestas if respuesta.status_code == 409
    )
    assert rechazada.json()["detail"]["codigo"] == "horario_ocupado"


def test_mismo_cliente_solo_obtiene_un_turno_en_paralelo(entorno_api):
    token, cabecera_cliente = _token_y_cabecera(
        entorno_api, "concurrente-mismo@ejemplo.com"
    )
    fecha, _ = dia_y_franja_libre(entorno_api.cliente, token)
    tipo_corte_id = tipo_corte_inicial(entorno_api.cliente, token)

    def disponibles() -> list[int]:
        return [
            franja["franja_horaria_id"]
            for franja in entorno_api.cliente.get(
                "/disponibilidad",
                params={"fecha": fecha},
                headers=cabecera_cliente,
            ).json()["franjas"]
        ]

    # El límite es 2 turnos activos: dejamos uno tomado y disputamos dos cupos.
    libres = disponibles()
    assert len(libres) >= 3
    previa = entorno_api.cliente.post(
        "/turnos",
        json={
            "fecha": fecha,
            "franja_horaria_id": libres[0],
            "tipo_corte_id": tipo_corte_id,
        },
        headers=cabecera_cliente,
    )
    assert previa.status_code == 201

    franjas = disponibles()[:2]
    assert len(franjas) == 2
    respuestas = _reservar_en_paralelo(
        entorno_api,
        [
            {
                "headers": cabecera_cliente,
                "json": {
                    "fecha": fecha,
                    "franja_horaria_id": franja_id,
                    "tipo_corte_id": tipo_corte_id,
                },
            }
            for franja_id in franjas
        ],
    )

    assert sorted(respuesta.status_code for respuesta in respuestas) == [201, 409]
    rechazada = next(
        respuesta for respuesta in respuestas if respuesta.status_code == 409
    )
    assert rechazada.json()["detail"]["codigo"] == "limite_turnos"
