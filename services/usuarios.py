from sqlalchemy.exc import IntegrityError

from model.rol import Rol
from model.usuario import Usuario
from repositories.roles import RolRepository
from repositories.transacciones import transaccion
from repositories.usuarios import UsuarioRepository
from utils.contrasenas import hashear_contrasena
from utils.emails import normalizar_email
from utils.errores import ErrorApi


class UsuarioService:
    def __init__(
        self, usuarios: UsuarioRepository, roles: RolRepository
    ):
        self.usuarios = usuarios
        self.roles = roles

    def listar(self, offset: int = 0, limit: int = 100) -> list[Usuario]:
        return self.usuarios.listar(offset, limit)

    def obtener(self, usuario_id: int) -> Usuario:
        usuario = self.usuarios.obtener_por_id(usuario_id)
        if usuario is None:
            raise ErrorApi(
                404, "usuario_no_encontrado", "El usuario no existe."
            )
        return usuario

    def _roles_por_ids(self, roles_ids: list[int] | None) -> list[Rol]:
        if not roles_ids:
            return []
        roles = []
        for rol_id in dict.fromkeys(roles_ids):
            rol = self.roles.obtener_por_id(rol_id)
            if rol is None:
                raise ErrorApi(
                    404,
                    "rol_no_encontrado",
                    f"El rol {rol_id} no existe.",
                )
            roles.append(rol)
        return roles

    def crear(
        self,
        *,
        nombre: str,
        apellido: str,
        celular: str,
        email: str,
        contrasena: str,
        roles_ids: list[int] | None = None,
    ) -> Usuario:
        email = normalizar_email(email)
        if self.usuarios.obtener_por_email(email) is not None:
            raise ErrorApi(
                409, "email_duplicado", "Ya existe una cuenta con ese email."
            )
        roles = self._roles_por_ids(roles_ids)

        try:
            with transaccion(self.usuarios.sesion):
                usuario = self.usuarios.crear(
                    nombre=nombre,
                    apellido=apellido,
                    celular=celular,
                    email=email,
                    contrasena_hash=hashear_contrasena(contrasena),
                    roles=roles,
                )
        except IntegrityError:
            raise ErrorApi(
                409, "email_duplicado", "Ya existe una cuenta con ese email."
            )
        return usuario

    def actualizar(
        self,
        usuario_id: int,
        *,
        nombre: str | None = None,
        apellido: str | None = None,
        celular: str | None = None,
        email: str | None = None,
        contrasena: str | None = None,
        roles_ids: list[int] | None = None,
    ) -> Usuario:
        usuario = self.obtener(usuario_id)

        if email is not None:
            email = normalizar_email(email)
            existente = self.usuarios.obtener_por_email(email)
            if existente is not None and existente.id != usuario.id:
                raise ErrorApi(
                    409,
                    "email_duplicado",
                    "Ya existe una cuenta con ese email.",
                )

        roles = (
            self._roles_por_ids(roles_ids)
            if roles_ids is not None
            else None
        )

        try:
            with transaccion(self.usuarios.sesion):
                self.usuarios.actualizar(
                    usuario,
                    nombre=nombre,
                    apellido=apellido,
                    celular=celular,
                    email=email,
                    contrasena_hash=(
                        hashear_contrasena(contrasena)
                        if contrasena is not None
                        else None
                    ),
                )
                if roles is not None:
                    usuario.roles = roles
                    self.usuarios.sesion.flush()
        except IntegrityError:
            raise ErrorApi(
                409, "email_duplicado", "Ya existe una cuenta con ese email."
            )
        return usuario

    def eliminar(self, usuario_id: int) -> None:
        usuario = self.obtener(usuario_id)
        try:
            with transaccion(self.usuarios.sesion):
                self.usuarios.eliminar(usuario)
        except IntegrityError:
            raise ErrorApi(
                409,
                "usuario_con_turnos",
                "El usuario tiene turnos asociados y no se puede eliminar.",
            )

    def asignar_rol(self, usuario_id: int, rol_id: int) -> Usuario:
        usuario = self.obtener(usuario_id)
        rol = self.roles.obtener_por_id(rol_id)
        if rol is None:
            raise ErrorApi(404, "rol_no_encontrado", "El rol no existe.")
        with transaccion(self.usuarios.sesion):
            self.usuarios.asignar_rol(usuario, rol)
        return usuario

    def quitar_rol(self, usuario_id: int, rol_id: int) -> Usuario:
        usuario = self.obtener(usuario_id)
        rol = self.roles.obtener_por_id(rol_id)
        if rol is None:
            raise ErrorApi(404, "rol_no_encontrado", "El rol no existe.")
        with transaccion(self.usuarios.sesion):
            self.usuarios.quitar_rol(usuario, rol)
        return usuario
