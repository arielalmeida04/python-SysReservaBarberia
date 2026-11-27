from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import tiempo
from app.db import obtener_sesion
from app.schemas.admin import (
    AdminTurnoSalida,
    AgendaSalida,
    ClienteSalida,
    FranjaActualizarEntrada,
    FranjaSalida,
)
from app.schemas.turnos import CancelacionSalida, ConfirmacionSalida
from app.security.dependencias import requiere_admin
from app.services import turnos as servicio_turnos

router = APIRouter(
    prefix="/admin",
    tags=["administración"],
    dependencies=[Depends(requiere_admin)],
)


@router.get("/turnos", response_model=AgendaSalida)
def listar_agenda(
    fecha: date = Query(..., description="Fecha local YYYY-MM-DD"),
    sesion: Session = Depends(obtener_sesion),
):
    filas = servicio_turnos.listar_agenda_admin(sesion, fecha)
    return AgendaSalida(
        fecha=fecha,
        turnos=[
            AdminTurnoSalida(
                id=turno.id,
                fecha=turno.fecha,
                hora=tiempo.formatear_hora(franja.hora),
                estado=estado,
                detalle=turno.detalle,
                vence_en=turno.vence_en,
                cliente=ClienteSalida(
                    id=cliente.id,
                    nombre=cliente.nombre,
                    apellido=cliente.apellido,
                    celular=cliente.celular,
                    email=cliente.email,
                ),
            )
            for turno, franja, cliente, estado in filas
        ],
    )


@router.post(
    "/turnos/{turno_id}/cancelar", response_model=CancelacionSalida
)
def cancelar_turno(
    turno_id: int,
    sesion: Session = Depends(obtener_sesion),
):
    turno = servicio_turnos.cancelar_turno_admin(sesion, turno_id)
    return CancelacionSalida(id=turno.id, estado=turno.estado)


@router.post(
    "/turnos/{turno_id}/rechazar-cancelacion",
    response_model=ConfirmacionSalida,
)
def rechazar_cancelacion(
    turno_id: int,
    sesion: Session = Depends(obtener_sesion),
):
    turno = servicio_turnos.rechazar_cancelacion_admin(sesion, turno_id)
    return ConfirmacionSalida(id=turno.id, estado=turno.estado)


def _franja_salida(franja) -> FranjaSalida:
    return FranjaSalida(
        id=franja.id,
        dia=franja.dia,
        hora=tiempo.formatear_hora(franja.hora),
        habilitada=franja.habilitada,
    )


@router.get("/franjas", response_model=list[FranjaSalida])
def listar_franjas(sesion: Session = Depends(obtener_sesion)):
    return [
        _franja_salida(franja)
        for franja in servicio_turnos.listar_franjas_admin(sesion)
    ]


@router.patch("/franjas/{franja_id}", response_model=FranjaSalida)
def actualizar_franja(
    franja_id: int,
    datos: FranjaActualizarEntrada,
    sesion: Session = Depends(obtener_sesion),
):
    franja = servicio_turnos.cambiar_habilitada_franja(
        sesion, franja_id, datos.habilitada
    )
    return _franja_salida(franja)
