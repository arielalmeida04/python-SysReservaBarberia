from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from model.base import Base

if TYPE_CHECKING:
    from model.usuario import Usuario

ROL_CLIENTE = "cliente"
ROL_ADMIN = "admin"

PERMISO_TURNOS_PROPIOS = "turnos_propios"
PERMISO_GESTIONAR_TURNOS = "gestionar_turnos"
PERMISO_GESTIONAR_FRANJAS = "gestionar_franjas"
PERMISO_GESTIONAR_USUARIOS = "gestionar_usuarios"
PERMISO_GESTIONAR_ROLES = "gestionar_roles"
PERMISO_GESTIONAR_PERMISOS = "gestionar_permisos"

PERMISOS_BASE = (
    PERMISO_TURNOS_PROPIOS,
    PERMISO_GESTIONAR_TURNOS,
    PERMISO_GESTIONAR_FRANJAS,
    PERMISO_GESTIONAR_USUARIOS,
    PERMISO_GESTIONAR_ROLES,
    PERMISO_GESTIONAR_PERMISOS,
)

ROLES_BASE = (ROL_CLIENTE, ROL_ADMIN)


class UsuarioRol(Base):
    __tablename__ = "usuario_rol"

    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuario.id", ondelete="CASCADE"), primary_key=True
    )
    rol_id: Mapped[int] = mapped_column(
        ForeignKey("rol.id", ondelete="CASCADE"), primary_key=True
    )


class RolPermiso(Base):
    __tablename__ = "rol_permiso"

    rol_id: Mapped[int] = mapped_column(
        ForeignKey("rol.id", ondelete="CASCADE"), primary_key=True
    )
    permiso_id: Mapped[int] = mapped_column(
        ForeignKey("permiso.id", ondelete="CASCADE"), primary_key=True
    )


class Rol(Base):
    __tablename__ = "rol"
    __table_args__ = (UniqueConstraint("nombre", name="uq_rol_nombre"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(50), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(255), nullable=True)

    permisos: Mapped[list[Permiso]] = relationship(
        secondary="rol_permiso",
        back_populates="roles",
        lazy="selectin",
    )
    usuarios: Mapped[list[Usuario]] = relationship(
        secondary="usuario_rol",
        back_populates="roles",
    )

    def tiene_permiso(self, nombre: str) -> bool:
        return any(permiso.nombre == nombre for permiso in self.permisos)


class Permiso(Base):
    __tablename__ = "permiso"
    __table_args__ = (UniqueConstraint("nombre", name="uq_permiso_nombre"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(255), nullable=True)

    roles: Mapped[list[Rol]] = relationship(
        secondary="rol_permiso",
        back_populates="permisos",
    )
