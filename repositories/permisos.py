from sqlalchemy import select
from sqlalchemy.orm import Session

from model.rol import Permiso


class PermisoRepository:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def listar(self, offset: int = 0, limit: int = 100) -> list[Permiso]:
        consulta = (
            select(Permiso).order_by(Permiso.id).offset(offset).limit(limit)
        )
        return list(self.sesion.scalars(consulta))

    def obtener_por_id(
        self, permiso_id: int, *, bloquear: bool = False
    ) -> Permiso | None:
        consulta = select(Permiso).where(Permiso.id == permiso_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta)

    def obtener_por_nombre(self, nombre: str) -> Permiso | None:
        return self.sesion.scalar(
            select(Permiso).where(Permiso.nombre == nombre)
        )

    def crear(
        self, *, nombre: str, descripcion: str | None = None
    ) -> Permiso:
        permiso = Permiso(nombre=nombre, descripcion=descripcion)
        self.sesion.add(permiso)
        self.sesion.flush()
        return permiso

    def actualizar(
        self,
        permiso: Permiso,
        *,
        nombre: str | None = None,
        descripcion: str | None = None,
    ) -> Permiso:
        if nombre is not None:
            permiso.nombre = nombre
        if descripcion is not None:
            permiso.descripcion = descripcion
        self.sesion.flush()
        return permiso

    def eliminar(self, permiso: Permiso) -> None:
        self.sesion.delete(permiso)
        self.sesion.flush()
