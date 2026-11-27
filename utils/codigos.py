import hashlib
import hmac
import secrets

from utils.configuracion import configuracion


def generar_codigo() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hashear_codigo(codigo: str) -> str:
    return hmac.new(
        configuracion.pepper_codigo.encode("utf-8"),
        codigo.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verificar_codigo(codigo: str, hash_guardado: str | None) -> bool:
    if not hash_guardado:
        return False
    return hmac.compare_digest(hashear_codigo(codigo), hash_guardado)
