from sqlalchemy.exc import IntegrityError

from model.rol import PERMISOS_BASE, Permiso
from model.usuario import Usuario
from repositories.permisos import PermisoRepository
from repositories.transacciones import transaccion
from services.autenticacion import AutenticacionService
from utils.errores import ErrorApi


class PermisoService:
    def __init__(self, permisos: PermisoRepository, actor: Usuario):
        AutenticacionService.exigir_dueno(actor)
        self.permisos = permisos

    def listar(self, offset: int = 0, limit: int = 100) -> list[Permiso]:
        return self.permisos.listar(offset, limit)

    def obtener(self, permiso_id: int) -> Permiso:
        permiso = self.permisos.obtener_por_id(permiso_id)
        if permiso is None:
            raise ErrorApi(
                404, "permiso_no_encontrado", "El permiso no existe."
            )
        return permiso

    def _validar_nombre_unico(
        self, nombre: str, permiso_id: int | None = None
    ) -> None:
        existente = self.permisos.obtener_por_nombre(nombre)
        if existente is not None and existente.id != permiso_id:
            raise ErrorApi(
                409,
                "permiso_duplicado",
                "Ya existe un permiso con ese nombre.",
            )

    def crear(
        self, *, nombre: str, descripcion: str | None = None
    ) -> Permiso:
        self._validar_nombre_unico(nombre)
        with transaccion(self.permisos.sesion):
            permiso = self.permisos.crear(
                nombre=nombre, descripcion=descripcion
            )
        return permiso

    def actualizar(
        self,
        permiso_id: int,
        *,
        nombre: str | None = None,
        descripcion: str | None = None,
    ) -> Permiso:
        permiso = self.obtener(permiso_id)
        if nombre is not None:
            if (
                permiso.nombre in PERMISOS_BASE
                and nombre != permiso.nombre
            ):
                raise ErrorApi(
                    409,
                    "permiso_base",
                    "No se puede cambiar el nombre de un permiso base.",
                )
            self._validar_nombre_unico(nombre, permiso.id)
        with transaccion(self.permisos.sesion):
            self.permisos.actualizar(
                permiso, nombre=nombre, descripcion=descripcion
            )
        return permiso

    def eliminar(self, permiso_id: int) -> None:
        permiso = self.obtener(permiso_id)
        if permiso.nombre in PERMISOS_BASE:
            raise ErrorApi(
                409,
                "permiso_base",
                "No se puede eliminar un permiso base.",
            )
        if permiso.roles:
            raise ErrorApi(
                409,
                "permiso_asignado",
                "El permiso está asignado a roles. Quitalo primero.",
            )
        try:
            with transaccion(self.permisos.sesion):
                self.permisos.eliminar(permiso)
        except IntegrityError:
            raise ErrorApi(
                409,
                "permiso_asignado",
                "El permiso está asignado a roles. Quitalo primero.",
            )
