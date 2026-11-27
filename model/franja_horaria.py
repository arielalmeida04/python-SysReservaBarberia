from __future__ import annotations

from datetime import date, time
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Integer, Time, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from model.base import Base

if TYPE_CHECKING:
    from model.turno import Turno


class FranjaHoraria(Base):
    __tablename__ = "franja_horaria"
    __table_args__ = (
        UniqueConstraint("dia", "hora", name="uq_franja_horaria_dia_hora"),
        CheckConstraint("dia BETWEEN 1 AND 7", name="ck_franja_horaria_dia"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dia: Mapped[int] = mapped_column(Integer, nullable=False)
    hora: Mapped[time] = mapped_column(Time, nullable=False)
    habilitada: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    turnos: Mapped[list[Turno]] = relationship(back_populates="franja_horaria")

    def corresponde_a(self, fecha: date) -> bool:
        return self.dia == fecha.isoweekday()
