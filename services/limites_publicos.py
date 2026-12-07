import math
from datetime import timedelta

from repositories.limites_publicos import LimitePublicoRepository
from repositories.transacciones import transaccion
from utils import tiempo
from utils.errores import ErrorApi
from utils.referencias import huella_secreta


class LimitesPublicosService:
    """Contadores compartidos por workers, con claves HMAC sin correos/IP en claro."""

    def __init__(self, limites: LimitePublicoRepository):
        self.limites = limites

    def exigir(self, grupo: str, identidad: str, maximo: int, segundos: int) -> None:
        ahora = tiempo.ahora_utc()
        espera = 0
        with transaccion(self.limites.sesion):
            fila = self.limites.bloquear_o_crear(huella_secreta(grupo, identidad), ahora)
            fin = fila.inicio + timedelta(seconds=segundos)
            if fin <= ahora:
                fila.inicio = ahora
                fila.cantidad = 0
            if fila.cantidad >= maximo:
                espera = max(1, math.ceil((fin - ahora).total_seconds()))
            else:
                fila.cantidad += 1
        if espera:
            raise ErrorApi(
                429, "limite_solicitudes", "Demasiadas solicitudes. Esperá antes de intentar otra vez.",
                headers={"Retry-After": str(espera)}, segundos_restantes=espera,
            )
