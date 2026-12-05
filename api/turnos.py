from fastapi import APIRouter

from api.middlewares.protected import protected
from model.esquemas.turnos import (
    CancelacionSalida,
    ConfirmacionSalida,
    ConfirmarEntrada,
    MisTurnosSalida,
    ReenvioSalida,
    TurnoCreadoSalida,
    TurnoCrearEntrada,
    TurnoSalida,
)
from dependencies import TurnoServiceDep, UsuarioActualDep
from model.franja_horaria import FranjaHoraria
from model.rol import PERMISO_TURNOS_PROPIOS
from model.tipos import EstadoTurno
from model.turno import Turno
from utils import tiempo

router = APIRouter(tags=["turnos"])


def _turno_salida(
    turno: Turno, franja: FranjaHoraria, estado: EstadoTurno
) -> TurnoSalida:
    return TurnoSalida(
        id=turno.id,
        fecha=turno.fecha,
        hora=tiempo.formatear_hora(franja.hora),
        estado=estado,
        tipo_corte_id=turno.tipo_corte_id,
        detalle=turno.detalle,
        vence_en=turno.vence_en,
    )


@router.get("/mis-turnos", response_model=MisTurnosSalida)
@protected(permiso=PERMISO_TURNOS_PROPIOS)
def listar_mis_turnos(
    servicio: TurnoServiceDep,
    usuario: UsuarioActualDep,
):
    proximos, historial = servicio.listar_mis_turnos(usuario)
    return MisTurnosSalida(
        proximos=[
            _turno_salida(turno, franja, estado)
            for turno, franja, estado in proximos
        ],
        historial=[
            _turno_salida(turno, franja, estado)
            for turno, franja, estado in historial
        ],
    )


@router.post("/turnos", response_model=TurnoCreadoSalida, status_code=201)
@protected(permiso=PERMISO_TURNOS_PROPIOS)
def crear_turno(
    datos: TurnoCrearEntrada,
    servicio: TurnoServiceDep,
    usuario: UsuarioActualDep,
):
    turno, correo_enviado = servicio.crear_turno(
        usuario,
        fecha=datos.fecha,
        franja_horaria_id=datos.franja_horaria_id,
        tipo_corte_id=datos.tipo_corte_id,
        detalle=datos.detalle,
    )
    return TurnoCreadoSalida(
        id=turno.id,
        estado=turno.estado,
        vence_en=turno.vence_en,
        correo_enviado=correo_enviado,
    )


@router.post(
    "/turnos/{turno_id}/confirmar", response_model=ConfirmacionSalida
)
@protected(permiso=PERMISO_TURNOS_PROPIOS)
def confirmar_turno(
    turno_id: int,
    datos: ConfirmarEntrada,
    servicio: TurnoServiceDep,
    usuario: UsuarioActualDep,
):
    turno = servicio.confirmar_turno(usuario, turno_id, datos.codigo)
    return ConfirmacionSalida(id=turno.id, estado=turno.estado)


@router.post(
    "/turnos/{turno_id}/reenviar-codigo", response_model=ReenvioSalida
)
@protected(permiso=PERMISO_TURNOS_PROPIOS)
def reenviar_codigo(
    turno_id: int,
    servicio: TurnoServiceDep,
    usuario: UsuarioActualDep,
):
    turno, correo_enviado = servicio.reenviar_codigo(usuario, turno_id)
    return ReenvioSalida(
        correo_enviado=correo_enviado,
        vence_en=turno.vence_en,
    )


@router.post(
    "/turnos/{turno_id}/solicitar-cancelacion",
    response_model=CancelacionSalida,
)
@protected(permiso=PERMISO_TURNOS_PROPIOS)
def solicitar_cancelacion(
    turno_id: int,
    servicio: TurnoServiceDep,
    usuario: UsuarioActualDep,
):
    turno = servicio.solicitar_cancelacion(usuario, turno_id)
    return CancelacionSalida(id=turno.id, estado=turno.estado)
