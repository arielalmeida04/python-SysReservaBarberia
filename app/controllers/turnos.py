from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import tiempo
from app.db import obtener_sesion
from app.models.franja_horaria import FranjaHoraria
from app.models.tipos import EstadoTurno
from app.models.turno import Turno
from app.models.usuario import Usuario
from app.schemas.turnos import (
    CancelacionSalida,
    ConfirmacionSalida,
    ConfirmarEntrada,
    MisTurnosSalida,
    ReenvioSalida,
    TurnoCreadoSalida,
    TurnoCrearEntrada,
    TurnoSalida,
)
from app.security.dependencias import obtener_usuario_actual
from app.services import turnos as servicio_turnos

router = APIRouter(tags=["turnos"])


def _turno_salida(
    turno: Turno, franja: FranjaHoraria, estado: EstadoTurno
) -> TurnoSalida:
    return TurnoSalida(
        id=turno.id,
        fecha=turno.fecha,
        hora=tiempo.formatear_hora(franja.hora),
        estado=estado,
        detalle=turno.detalle,
        vence_en=turno.vence_en,
    )


@router.get("/mis-turnos", response_model=MisTurnosSalida)
def listar_mis_turnos(
    usuario: Usuario = Depends(obtener_usuario_actual),
    sesion: Session = Depends(obtener_sesion),
):
    proximos, historial = servicio_turnos.listar_mis_turnos(sesion, usuario)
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
def crear_turno(
    datos: TurnoCrearEntrada,
    usuario: Usuario = Depends(obtener_usuario_actual),
    sesion: Session = Depends(obtener_sesion),
):
    turno, correo_enviado = servicio_turnos.crear_turno(
        sesion,
        usuario,
        fecha=datos.fecha,
        franja_horaria_id=datos.franja_horaria_id,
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
def confirmar_turno(
    turno_id: int,
    datos: ConfirmarEntrada,
    usuario: Usuario = Depends(obtener_usuario_actual),
    sesion: Session = Depends(obtener_sesion),
):
    turno = servicio_turnos.confirmar_turno(
        sesion, usuario, turno_id, datos.codigo
    )
    return ConfirmacionSalida(id=turno.id, estado=turno.estado)


@router.post(
    "/turnos/{turno_id}/reenviar-codigo", response_model=ReenvioSalida
)
def reenviar_codigo(
    turno_id: int,
    usuario: Usuario = Depends(obtener_usuario_actual),
    sesion: Session = Depends(obtener_sesion),
):
    turno, correo_enviado = servicio_turnos.reenviar_codigo(
        sesion, usuario, turno_id
    )
    return ReenvioSalida(
        correo_enviado=correo_enviado,
        vence_en=turno.vence_en,
    )


@router.post(
    "/turnos/{turno_id}/solicitar-cancelacion",
    response_model=CancelacionSalida,
)
def solicitar_cancelacion(
    turno_id: int,
    usuario: Usuario = Depends(obtener_usuario_actual),
    sesion: Session = Depends(obtener_sesion),
):
    turno = servicio_turnos.solicitar_cancelacion(sesion, usuario, turno_id)
    return CancelacionSalida(id=turno.id, estado=turno.estado)
