from datetime import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from model.franja_horaria import FranjaHoraria


class FranjaRepository:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def obtener_por_id(
        self, franja_id: int, *, bloquear: bool = False
    ) -> FranjaHoraria | None:
        consulta = select(FranjaHoraria).where(
            FranjaHoraria.id == franja_id
        )
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta)

    def obtener_por_dia_y_hora(
        self, dia: int, hora: time
    ) -> FranjaHoraria | None:
        return self.sesion.scalar(
            select(FranjaHoraria).where(
                FranjaHoraria.dia == dia, FranjaHoraria.hora == hora
            )
        )

    def listar_por_dia(
        self, dia: int, *, solo_habilitadas: bool = False
    ) -> list[FranjaHoraria]:
        consulta = select(FranjaHoraria).where(FranjaHoraria.dia == dia)
        if solo_habilitadas:
            consulta = consulta.where(FranjaHoraria.habilitada.is_(True))
        return list(
            self.sesion.scalars(consulta.order_by(FranjaHoraria.hora))
        )

    def listar_todas(self) -> list[FranjaHoraria]:
        return list(
            self.sesion.scalars(
                select(FranjaHoraria).order_by(
                    FranjaHoraria.dia, FranjaHoraria.hora
                )
            )
        )

    def crear(
        self, *, dia: int, hora: time, habilitada: bool = True
    ) -> FranjaHoraria:
        franja = FranjaHoraria(dia=dia, hora=hora, habilitada=habilitada)
        self.sesion.add(franja)
        self.sesion.flush()
        return franja

    def actualizar_habilitada(
        self, franja: FranjaHoraria, habilitada: bool
    ) -> FranjaHoraria:
        franja.habilitada = habilitada
        self.sesion.flush()
        return franja
