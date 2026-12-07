from datetime import date, datetime

from model.franja_horaria import FranjaHoraria
from model.tipos import EstadoTurno
from model.turno import Turno
from model.usuario import Usuario
from model.cliente import Cliente
from services.cancelacion_turnos import CancelacionTurnoService
from services.consulta_turnos import ConsultaTurnosService
from services.reservas import ReservaService
from services.verificacion_turnos import VerificacionTurnoService


class TurnoService:
    """Punto de entrada para las operaciones de turnos usadas por la API."""

    def __init__(
        self,
        reservas: ReservaService,
        verificacion: VerificacionTurnoService,
        cancelacion: CancelacionTurnoService,
        consulta: ConsultaTurnosService,
    ):
        self.reservas = reservas
        self.verificacion = verificacion
        self.cancelacion = cancelacion
        self.consulta = consulta

    def crear_turno(
        self,
        usuario: Usuario,
        *,
        fecha: date,
        franja_horaria_id: int,
        tipo_corte_id: int,
        detalle: str | None = None,
        ahora: datetime | None = None,
    ) -> tuple[Turno, bool]:
        return self.reservas.crear_turno(
            usuario,
            fecha=fecha,
            franja_horaria_id=franja_horaria_id,
            tipo_corte_id=tipo_corte_id,
            detalle=detalle,
            ahora=ahora,
        )

    def crear_turno_presencial(
        self, actor: Usuario, *, usuario_id: int, fecha: date,
        franja_horaria_id: int, tipo_corte_id: int,
        detalle: str | None = None,
    ) -> Turno:
        return self.reservas.crear_turno_presencial(
            actor, usuario_id=usuario_id, fecha=fecha,
            franja_horaria_id=franja_horaria_id,
            tipo_corte_id=tipo_corte_id, detalle=detalle,
        )

    def confirmar_turno(
        self,
        usuario: Usuario,
        turno_id: int,
        codigo: str,
        ahora: datetime | None = None,
    ) -> Turno:
        return self.verificacion.confirmar_turno(usuario, turno_id, codigo, ahora)

    def reenviar_codigo(
        self,
        usuario: Usuario,
        turno_id: int,
        ahora: datetime | None = None,
    ) -> tuple[Turno, bool]:
        return self.verificacion.reenviar_codigo(usuario, turno_id, ahora)

    def solicitar_cancelacion(
        self,
        usuario: Usuario,
        turno_id: int,
        ahora: datetime | None = None,
    ) -> Turno:
        return self.cancelacion.solicitar_cancelacion(usuario, turno_id, ahora)

    def listar_mis_turnos(
        self,
        usuario: Usuario,
        ahora: datetime | None = None,
    ) -> tuple[
        list[tuple[Turno, FranjaHoraria, EstadoTurno]],
        list[tuple[Turno, FranjaHoraria, EstadoTurno]],
    ]:
        return self.consulta.listar_mis_turnos(usuario, ahora)

    def listar_agenda_admin(
        self, fecha: date, ahora: datetime | None = None
    ) -> list[tuple[Turno, FranjaHoraria, Usuario | Cliente, EstadoTurno]]:
        return self.consulta.listar_agenda_admin(fecha, ahora)

    def cancelar_turno_admin(
        self, turno_id: int, ahora: datetime | None = None
    ) -> Turno:
        return self.cancelacion.cancelar_turno_admin(turno_id, ahora)

    def rechazar_cancelacion_admin(
        self, turno_id: int, ahora: datetime | None = None
    ) -> Turno:
        return self.cancelacion.rechazar_cancelacion_admin(turno_id, ahora)
