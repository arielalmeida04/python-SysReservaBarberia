from datetime import date

from fastapi import APIRouter, Query

from api.middlewares.protected import protected
from model.esquemas.disponibilidad import DisponibilidadSalida, FranjaDisponible
from dependencies import DisponibilidadServiceDep, UsuarioActualDep
from model.rol import PERMISO_TURNOS_PROPIOS
from utils import tiempo

router = APIRouter(tags=["disponibilidad"])


@router.get("/disponibilidad", response_model=DisponibilidadSalida)
@protected(permiso=PERMISO_TURNOS_PROPIOS)
def consultar_disponibilidad(
    servicio: DisponibilidadServiceDep,
    _usuario: UsuarioActualDep,
    fecha: date = Query(..., description="Fecha local YYYY-MM-DD"),
):
    franjas = servicio.consultar(fecha)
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
