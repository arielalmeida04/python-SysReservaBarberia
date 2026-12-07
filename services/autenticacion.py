from datetime import datetime

from sqlalchemy.exc import IntegrityError

from model.rol import ROL_ADMIN, ROL_CLIENTE, PERMISOS_BASE, PERMISOS_EXCLUSIVOS_DUENO
from model.usuario import Usuario
from repositories.roles import RolRepository
from repositories.transacciones import transaccion
from repositories.usuarios import UsuarioRepository
from repositories.clientes import ClienteRepository
from services.jwt import JWTService
from utils.contrasenas import hashear_contrasena, verificar_contrasena
from utils.emails import normalizar_email
from utils.errores import ErrorApi


class AutenticacionService:
    def __init__(
        self,
        usuarios: UsuarioRepository,
        roles: RolRepository,
        jwt: JWTService,
        clientes: ClienteRepository,
    ):
        self.usuarios = usuarios
        self.roles = roles
        self.jwt = jwt
        self.clientes = clientes

    @staticmethod
    def es_dueno(usuario: Usuario) -> bool:
        return any(rol.nombre == ROL_ADMIN for rol in usuario.roles)

    @staticmethod
    def exigir_dueno(usuario: Usuario) -> None:
        if not AutenticacionService.es_dueno(usuario):
            raise ErrorApi(403, "solo_dueno", "Esta operación es exclusiva del dueño.")

    @staticmethod
    def exigir_permiso(usuario: Usuario, nombre: str) -> None:
        if not AutenticacionService.tiene_permiso(usuario, nombre):
            raise ErrorApi(403, "sin_permiso", "No tenés permiso para esta operación.")

    @staticmethod
    def tiene_permiso(usuario: Usuario, nombre: str) -> bool:
        if AutenticacionService.es_dueno(usuario):
            return True
        if nombre in PERMISOS_EXCLUSIVOS_DUENO:
            return False
        return any(
            permiso.nombre == nombre
            for rol in usuario.roles
            for permiso in rol.permisos
        )

    @staticmethod
    def permisos_efectivos(usuario: Usuario) -> list[str]:
        """Describe la misma autorización usada por JWTAuthMW, sin exponer hashes."""
        nombres = {
            permiso.nombre
            for rol in usuario.roles
            for permiso in rol.permisos
        }
        if AutenticacionService.es_dueno(usuario):
            nombres.update(PERMISOS_BASE)
        return sorted(
            nombre for nombre in nombres
            if AutenticacionService.tiene_permiso(usuario, nombre)
        )

    def registrar_cliente(
        self,
        *,
        nombre: str,
        apellido: str,
        celular: str,
        email: str,
        contrasena: str,
    ) -> Usuario:
        email = normalizar_email(email)
        if self.usuarios.obtener_por_email(email) is not None:
            raise ErrorApi(
                409, "email_duplicado", "Ya existe una cuenta con ese email."
            )

        rol_cliente = self.roles.obtener_por_nombre(ROL_CLIENTE)
        if rol_cliente is None:
            raise ErrorApi(
                500,
                "configuracion_incompleta",
                "Falta el rol cliente. Ejecutá el sembrado inicial.",
            )

        try:
            with transaccion(self.usuarios.sesion):
                usuario = self.usuarios.crear(
                    nombre=nombre,
                    apellido=apellido,
                    celular=celular,
                    email=email,
                    contrasena_hash=hashear_contrasena(contrasena),
                    roles=[rol_cliente],
                )
                self.clientes.obtener_o_crear(
                    email=email, nombre=f"{nombre} {apellido}".strip(), celular=celular,
                )
        except IntegrityError:
            raise ErrorApi(
                409, "email_duplicado", "Ya existe una cuenta con ese email."
            )

        return usuario

    def iniciar_sesion(
        self, email: str, contrasena: str
    ) -> tuple[str, datetime]:
        usuario = self.usuarios.obtener_por_email(normalizar_email(email))
        if usuario is None or not verificar_contrasena(
            contrasena, usuario.contrasena_hash
        ):
            raise ErrorApi(
                401,
                "credenciales_invalidas",
                "Email o contraseña incorrectos.",
            )

        return self.jwt.crear_token_acceso(usuario.id)
