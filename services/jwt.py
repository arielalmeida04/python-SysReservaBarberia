from datetime import datetime, timedelta, timezone

import jwt

from utils import tiempo
from utils.configuracion import configuracion


class TokenInvalido(Exception):
    pass


class JWTService:
    def __init__(
        self,
        secreto: str | None = None,
        algoritmo: str | None = None,
        minutos: int | None = None,
    ):
        self.secreto = secreto or configuracion.secreto_jwt
        self.algoritmo = algoritmo or configuracion.algoritmo_jwt
        self.minutos = minutos or configuracion.minutos_token_acceso

    def crear_token_acceso(
        self, usuario_id: int, ahora: datetime | None = None
    ) -> tuple[str, datetime]:
        emitido = ahora or tiempo.ahora_utc()
        expira = emitido + timedelta(minutes=self.minutos)
        payload = {"sub": str(usuario_id), "iat": emitido, "exp": expira}
        token = jwt.encode(payload, self.secreto, algorithm=self.algoritmo)
        return token, expira

    def leer_usuario_id(self, token: str) -> int:
        try:
            payload = jwt.decode(
                token,
                self.secreto,
                algorithms=[self.algoritmo],
                options={
                    "require": ["exp", "sub"],
                    # La expiración se valida con el reloj de la aplicación.
                    "verify_exp": False,
                    "verify_iat": False,
                },
            )
            expira = datetime.fromtimestamp(
                int(payload["exp"]), tz=timezone.utc
            )
            if expira <= tiempo.ahora_utc():
                raise TokenInvalido
            return int(payload["sub"])
        except TokenInvalido:
            raise
        except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
            raise TokenInvalido from exc
