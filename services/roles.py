from sqlalchemy.exc import IntegrityError

from model.rol import ROLES_BASE, ROL_ADMIN, PERMISOS_EXCLUSIVOS_DUENO, Permiso, Rol
from model.usuario import Usuario
from repositories.permisos import PermisoRepository
from repositories.roles import RolRepository
from repositories.transacciones import transaccion
from services.autenticacion import AutenticacionService
from utils.errores import ErrorApi


class RolService:
    def __init__(
        self, roles: RolRepository, permisos: PermisoRepository, actor: Usuario
    ):
        AutenticacionService.exigir_dueno(actor)
        self.roles = roles
        self.permisos = permisos

    def listar(self, offset: int = 0, limit: int = 100) -> list[Rol]:
        return self.roles.listar(offset, limit)

    def obtener(self, rol_id: int) -> Rol:
        rol = self.roles.obtener_por_id(rol_id)
        if rol is None:
            raise ErrorApi(404, "rol_no_encontrado", "El rol no existe.")
        return rol

    def _validar_nombre_unico(
        self, nombre: str, rol_id: int | None = None
    ) -> None:
        existente = self.roles.obtener_por_nombre(nombre)
        if existente is not None and existente.id != rol_id:
            raise ErrorApi(
                409, "rol_duplicado", "Ya existe un rol con ese nombre."
            )

    def _permisos_por_ids(self, permisos_ids: list[int]) -> list[Permiso]:
        permisos = []
        for permiso_id in dict.fromkeys(permisos_ids):
            permiso = self.permisos.obtener_por_id(permiso_id)
            if permiso is None:
                raise ErrorApi(
                    404,
                    "permiso_no_encontrado",
                    f"El permiso {permiso_id} no existe.",
                )
            permisos.append(permiso)
        return permisos

    def crear(
        self,
        *,
        nombre: str,
        descripcion: str | None = None,
        permisos_ids: list[int] | None = None,
    ) -> Rol:
        self._validar_nombre_unico(nombre)
        permisos = self._permisos_por_ids(permisos_ids or [])
        if any(p.nombre in PERMISOS_EXCLUSIVOS_DUENO for p in permisos):
            raise ErrorApi(409, "permiso_exclusivo_dueno", "Esos permisos no se delegan a otros roles.")
        with transaccion(self.roles.sesion):
            rol = self.roles.crear(
                nombre=nombre,
                descripcion=descripcion,
                permisos=permisos,
            )
        return rol

    def actualizar(
        self,
        rol_id: int,
        *,
        nombre: str | None = None,
        descripcion: str | None = None,
    ) -> Rol:
        rol = self.obtener(rol_id)
        if nombre is not None:
            if rol.nombre in ROLES_BASE and nombre != rol.nombre:
                raise ErrorApi(
                    409,
                    "rol_base",
                    "No se puede cambiar el nombre de un rol base.",
                )
            self._validar_nombre_unico(nombre, rol.id)
        with transaccion(self.roles.sesion):
            self.roles.actualizar(
                rol, nombre=nombre, descripcion=descripcion
            )
        return rol

    def eliminar(self, rol_id: int) -> None:
        rol = self.obtener(rol_id)
        if rol.nombre in ROLES_BASE:
            raise ErrorApi(
                409, "rol_base", "No se puede eliminar un rol base."
            )
        if rol.usuarios:
            raise ErrorApi(
                409,
                "rol_con_usuarios",
                "El rol tiene usuarios asignados. Quitá el rol primero.",
            )
        try:
            with transaccion(self.roles.sesion):
                self.roles.eliminar(rol)
        except IntegrityError:
            raise ErrorApi(
                409,
                "rol_con_usuarios",
                "El rol tiene usuarios asignados. Quitá el rol primero.",
            )

    def asignar_permiso(self, rol_id: int, permiso_id: int) -> Rol:
        rol = self.obtener(rol_id)
        permiso = self.permisos.obtener_por_id(permiso_id)
        if permiso is None:
            raise ErrorApi(
                404, "permiso_no_encontrado", "El permiso no existe."
            )
        if rol.nombre != ROL_ADMIN and permiso.nombre in PERMISOS_EXCLUSIVOS_DUENO:
            raise ErrorApi(409, "permiso_exclusivo_dueno", "Ese permiso es exclusivo del dueño.")
        with transaccion(self.roles.sesion):
            self.roles.asignar_permiso(rol, permiso)
        return rol

    def quitar_permiso(self, rol_id: int, permiso_id: int) -> Rol:
        rol = self.obtener(rol_id)
        permiso = self.permisos.obtener_por_id(permiso_id)
        if permiso is None:
            raise ErrorApi(
                404, "permiso_no_encontrado", "El permiso no existe."
            )
        with transaccion(self.roles.sesion):
            self.roles.quitar_permiso(rol, permiso)
        return rol

    def listar_usuarios(self, rol_id: int) -> list[Usuario]:
        rol = self.obtener(rol_id)
        return self.roles.listar_usuarios(rol)
