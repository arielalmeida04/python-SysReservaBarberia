import hashlib
import hmac
import json

from utils.configuracion import configuracion


def huella_secreta(ambito: str, valor: str) -> str:
    return hmac.new(
        configuracion.pepper_codigo.encode(), f"{ambito}:{valor}".encode(), hashlib.sha256
    ).hexdigest()


def huella_solicitud(datos: dict) -> str:
    return huella_secreta("solicitud", json.dumps(datos, sort_keys=True, default=str, ensure_ascii=False))
