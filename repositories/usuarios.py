from sqlalchemy import select
from sqlalchemy.orm import Session

from model.rol import Permiso, Rol, ROL_CLIENTE, ROL_ADMIN, PERMISO_TURNOS_PROPIOS
from model.usuario import Usuario


class UsuarioRepository:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def obtener_por_email(self, email: str) -> Usuario | None:
        return self.sesion.scalar(select(Usuario).where(Usuario.email == email))

    def obtener_por_id(
        self, usuario_id: int, *, bloquear: bool = False
    ) -> Usuario | None:
        consulta = select(Usuario).where(Usuario.id == usuario_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta)

    def bloquear_por_id(self, usuario_id: int) -> Usuario | None:
        """Bloquea la fila del usuario para serializar sus altas (real en PostgreSQL)."""
        return self.obtener_por_id(usuario_id, bloquear=True)

    def listar(self, offset: int = 0, limit: int = 100) -> list[Usuario]:
        consulta = (
            select(Usuario)
            .order_by(Usuario.id)
            .offset(offset)
            .limit(limit)
        )
        return list(self.sesion.scalars(consulta))

    def _consulta_clientes(self):
        """Clientes sin funciones de personal; no incluye cuentas administrativas."""
        return select(Usuario).where(
            Usuario.roles.any(Rol.nombre == ROL_CLIENTE),
            ~Usuario.roles.any(Rol.nombre == ROL_ADMIN),
            ~Usuario.roles.any(
                Rol.permisos.any(Permiso.nombre != PERMISO_TURNOS_PROPIOS)
            ),
        )

    def listar_clientes(self, offset: int = 0, limit: int = 100) -> list[Usuario]:
        consulta = self._consulta_clientes().order_by(Usuario.id).offset(offset).limit(limit)
        return list(self.sesion.scalars(consulta))

    def obtener_cliente_por_id(self, usuario_id: int) -> Usuario | None:
        return self.sesion.scalar(self._consulta_clientes().where(Usuario.id == usuario_id))

    def listar_administradores(self) -> list[Usuario]:
        return list(self.sesion.scalars(
            select(Usuario).where(Usuario.roles.any(Rol.nombre == ROL_ADMIN))
        ))

    def crear(
        self,
        *,
        nombre: str,
        apellido: str,
        celular: str,
        email: str,
        contrasena_hash: str,
        roles: list[Rol] | None = None,
    ) -> Usuario:
        usuario = Usuario(
            nombre=nombre,
            apellido=apellido,
            celular=celular,
            email=email,
            contrasena_hash=contrasena_hash,
            roles=roles or [],
        )
        self.sesion.add(usuario)
        self.sesion.flush()
        return usuario

    def actualizar(
        self,
        usuario: Usuario,
        *,
        nombre: str | None = None,
        apellido: str | None = None,
        celular: str | None = None,
        email: str | None = None,
        contrasena_hash: str | None = None,
    ) -> Usuario:
        if nombre is not None:
            usuario.nombre = nombre
        if apellido is not None:
            usuario.apellido = apellido
        if celular is not None:
            usuario.celular = celular
        if email is not None:
            usuario.email = email
        if contrasena_hash is not None:
            usuario.contrasena_hash = contrasena_hash
        self.sesion.flush()
        return usuario

    def eliminar(self, usuario: Usuario) -> None:
        self.sesion.delete(usuario)
        self.sesion.flush()

    def asignar_rol(self, usuario: Usuario, rol: Rol) -> Usuario:
        if all(actual.id != rol.id for actual in usuario.roles):
            usuario.roles.append(rol)
            self.sesion.flush()
        return usuario

    def quitar_rol(self, usuario: Usuario, rol: Rol) -> Usuario:
        if any(actual.id == rol.id for actual in usuario.roles):
            usuario.roles = [
                actual for actual in usuario.roles if actual.id != rol.id
            ]
            self.sesion.flush()
        return usuario
