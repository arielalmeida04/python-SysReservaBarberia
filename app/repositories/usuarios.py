from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.usuario import Usuario


def obtener_por_email(sesion: Session, email: str) -> Usuario | None:
    return sesion.scalar(select(Usuario).where(Usuario.email == email))


def obtener_por_id(sesion: Session, usuario_id: int) -> Usuario | None:
    return sesion.get(Usuario, usuario_id)


def bloquear_por_id(sesion: Session, usuario_id: int) -> Usuario | None:
    """Bloquea la fila del usuario para serializar sus altas (real en PostgreSQL)."""
    return sesion.scalar(
        select(Usuario).where(Usuario.id == usuario_id).with_for_update()
    )


def crear(
    sesion: Session,
    *,
    nombre: str,
    apellido: str,
    celular: str,
    email: str,
    rol,
    contrasena_hash: str,
) -> Usuario:
    usuario = Usuario(
        nombre=nombre,
        apellido=apellido,
        celular=celular,
        email=email,
        rol=rol,
        contrasena_hash=contrasena_hash,
    )
    sesion.add(usuario)
    sesion.flush()
    return usuario
