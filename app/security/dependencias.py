from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import obtener_sesion
from app.errores import ErrorApi
from app.models.tipos import Rol
from app.models.usuario import Usuario
from app.repositories import usuarios as repo_usuarios
from app.security.tokens import TokenInvalido, leer_usuario_id

esquema_bearer = HTTPBearer(auto_error=False)


def obtener_usuario_actual(
    credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer),
    sesion: Session = Depends(obtener_sesion),
) -> Usuario:
    if credenciales is None or credenciales.scheme.lower() != "bearer":
        raise ErrorApi(
            401,
            "no_autenticado",
            "Se requiere una sesión válida.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        usuario_id = leer_usuario_id(credenciales.credentials)
    except TokenInvalido:
        raise ErrorApi(
            401,
            "token_invalido",
            "El token no es válido o expiró.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    usuario = repo_usuarios.obtener_por_id(sesion, usuario_id)
    if usuario is None:
        raise ErrorApi(
            401,
            "token_invalido",
            "El token no es válido o expiró.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return usuario


def requiere_admin(
    usuario: Usuario = Depends(obtener_usuario_actual),
) -> Usuario:
    if usuario.rol != Rol.admin:
        raise ErrorApi(403, "sin_permiso", "Se requiere rol de administrador.")
    return usuario
