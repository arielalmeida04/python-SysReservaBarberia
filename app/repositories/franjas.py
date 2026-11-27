from datetime import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.franja_horaria import FranjaHoraria


def obtener_por_id(
    sesion: Session, franja_id: int, *, bloquear: bool = False
) -> FranjaHoraria | None:
    consulta = select(FranjaHoraria).where(FranjaHoraria.id == franja_id)
    if bloquear:
        consulta = consulta.with_for_update()
    return sesion.scalar(consulta)


def obtener_por_dia_y_hora(
    sesion: Session, dia: int, hora: time
) -> FranjaHoraria | None:
    return sesion.scalar(
        select(FranjaHoraria).where(
            FranjaHoraria.dia == dia, FranjaHoraria.hora == hora
        )
    )


def listar_por_dia(
    sesion: Session, dia: int, *, solo_habilitadas: bool = False
) -> list[FranjaHoraria]:
    consulta = select(FranjaHoraria).where(FranjaHoraria.dia == dia)
    if solo_habilitadas:
        consulta = consulta.where(FranjaHoraria.habilitada.is_(True))
    return list(sesion.scalars(consulta.order_by(FranjaHoraria.hora)))


def listar_todas(sesion: Session) -> list[FranjaHoraria]:
    return list(
        sesion.scalars(
            select(FranjaHoraria).order_by(FranjaHoraria.dia, FranjaHoraria.hora)
        )
    )


def crear(
    sesion: Session, *, dia: int, hora: time, habilitada: bool = True
) -> FranjaHoraria:
    franja = FranjaHoraria(dia=dia, hora=hora, habilitada=habilitada)
    sesion.add(franja)
    sesion.flush()
    return franja


def actualizar_habilitada(
    sesion: Session, franja: FranjaHoraria, habilitada: bool
) -> FranjaHoraria:
    franja.habilitada = habilitada
    sesion.flush()
    return franja
