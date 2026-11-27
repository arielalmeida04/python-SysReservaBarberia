from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from model.base import Base
from model.tipos import EstadoTurno, FechaHoraUTC
from utils import tiempo

if TYPE_CHECKING:
    from model.franja_horaria import FranjaHoraria

CONDICION_ACTIVOS = "estado IN ('pendiente', 'confirmado', 'cancelacion_solicitada')"


class Turno(Base):
    __tablename__ = "turno"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('pendiente', 'confirmado', 'cancelacion_solicitada', "
            "'cancelado', 'vencido')",
            name="ck_turno_estado",
        ),
        CheckConstraint("intentos_codigo >= 0", name="ck_turno_intentos"),
        Index("ix_turno_fecha", "fecha"),
        Index("ix_turno_usuario_estado", "usuario_id", "estado"),
        Index(
            "uq_turno_fecha_franja_activo",
            "fecha",
            "franja_horaria_id",
            unique=True,
            sqlite_where=text(CONDICION_ACTIVOS),
            postgresql_where=text(CONDICION_ACTIVOS),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="RESTRICT"), nullable=False
    )
    franja_horaria_id: Mapped[int] = mapped_column(
        ForeignKey("franja_horaria.id", ondelete="RESTRICT"), nullable=False
    )
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    estado: Mapped[EstadoTurno] = mapped_column(
        SAEnum(
            EstadoTurno,
            native_enum=False,
            length=30,
            create_constraint=False,
            validate_strings=True,
        ),
        nullable=False,
        default=EstadoTurno.pendiente,
    )
    codigo_verificacion_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    intentos_codigo: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    ultimo_envio_codigo_en: Mapped[datetime | None] = mapped_column(
        FechaHoraUTC, nullable=True
    )
    vence_en: Mapped[datetime] = mapped_column(FechaHoraUTC, nullable=False)
    detalle: Mapped[str | None] = mapped_column(String(500), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        FechaHoraUTC, nullable=False, default=lambda: tiempo.ahora_utc()
    )

    usuario: Mapped["Usuario"] = relationship(back_populates="turnos")  # noqa: F821
    franja_horaria: Mapped["FranjaHoraria"] = relationship(back_populates="turnos")  # noqa: F821

    def inicio(self, franja: FranjaHoraria) -> datetime:
        """Calcula el inicio con una franja ya cargada, sin consultar la relación."""
        return tiempo.inicio_turno(self.fecha, franja.hora)

    def ocupa_horario(self, ahora: datetime) -> bool:
        if self.estado == EstadoTurno.pendiente:
            return self.vence_en > ahora
        return self.estado in (
            EstadoTurno.confirmado,
            EstadoTurno.cancelacion_solicitada,
        )

    def es_activo_futuro(self, franja: FranjaHoraria, ahora: datetime) -> bool:
        return self.inicio(franja) > ahora and self.ocupa_horario(ahora)

    def estado_visible(self, ahora: datetime) -> EstadoTurno:
        if self.estado == EstadoTurno.pendiente and self.vence_en <= ahora:
            return EstadoTurno.vencido
        return self.estado
