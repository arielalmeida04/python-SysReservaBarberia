from datetime import date, datetime

from sqlalchemy.orm import Session

from app import tiempo
from app.errores import ErrorApi
from app.models.franja_horaria import FranjaHoraria
from app.models.tipos import EstadoTurno
from app.repositories import franjas as repo_franjas
from app.repositories import turnos as repo_turnos


def _ocupa_horario(turno, ahora: datetime) -> bool:
    if turno.estado == EstadoTurno.pendiente:
        return turno.vence_en > ahora
    return True


def consultar_disponibilidad(
    sesion: Session, fecha: date, ahora: datetime | None = None
) -> list[FranjaHoraria]:
    ahora = ahora or tiempo.ahora_utc()
    hoy, limite = tiempo.rango_fechas_permitidas(ahora)
    if fecha < hoy or fecha > limite:
        raise ErrorApi(
            400,
            "fecha_fuera_de_rango",
            f"La fecha debe estar entre {hoy.isoformat()} y {limite.isoformat()}.",
        )

    if fecha.isoweekday() not in tiempo.DIAS_ATENCION:
        return []

    franjas = repo_franjas.listar_por_dia(
        sesion, fecha.isoweekday(), solo_habilitadas=True
    )
    ocupadas = {
        turno.franja_horaria_id
        for turno, _franja in repo_turnos.listar_ocupados_de_fecha(sesion, fecha)
        if _ocupa_horario(turno, ahora)
    }

    return [
        franja
        for franja in franjas
        if tiempo.inicio_turno(fecha, franja.hora) > ahora
        and franja.id not in ocupadas
    ]
