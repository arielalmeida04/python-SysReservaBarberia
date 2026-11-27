from datetime import datetime

from model.tipos import ESTADOS_ACTIVOS, EstadoTurno
from model.turno import Turno
from model.usuario import Usuario
from repositories.transacciones import transaccion
from repositories.turnos import TurnoRepository
from utils import tiempo
from utils.errores import ErrorApi


class CancelacionTurnoService:
    def __init__(self, turnos: TurnoRepository):
        self.turnos = turnos

    def solicitar_cancelacion(
        self,
        usuario: Usuario,
        turno_id: int,
        ahora: datetime | None = None,
    ) -> Turno:
        ahora = ahora or tiempo.ahora_utc()

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None or fila[0].usuario_id != usuario.id:
                raise ErrorApi(
                    404, "turno_no_encontrado", "El turno no existe."
                )
            turno, franja = fila

            if turno.estado != EstadoTurno.confirmado:
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "Solo se puede solicitar la cancelación de un turno confirmado.",
                )
            if tiempo.inicio_turno(turno.fecha, franja.hora) <= ahora:
                raise ErrorApi(
                    409,
                    "turno_iniciado",
                    "El turno ya comenzó y no se puede cancelar.",
                )

            if not self.turnos.cambiar_estado_si_actual(
                turno.id,
                EstadoTurno.confirmado,
                EstadoTurno.cancelacion_solicitada,
            ):
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno cambió de estado. Actualizá la información.",
                )
            self.turnos.sesion.refresh(turno)

        return turno

    def cancelar_turno_admin(
        self, turno_id: int, ahora: datetime | None = None
    ) -> Turno:
        ahora = ahora or tiempo.ahora_utc()

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None:
                raise ErrorApi(
                    404, "turno_no_encontrado", "El turno no existe."
                )
            turno, franja = fila

            if tiempo.inicio_turno(turno.fecha, franja.hora) <= ahora:
                raise ErrorApi(
                    409,
                    "turno_iniciado",
                    "El turno ya comenzó y no se puede cancelar.",
                )
            if turno.estado not in ESTADOS_ACTIVOS:
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno no se puede cancelar en su estado actual.",
                )
            if not self.turnos.cancelar_si_activo(turno.id):
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno cambió de estado. Actualizá la información.",
                )
            self.turnos.sesion.refresh(turno)

        return turno

    def rechazar_cancelacion_admin(
        self, turno_id: int, ahora: datetime | None = None
    ) -> Turno:
        ahora = ahora or tiempo.ahora_utc()

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None:
                raise ErrorApi(
                    404, "turno_no_encontrado", "El turno no existe."
                )
            turno, franja = fila

            if tiempo.inicio_turno(turno.fecha, franja.hora) <= ahora:
                raise ErrorApi(
                    409,
                    "turno_iniciado",
                    "El turno ya comenzó y no se puede modificar.",
                )
            if turno.estado != EstadoTurno.cancelacion_solicitada:
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno no tiene una solicitud de cancelación pendiente.",
                )
            if not self.turnos.rechazar_cancelacion_si_corresponde(turno.id):
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno cambió de estado. Actualizá la información.",
                )
            self.turnos.sesion.refresh(turno)

        return turno
