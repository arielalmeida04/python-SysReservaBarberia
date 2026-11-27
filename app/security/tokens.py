from datetime import datetime, timedelta, timezone

import jwt

from app import tiempo
from app.config import configuracion


class TokenInvalido(Exception):
    pass


def crear_token_acceso(
    usuario_id: int, ahora: datetime | None = None
) -> tuple[str, datetime]:
    emitido = ahora or tiempo.ahora_utc()
    expira = emitido + timedelta(minutes=configuracion.minutos_token_acceso)
    payload = {"sub": str(usuario_id), "iat": emitido, "exp": expira}
    token = jwt.encode(
        payload,
        configuracion.secreto_jwt,
        algorithm=configuracion.algoritmo_jwt,
    )
    return token, expira


def leer_usuario_id(token: str) -> int:
    try:
        payload = jwt.decode(
            token,
            configuracion.secreto_jwt,
            algorithms=[configuracion.algoritmo_jwt],
            options={
                "require": ["exp", "sub"],
                # La expiración se valida con el reloj de la aplicación.
                "verify_exp": False,
                "verify_iat": False,
            },
        )
        expira = datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc)
        if expira <= tiempo.ahora_utc():
            raise TokenInvalido
        return int(payload["sub"])
    except TokenInvalido:
        raise
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        raise TokenInvalido from exc
