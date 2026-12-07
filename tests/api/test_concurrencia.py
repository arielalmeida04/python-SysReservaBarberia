from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from datetime import datetime, timezone
from secrets import token_hex

from sqlalchemy import select, func
from model.cliente import Cliente
from model.turno import Turno
from utils import tiempo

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


def _publicas_paralelas(entorno_api, peticiones):
    barrera = Barrier(len(peticiones))

    def ejecutar(peticion):
        barrera.wait(timeout=10)
        return entorno_api.cliente.post("/publico/reservas", **peticion)

    with ThreadPoolExecutor(max_workers=len(peticiones)) as ejecutor:
        return list(ejecutor.map(ejecutar, peticiones))


def _datos_concurrentes(entorno_api, monkeypatch):
    from tests.api.test_reservas_publicas import datos_publicos
    monkeypatch.setattr(tiempo, "ahora_utc", lambda: datetime(2030, 6, 4, 12, tzinfo=timezone.utc))
    return datos_publicos(entorno_api.cliente)


def test_publicos_dos_correos_compiten_por_un_horario(entorno_api, monkeypatch):
    datos = _datos_concurrentes(entorno_api, monkeypatch)
    resultados = _publicas_paralelas(entorno_api, [
        {"json": {**datos, "email": email}, "headers": {"X-Reserva-Token": token_hex(32)}}
        for email in ("primero@example.com", "segundo@example.com")
    ])
    assert sorted(r.status_code for r in resultados) == [201, 409]
    assert next(r for r in resultados if r.status_code == 409).json()["detail"]["codigo"] == "horario_ocupado"
    assert len(entorno_api.correos) == 1


def test_publico_mismo_correo_concurrente_se_deduplica_y_respeta_cupo(entorno_api, monkeypatch):
    from tests.api.test_reservas_publicas import datos_publicos
    datos = _datos_concurrentes(entorno_api, monkeypatch)
    otro = datos_publicos(entorno_api.cliente, indice=1)
    resultados = _publicas_paralelas(entorno_api, [
        {"json": cuerpo, "headers": {"X-Reserva-Token": token_hex(32)}}
        for cuerpo in (datos, {**otro, "email": datos["email"].upper()})
    ])
    assert [r.status_code for r in resultados] == [201, 201]
    with entorno_api.fabrica_sesion() as sesion:
        assert sesion.scalar(select(func.count()).select_from(Cliente).where(Cliente.email == datos["email"])) == 1
        assert len(set(sesion.scalars(select(Turno.cliente_id)))) == 1
    tercero = datos_publicos(entorno_api.cliente)
    respuesta = entorno_api.cliente.post("/publico/reservas", json=tercero, headers={"X-Reserva-Token": token_hex(32)})
    assert respuesta.status_code == 409 and respuesta.json()["detail"]["codigo"] == "limite_turnos"


def test_publico_reintentos_concurrentes_crean_y_envian_una_vez(entorno_api, monkeypatch):
    datos = _datos_concurrentes(entorno_api, monkeypatch)
    peticion = {"json": datos, "headers": {"X-Reserva-Token": token_hex(32)}}
    resultados = _publicas_paralelas(entorno_api, [peticion, peticion])
    assert [r.status_code for r in resultados] == [201, 201]
    assert len({r.json()["id"] for r in resultados}) == 1
    assert len(entorno_api.correos) == 1


def test_publico_con_un_turno_solo_admite_un_alta_adicional_concurrente(entorno_api, monkeypatch):
    from tests.api.test_reservas_publicas import datos_publicos
    datos = _datos_concurrentes(entorno_api, monkeypatch)
    assert entorno_api.cliente.post("/publico/reservas", json=datos, headers={"X-Reserva-Token": token_hex(32)}).status_code == 201
    resultados = _publicas_paralelas(entorno_api, [
        {"json": datos_publicos(entorno_api.cliente, indice=i), "headers": {"X-Reserva-Token": token_hex(32)}}
        for i in range(2)
    ])
    assert sorted(r.status_code for r in resultados) == [201, 409]
    assert next(r for r in resultados if r.status_code == 409).json()["detail"]["codigo"] == "limite_turnos"


def test_confirmacion_relee_codigo_despues_de_reenvio_concurrente(entorno_api, monkeypatch):
    from datetime import timedelta
    from tests.api.test_reservas_publicas import crear_publica
    from services.reservas_publicas import ReservasPublicasService
    datos = _datos_concurrentes(entorno_api, monkeypatch)
    _, headers = crear_publica(entorno_api, datos)
    codigo = entorno_api.correos[-1]["codigo"]
    nuevo = "654321" if codigo != "654321" else "123456"
    ahora = tiempo.ahora_utc() + timedelta(seconds=61)
    monkeypatch.setattr(tiempo, "ahora_utc", lambda: ahora)
    monkeypatch.setattr("services.verificacion_turnos.generar_codigo", lambda: nuevo)
    cargado, continuar = Event(), Event()
    obtener = ReservasPublicasService._obtener
    confirmar = ReservasPublicasService.confirmar

    def marcar_confirmacion(self, *args, **kwargs):
        self._prueba_confirmando = True
        return confirmar(self, *args, **kwargs)

    def pausar_lectura(self, huella):
        fila = obtener(self, huella)
        if getattr(self, "_prueba_confirmando", False):
            cargado.set()
            assert continuar.wait(timeout=10)
        return fila

    monkeypatch.setattr(ReservasPublicasService, "_obtener", pausar_lectura)
    monkeypatch.setattr(ReservasPublicasService, "confirmar", marcar_confirmacion)
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="confirmacion") as ejecutor:
        pendiente = ejecutor.submit(entorno_api.cliente.post, "/publico/reservas/confirmar", headers=headers, json={"codigo": codigo})
        try:
            assert cargado.wait(timeout=10)
            reenvio = entorno_api.cliente.post("/publico/reservas/reenviar-codigo", headers=headers)
            assert reenvio.status_code == 200
        finally:
            continuar.set()
        resultado = pendiente.result(timeout=15)
    assert resultado.status_code == 400
    assert resultado.json()["detail"]["codigo"] == "codigo_invalido"
    assert entorno_api.cliente.get("/publico/reservas/actual", headers=headers).json()["estado"] == "pendiente"
