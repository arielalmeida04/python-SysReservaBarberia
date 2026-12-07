from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from dependencies import (
    DisponibilidadServiceDep, TipoCorteServiceDep, ReservasPublicasServiceDep,
    LimitesPublicosServiceDep,
)
from model.esquemas.disponibilidad import DisponibilidadSalida, FranjaDisponible
from model.esquemas.tipos_cortes import TipoCorteSalida
from model.esquemas.publico import ReservaPublicaEntrada, ReservaPublicaSalida, ConfirmarPublicoEntrada
from utils import tiempo


def origen(request: Request) -> str:
    # Usar Uvicorn con --no-proxy-headers en local. Detrás de un proxy,
    # confiar únicamente en su dirección mediante --forwarded-allow-ips.
    return request.client.host if request.client else "desconocido"


def limitar_origen(request: Request, response: Response, limites: LimitesPublicosServiceDep):
    response.headers["Cache-Control"] = "no-store"
    limites.exigir("publico-origen", origen(request), 120, 60)


Referencia = Annotated[str | None, Header(alias="X-Reserva-Token")]
router = APIRouter(prefix="/publico", tags=["reservas públicas"], dependencies=[Depends(limitar_origen)])


@router.get("/servicios", response_model=list[TipoCorteSalida])
def servicios(servicio: TipoCorteServiceDep):
    return servicio.listar()


@router.get("/disponibilidad", response_model=DisponibilidadSalida)
def disponibilidad(servicio: DisponibilidadServiceDep, fecha: date = Query(...)):
    return DisponibilidadSalida(
        fecha=fecha, franjas=[
            FranjaDisponible(franja_horaria_id=f.id, hora=tiempo.formatear_hora(f.hora))
            for f in servicio.consultar(fecha)
        ],
    )


@router.post("/reservas", response_model=ReservaPublicaSalida, status_code=201)
def reservar(datos: ReservaPublicaEntrada, request: Request, servicio: ReservasPublicasServiceDep, referencia: Referencia = None):
    return servicio.crear(datos, referencia, origen(request))


@router.get("/reservas/actual", response_model=ReservaPublicaSalida)
def consultar(servicio: ReservasPublicasServiceDep, referencia: Referencia = None):
    return servicio.consultar(referencia)


@router.post("/reservas/confirmar", response_model=ReservaPublicaSalida)
def confirmar(datos: ConfirmarPublicoEntrada, request: Request, servicio: ReservasPublicasServiceDep, referencia: Referencia = None):
    return servicio.confirmar(referencia, datos.codigo, origen(request))


@router.post("/reservas/reenviar-codigo", response_model=ReservaPublicaSalida)
def reenviar(request: Request, servicio: ReservasPublicasServiceDep, referencia: Referencia = None):
    return servicio.reenviar(referencia, origen(request))
