import re
from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from model.tipos import EstadoTurno
from services.consulta_turnos import ConsultaTurnosService
from services.disponibilidad import DisponibilidadService
from services.turnos import TurnoService
from utils.codigos import generar_codigo, hashear_codigo, verificar_codigo
from utils.errores import ErrorApi


def test_fachada_turnos_delega_los_ocho_metodos():
    reservas = Mock()
    verificacion = Mock()
    cancelacion = Mock()
    consulta = Mock()
    fachada = TurnoService(reservas, verificacion, cancelacion, consulta)

    usuario = SimpleNamespace(id=1)
    fecha = date(2026, 12, 1)
    ahora = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    marca = object()

    reservas.crear_turno.return_value = marca
    assert (
        fachada.crear_turno(
            usuario,
            fecha=fecha,
            franja_horaria_id=7,
            tipo_corte_id=3,
            detalle="Corte",
            ahora=ahora,
        )
        is marca
    )
    reservas.crear_turno.assert_called_once_with(
        usuario,
        fecha=fecha,
        franja_horaria_id=7,
        tipo_corte_id=3,
        detalle="Corte",
        ahora=ahora,
    )

    verificacion.confirmar_turno.return_value = marca
    assert fachada.confirmar_turno(usuario, 10, "123456", ahora) is marca
    verificacion.confirmar_turno.assert_called_once_with(usuario, 10, "123456", ahora)

    verificacion.reenviar_codigo.return_value = marca
    assert fachada.reenviar_codigo(usuario, 10, ahora) is marca
    verificacion.reenviar_codigo.assert_called_once_with(usuario, 10, ahora)

    cancelacion.solicitar_cancelacion.return_value = marca
    assert fachada.solicitar_cancelacion(usuario, 10, ahora) is marca
    cancelacion.solicitar_cancelacion.assert_called_once_with(usuario, 10, ahora)

    consulta.listar_mis_turnos.return_value = marca
    assert fachada.listar_mis_turnos(usuario, ahora) is marca
    consulta.listar_mis_turnos.assert_called_once_with(usuario, ahora)

    consulta.listar_agenda_admin.return_value = marca
    assert fachada.listar_agenda_admin(fecha, ahora) is marca
    consulta.listar_agenda_admin.assert_called_once_with(fecha, ahora)

    cancelacion.cancelar_turno_admin.return_value = marca
    assert fachada.cancelar_turno_admin(10, ahora) is marca
    cancelacion.cancelar_turno_admin.assert_called_once_with(10, ahora)

    cancelacion.rechazar_cancelacion_admin.return_value = marca
    assert fachada.rechazar_cancelacion_admin(10, ahora) is marca
    cancelacion.rechazar_cancelacion_admin.assert_called_once_with(10, ahora)


def test_codigos_son_de_seis_digitos_y_la_huella_no_es_el_codigo():
    codigos = [generar_codigo() for _ in range(50)]
    assert all(re.fullmatch(r"\d{6}", codigo) for codigo in codigos)
    assert len(set(codigos)) > 1

    codigo = codigos[0]
    huella = hashear_codigo(codigo)
    assert huella != codigo
    assert huella == hashear_codigo(codigo)
    assert verificar_codigo(codigo, huella)
    assert not verificar_codigo("000000" if codigo != "000000" else "111111", huella)
    assert not verificar_codigo(codigo, None)


def test_estado_visible_muestra_vencido_sin_tocar_la_fila():
    servicio = ConsultaTurnosService(Mock())
    ahora = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
    turno = SimpleNamespace(
        estado=EstadoTurno.pendiente, vence_en=ahora - timedelta(seconds=1)
    )
    assert servicio._estado_visible(turno, ahora) == EstadoTurno.vencido
    assert turno.estado == EstadoTurno.pendiente

    turno.vence_en = ahora + timedelta(seconds=1)
    assert servicio._estado_visible(turno, ahora) == EstadoTurno.pendiente

    turno.estado = EstadoTurno.confirmado
    turno.vence_en = ahora - timedelta(days=1)
    assert servicio._estado_visible(turno, ahora) == EstadoTurno.confirmado


def test_disponibilidad_valida_el_rango_de_fechas():
    servicio = DisponibilidadService(Mock(), Mock())
    ahora = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)  # martes local

    for fecha in (date(2026, 11, 30), date(2027, 1, 1)):
        with pytest.raises(ErrorApi) as informacion:
            servicio.consultar(fecha, ahora)
        error = informacion.value
        assert error.status_code == 400
        assert error.detail["codigo"] == "fecha_fuera_de_rango"


def test_disponibilidad_descarta_domingos_y_lunes_sin_consultar_repos():
    franjas = Mock()
    turnos = Mock()
    servicio = DisponibilidadService(franjas, turnos)
    ahora = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)

    assert servicio.consultar(date(2026, 12, 6), ahora) == []  # domingo
    assert servicio.consultar(date(2026, 12, 7), ahora) == []  # lunes
    franjas.listar_por_dia.assert_not_called()
    turnos.listar_ocupados_de_fecha.assert_not_called()


def test_disponibilidad_excluye_ocupadas_vencidas_e_iniciadas():
    ahora = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)  # 09:00 local
    fecha = date(2026, 12, 1)
    franja = SimpleNamespace(id=1, hora=time(10, 0), habilitada=True)
    turno = SimpleNamespace(
        franja_horaria_id=1,
        estado=EstadoTurno.confirmado,
        vence_en=ahora + timedelta(minutes=10),
    )

    franjas = Mock()
    franjas.listar_por_dia.return_value = [franja]
    turnos = Mock()
    turnos.listar_ocupados_de_fecha.return_value = [(turno, franja)]
    servicio = DisponibilidadService(franjas, turnos)

    assert servicio.consultar(fecha, ahora) == []
    franjas.listar_por_dia.assert_called_once_with(2, solo_habilitadas=True)

    turno.estado = EstadoTurno.cancelado
    assert servicio.consultar(fecha, ahora) == [franja]

    turno.estado = EstadoTurno.pendiente
    turno.vence_en = ahora - timedelta(seconds=1)
    assert servicio.consultar(fecha, ahora) == [franja]

    turno.vence_en = ahora + timedelta(seconds=1)
    assert servicio.consultar(fecha, ahora) == []

    turno.estado = EstadoTurno.cancelacion_solicitada
    tarde = datetime(2026, 12, 1, 14, tzinfo=timezone.utc)  # 11:00 local
    assert servicio.consultar(fecha, tarde) == []
