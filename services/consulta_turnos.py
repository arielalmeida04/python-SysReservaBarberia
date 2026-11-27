from datetime import date, datetime

from model.franja_horaria import FranjaHoraria
from model.tipos import EstadoTurno
from model.turno import Turno
from model.usuario import Usuario
from repositories.turnos import TurnoRepository
from utils import tiempo


class ConsultaTurnosService:
    def __init__(self, turnos: TurnoRepository):
        self.turnos = turnos

    def listar_mis_turnos(
        self,
        usuario: Usuario,
        ahora: datetime | None = None,
    ) -> tuple[
        list[tuple[Turno, FranjaHoraria, EstadoTurno]],
        list[tuple[Turno, FranjaHoraria, EstadoTurno]],
    ]:
        ahora = ahora or tiempo.ahora_utc()
        filas = self.turnos.listar_de_usuario(usuario.id)

        proximos: list[
            tuple[datetime, tuple[Turno, FranjaHoraria, EstadoTurno]]
        ] = []
        historial: list[
            tuple[datetime, tuple[Turno, FranjaHoraria, EstadoTurno]]
        ] = []

        for turno, franja in filas:
            inicio = turno.inicio(franja)
            elemento = (turno, franja, turno.estado_visible(ahora))
            if inicio > ahora:
                proximos.append((inicio, elemento))
            else:
                historial.append((inicio, elemento))

        proximos.sort(key=lambda par: par[0])
        historial.sort(key=lambda par: par[0], reverse=True)

        return [elemento for _, elemento in proximos], [
            elemento for _, elemento in historial
        ]

    def listar_agenda_admin(
        self, fecha: date, ahora: datetime | None = None
    ) -> list[tuple[Turno, FranjaHoraria, Usuario, EstadoTurno]]:
        ahora = ahora or tiempo.ahora_utc()
        return [
            (turno, franja, usuario, turno.estado_visible(ahora))
            for turno, franja, usuario in self.turnos.listar_de_fecha(fecha)
        ]
