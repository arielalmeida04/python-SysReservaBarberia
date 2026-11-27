import logging
import time

from fastapi import Request

logger = logging.getLogger("api.tiempo")


class RegistroTiempoMW:
    """Registra método, ruta, estado y duración de cada request."""

    async def __call__(self, request: Request, call_next):
        inicio = time.perf_counter()
        respuesta = await call_next(request)
        duracion_ms = (time.perf_counter() - inicio) * 1000
        logger.info(
            "%s %s -> %s (%.2f ms)",
            request.method,
            request.url.path,
            respuesta.status_code,
            duracion_ms,
        )
        return respuesta
