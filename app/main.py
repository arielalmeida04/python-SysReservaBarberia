from fastapi import FastAPI

from app.config import configuracion
from app.controllers import admin, auth, disponibilidad, turnos

app = FastAPI(
    title=f"Reservas - {configuracion.nombre_barberia}",
    version="1.0.0",
)

app.include_router(auth.router)
app.include_router(disponibilidad.router)
app.include_router(turnos.router)
app.include_router(admin.router)


@app.get("/salud", tags=["operación"])
def salud() -> dict[str, str]:
    return {"estado": "ok"}
