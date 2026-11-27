from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from model.base import Base
from model.tipos import FechaHoraUTC
from utils import tiempo

if TYPE_CHECKING:
    from model.rol import Rol
    from model.turno import Turno


class Usuario(Base):
    __tablename__ = "usuario"
    __table_args__ = (UniqueConstraint("email", name="uq_usuario_email"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), nullable=False)
    apellido: Mapped[str] = mapped_column(String(80), nullable=False)
    celular: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    contrasena_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(
        FechaHoraUTC, nullable=False, default=lambda: tiempo.ahora_utc()
    )

    roles: Mapped[list[Rol]] = relationship(
        secondary="usuario_rol",
        back_populates="usuarios",
        lazy="selectin",
    )
    turnos: Mapped[list[Turno]] = relationship(back_populates="usuario")

    def tiene_permiso(self, nombre: str) -> bool:
        return any(rol.tiene_permiso(nombre) for rol in self.roles)

    def nombres_roles(self) -> list[str]:
        return [rol.nombre for rol in self.roles]
