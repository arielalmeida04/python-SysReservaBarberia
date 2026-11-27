from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errores import ErrorApi
from app.models.tipos import Rol
from app.models.usuario import Usuario
from app.repositories import usuarios as repo_usuarios
from app.schemas.auth import RegistroEntrada
from app.security.contrasenas import hashear_contrasena, verificar_contrasena
from app.security.tokens import crear_token_acceso


def normalizar_email(email: str) -> str:
    return email.strip().lower()


def registrar_cliente(sesion: Session, datos: RegistroEntrada) -> Usuario:
    email = normalizar_email(datos.email)

    if repo_usuarios.obtener_por_email(sesion, email) is not None:
        raise ErrorApi(409, "email_duplicado", "Ya existe una cuenta con ese email.")

    try:
        usuario = repo_usuarios.crear(
            sesion,
            nombre=datos.nombre,
            apellido=datos.apellido,
            celular=datos.celular,
            email=email,
            rol=Rol.cliente,
            contrasena_hash=hashear_contrasena(datos.contrasena),
        )
        sesion.commit()
    except IntegrityError:
        sesion.rollback()
        raise ErrorApi(409, "email_duplicado", "Ya existe una cuenta con ese email.")

    return usuario


def iniciar_sesion(
    sesion: Session, email: str, contrasena: str
) -> tuple[str, datetime]:
    usuario = repo_usuarios.obtener_por_email(sesion, normalizar_email(email))
    if usuario is None or not verificar_contrasena(contrasena, usuario.contrasena_hash):
        raise ErrorApi(401, "credenciales_invalidas", "Email o contraseña incorrectos.")

    token, expira = crear_token_acceso(usuario.id)
    return token, expira


def crear_o_actualizar_admin(
    sesion: Session,
    *,
    email: str,
    contrasena: str,
    nombre: str,
    apellido: str,
    celular: str,
) -> Usuario:
    """Provisiona el administrador desde variables de entorno (fuera del registro)."""
    email = normalizar_email(email)
    if len(contrasena) < 8:
        raise ValueError("La contraseña del administrador debe tener al menos 8 caracteres.")

    usuario = repo_usuarios.obtener_por_email(sesion, email)
    if usuario is None:
        usuario = repo_usuarios.crear(
            sesion,
            nombre=nombre,
            apellido=apellido,
            celular=celular,
            email=email,
            rol=Rol.admin,
            contrasena_hash=hashear_contrasena(contrasena),
        )
    else:
        usuario.nombre = nombre
        usuario.apellido = apellido
        usuario.celular = celular
        usuario.rol = Rol.admin
        usuario.contrasena_hash = hashear_contrasena(contrasena)
    sesion.commit()
    return usuario
