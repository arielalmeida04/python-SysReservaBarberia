from sqlalchemy import select
from sqlalchemy.orm import Session

from model.rol import Permiso, Rol


class RolRepository:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def listar(self, offset: int = 0, limit: int = 100) -> list[Rol]:
        consulta = select(Rol).order_by(Rol.id).offset(offset).limit(limit)
        return list(self.sesion.scalars(consulta))

    def obtener_por_id(
        self, rol_id: int, *, bloquear: bool = False
    ) -> Rol | None:
        consulta = select(Rol).where(Rol.id == rol_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta)

    def obtener_por_nombre(self, nombre: str) -> Rol | None:
        return self.sesion.scalar(select(Rol).where(Rol.nombre == nombre))

    def crear(
        self,
        *,
        nombre: str,
        descripcion: str | None = None,
        permisos: list[Permiso] | None = None,
    ) -> Rol:
        rol = Rol(
            nombre=nombre,
            descripcion=descripcion,
            permisos=permisos or [],
        )
        self.sesion.add(rol)
        self.sesion.flush()
        return rol

    def actualizar(
        self,
        rol: Rol,
        *,
        nombre: str | None = None,
        descripcion: str | None = None,
    ) -> Rol:
        if nombre is not None:
            rol.nombre = nombre
        if descripcion is not None:
            rol.descripcion = descripcion
        self.sesion.flush()
        return rol

    def eliminar(self, rol: Rol) -> None:
        self.sesion.delete(rol)
        self.sesion.flush()

    def asignar_permiso(self, rol: Rol, permiso: Permiso) -> Rol:
        if all(actual.id != permiso.id for actual in rol.permisos):
            rol.permisos.append(permiso)
            self.sesion.flush()
        return rol

    def quitar_permiso(self, rol: Rol, permiso: Permiso) -> Rol:
        if any(actual.id == permiso.id for actual in rol.permisos):
            rol.permisos = [
                actual for actual in rol.permisos if actual.id != permiso.id
            ]
            self.sesion.flush()
        return rol

    def listar_usuarios(self, rol: Rol) -> list:
        return list(rol.usuarios)
