from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Enum as SAEnum, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app import tiempo
from app.db import Base
from app.models.tipos import FechaHoraUTC, Rol

if TYPE_CHECKING:
    from app.models.turno import Turno


class Usuario(Base):
    __tablename__ = "usuario"
    __table_args__ = (
        UniqueConstraint("email", name="uq_usuario_email"),
        CheckConstraint("rol IN ('cliente', 'admin')", name="ck_usuario_rol"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), nullable=False)
    apellido: Mapped[str] = mapped_column(String(80), nullable=False)
    celular: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    rol: Mapped[Rol] = mapped_column(
        SAEnum(
            Rol,
            native_enum=False,
            length=20,
            create_constraint=False,
            validate_strings=True,
        ),
        nullable=False,
        default=Rol.cliente,
    )
    contrasena_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(
        FechaHoraUTC, nullable=False, default=lambda: tiempo.ahora_utc()
    )

    turnos: Mapped[list[Turno]] = relationship(back_populates="usuario")
