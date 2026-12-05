import logging

from fastapi import Depends, FastAPI, Request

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


@app.middleware("http")
async def registrar_tiempo_respuesta(request: Request, call_next):
    return await registro_tiempo(request, call_next)


@app.get("/salud", tags=["operación"])
def salud() -> dict[str, str]:
    return {"estado": "ok"}
