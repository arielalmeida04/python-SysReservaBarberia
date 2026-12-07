from sqlalchemy.exc import IntegrityError

from model.rol import (
    Rol, ROL_ADMIN, ROL_CLIENTE,
    PERMISO_CONSULTAR_CLIENTES, PERMISO_REGISTRAR_CLIENTES,
)
from model.usuario import Usuario
from repositories.roles import RolRepository
from repositories.transacciones import transaccion
from repositories.usuarios import UsuarioRepository
from repositories.clientes import ClienteRepository
from services.autenticacion import AutenticacionService
from utils.contrasenas import hashear_contrasena
from utils.emails import normalizar_email
from utils.errores import ErrorApi


class UsuarioService:
    def __init__(
        self, usuarios: UsuarioRepository, roles: RolRepository, actor: Usuario,
        clientes: ClienteRepository,
    ):
        self.usuarios = usuarios
        self.roles = roles
        self.actor = actor
        self.clientes = clientes

    def listar(self, offset: int = 0, limit: int = 100) -> list[Usuario]:
        if not AutenticacionService.es_dueno(self.actor):
            AutenticacionService.exigir_permiso(self.actor, PERMISO_CONSULTAR_CLIENTES)
            return self.usuarios.listar_clientes(offset, limit)
        return self.usuarios.listar(offset, limit)

    def obtener(self, usuario_id: int) -> Usuario:
        if AutenticacionService.es_dueno(self.actor):
            usuario = self.usuarios.obtener_por_id(usuario_id)
        else:
            AutenticacionService.exigir_permiso(self.actor, PERMISO_CONSULTAR_CLIENTES)
            usuario = self.usuarios.obtener_cliente_por_id(usuario_id)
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
        self, *, nombre: str, apellido: str, celular: str, email: str,
        contrasena: str, roles_ids: list[int] | None = None,
    ) -> Usuario:
        AutenticacionService.exigir_dueno(self.actor)
        roles = self._roles_por_ids(roles_ids)
        if any(rol.nombre == ROL_ADMIN for rol in roles):
            raise ErrorApi(409, "dueno_unico", "No se puede crear otro dueño.")
        return self._crear(
            nombre=nombre, apellido=apellido, celular=celular, email=email,
            contrasena=contrasena, roles_ids=roles_ids,
        )

    def crear_cliente(
        self, *, nombre: str, apellido: str, celular: str,
        email: str, contrasena: str,
    ) -> Usuario:
        AutenticacionService.exigir_permiso(self.actor, PERMISO_REGISTRAR_CLIENTES)
        rol = self.roles.obtener_por_nombre(ROL_CLIENTE)
        if rol is None:
            raise ErrorApi(500, "configuracion_incompleta", "Falta el rol cliente.")
        return self._crear(
            nombre=nombre, apellido=apellido, celular=celular, email=email,
            contrasena=contrasena, roles_ids=[rol.id],
        )

    def _crear(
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
                self.clientes.obtener_o_crear(
                    email=email, nombre=f"{nombre} {apellido}".strip(), celular=celular,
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
        AutenticacionService.exigir_dueno(self.actor)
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

        if roles is not None:
            conserva_admin = any(rol.nombre == ROL_ADMIN for rol in roles)
            es_dueno = AutenticacionService.es_dueno(usuario)
            if conserva_admin != es_dueno:
                raise ErrorApi(409, "dueno_unico", "No se puede transferir ni quitar el rol del dueño.")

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
        AutenticacionService.exigir_dueno(self.actor)
        usuario = self.obtener(usuario_id)
        if AutenticacionService.es_dueno(usuario):
            raise ErrorApi(409, "dueno_protegido", "No se puede eliminar la cuenta del dueño.")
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
        AutenticacionService.exigir_dueno(self.actor)
        usuario = self.obtener(usuario_id)
        rol = self.roles.obtener_por_id(rol_id)
        if rol is None:
            raise ErrorApi(404, "rol_no_encontrado", "El rol no existe.")
        if rol.nombre == ROL_ADMIN and not AutenticacionService.es_dueno(usuario):
            raise ErrorApi(409, "dueno_unico", "No se puede asignar un segundo dueño.")
        with transaccion(self.usuarios.sesion):
            self.usuarios.asignar_rol(usuario, rol)
        return usuario

    def quitar_rol(self, usuario_id: int, rol_id: int) -> Usuario:
        AutenticacionService.exigir_dueno(self.actor)
        usuario = self.obtener(usuario_id)
        rol = self.roles.obtener_por_id(rol_id)
        if rol is None:
            raise ErrorApi(404, "rol_no_encontrado", "El rol no existe.")
        if rol.nombre == ROL_ADMIN and AutenticacionService.es_dueno(usuario):
            raise ErrorApi(409, "dueno_protegido", "No se puede quitar el rol del dueño.")
        with transaccion(self.usuarios.sesion):
            self.usuarios.quitar_rol(usuario, rol)
        return usuario
