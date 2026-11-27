from datetime import date, datetime

from model.franja_horaria import FranjaHoraria
from model.tipos import EstadoTurno
from model.turno import Turno
from repositories.franjas import FranjaRepository
from repositories.turnos import TurnoRepository
from utils import tiempo
from utils.errores import ErrorApi


class DisponibilidadService:
    def __init__(
        self, franjas: FranjaRepository, turnos: TurnoRepository
    ):
        self.franjas = franjas
        self.turnos = turnos

    def _ocupa_horario(self, turno: Turno, ahora: datetime) -> bool:
        if turno.estado == EstadoTurno.pendiente:
            return turno.vence_en > ahora
        return turno.estado in (
            EstadoTurno.confirmado,
            EstadoTurno.cancelacion_solicitada,
        )

    def consultar(
        self, fecha: date, ahora: datetime | None = None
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

        franjas = self.franjas.listar_por_dia(
            fecha.isoweekday(), solo_habilitadas=True
        )
        ocupadas = {
            turno.franja_horaria_id
            for turno, _franja in self.turnos.listar_ocupados_de_fecha(fecha)
            if self._ocupa_horario(turno, ahora)
        }

        return [
            franja
            for franja in franjas
            if tiempo.inicio_turno(fecha, franja.hora) > ahora
            and franja.id not in ocupadas
        ]
