from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import tiempo
from app.db import obtener_sesion
from app.models.usuario import Usuario
from app.schemas.disponibilidad import DisponibilidadSalida, FranjaDisponible
from app.security.dependencias import obtener_usuario_actual
from app.services import disponibilidad

router = APIRouter(tags=["disponibilidad"])


@router.get("/disponibilidad", response_model=DisponibilidadSalida)
def consultar_disponibilidad(
    fecha: date = Query(..., description="Fecha local YYYY-MM-DD"),
    _usuario: Usuario = Depends(obtener_usuario_actual),
    sesion: Session = Depends(obtener_sesion),
):
    franjas = disponibilidad.consultar_disponibilidad(sesion, fecha)
    return DisponibilidadSalida(
        fecha=fecha,
        franjas=[
            FranjaDisponible(
                franja_horaria_id=franja.id,
                hora=tiempo.formatear_hora(franja.hora),
            )
            for franja in franjas
        ],
    )
