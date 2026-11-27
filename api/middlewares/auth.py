from fastapi import Request

from dependencies import AutenticacionServiceDep, JWTServiceDep, UsuarioRepositoryDep
from services.jwt import TokenInvalido
from utils.errores import ErrorApi


class JWTAuthMW:
    """Dependencia global que valida el JWT de los endpoints marcados.

    Corre después del ruteo, así puede leer la marca que deja ``@protected``
    en el endpoint ya resuelto.
    """

    def _es_protegido(self, request: Request) -> bool:
        route = request.scope.get("route")
        endpoint = getattr(route, "endpoint", None)
        return bool(getattr(endpoint, "__protected__", False))

    def _permiso_requerido(self, request: Request) -> str | None:
        route = request.scope.get("route")
        endpoint = getattr(route, "endpoint", None)
        return getattr(endpoint, "__permiso__", None)

    def check_jwt(
        self,
        request: Request,
        jwt: JWTServiceDep,
        usuarios: UsuarioRepositoryDep,
        autenticacion: AutenticacionServiceDep,
    ) -> None:
        if not self._es_protegido(request):
            return

        authorization = request.headers.get("Authorization")
        if not authorization or not authorization.startswith("Bearer "):
            raise ErrorApi(
                401,
                "no_autenticado",
                "Se requiere una sesión válida.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = authorization.removeprefix("Bearer ").strip()
        try:
            usuario_id = jwt.leer_usuario_id(token)
        except TokenInvalido:
            raise ErrorApi(
                401,
                "token_invalido",
                "El token no es válido o expiró.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        usuario = usuarios.obtener_por_id(usuario_id)
        if usuario is None:
            raise ErrorApi(
                401,
                "token_invalido",
                "El token no es válido o expiró.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        permiso = self._permiso_requerido(request)
        if permiso is not None and not autenticacion.tiene_permiso(usuario, permiso):
            raise ErrorApi(
                403,
                "sin_permiso",
                "No tenés permiso para realizar esta operación.",
            )

        request.state.usuario = usuario
