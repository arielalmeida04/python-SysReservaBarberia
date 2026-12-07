from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    Enum as SAEnum,
    ForeignKey,
    Index,
    Integer,
    Boolean,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from model.base import Base
from model.tipos import EstadoTurno, FechaHoraUTC
from utils import tiempo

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
        Index("ix_turno_cliente_estado", "cliente_id", "estado"),
        Index(
            "uq_turno_fecha_franja_activo",
            "fecha",
            "franja_horaria_id",
            unique=True,
            postgresql_where=text(CONDICION_ACTIVOS),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuario.id", ondelete="RESTRICT"), nullable=True
    )
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("cliente.id", ondelete="RESTRICT"), nullable=False
    )
    referencia_publica_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    solicitud_hash: Mapped[str | None] = mapped_column(String(64))
    nombre_contacto: Mapped[str | None] = mapped_column(String(161))
    celular_contacto: Mapped[str | None] = mapped_column(String(30))
    email_contacto: Mapped[str | None] = mapped_column(String(254))
    correo_enviado: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    franja_horaria_id: Mapped[int] = mapped_column(
        ForeignKey("franja_horaria.id", ondelete="RESTRICT"), nullable=False
    )
    tipo_corte_id: Mapped[int] = mapped_column(
        ForeignKey("tipos_cortes.id", ondelete="RESTRICT"), nullable=False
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

    usuario: Mapped["Usuario | None"] = relationship(back_populates="turnos")  # noqa: F821
    cliente: Mapped["Cliente"] = relationship()  # noqa: F821
    franja_horaria: Mapped["FranjaHoraria"] = relationship(back_populates="turnos")  # noqa: F821
    tipo_corte: Mapped["TipoCorte"] = relationship(back_populates="turnos")  # noqa: F821
