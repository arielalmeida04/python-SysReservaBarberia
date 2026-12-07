import logging

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse

from api import (
    admin,
    disponibilidad,
    login,
    permisos,
    roles,
    tipos_cortes,
    turnos,
    usuarios,
)
from api.middlewares.auth import JWTAuthMW
from api.middlewares.logging import RegistroTiempoMW
from utils.configuracion import configuracion
from api import publico, clientes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)

jwt_auth = JWTAuthMW()
registro_tiempo = RegistroTiempoMW()

app = FastAPI(
    title=f"Reservas - {configuracion.nombre_barberia}",
    version="2.0.0",
    dependencies=[Depends(jwt_auth.check_jwt)],
)

app.include_router(login.router)
app.include_router(disponibilidad.router)
app.include_router(turnos.router)
app.include_router(tipos_cortes.router)
app.include_router(admin.router)
app.include_router(usuarios.router)
app.include_router(roles.router)
app.include_router(permisos.router)
app.include_router(publico.router)
app.include_router(clientes.router)


@app.exception_handler(RequestValidationError)
async def errores_de_entrada(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/publico/"):
        # No devolver códigos, referencias ni datos personales en errores de validación.
        return JSONResponse(
            status_code=422, headers={"Cache-Control": "no-store"},
            content={"detail": {"codigo": "datos_invalidos", "mensaje": "Revisá los campos obligatorios y sus formatos."}},
        )
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def registrar_tiempo_respuesta(request: Request, call_next):
    return await registro_tiempo(request, call_next)


@app.get("/salud", tags=["operación"])
def salud() -> dict[str, str]:
    return {"estado": "ok"}
