from datetime import date

from fastapi import APIRouter, Query

from api.middlewares.protected import protected
from model.esquemas.admin import (
    AdminTurnoSalida,
    AgendaSalida,
    ClienteSalida,
    FranjaActualizarEntrada,
    FranjaSalida,
)
from model.esquemas.turnos import CancelacionSalida, ConfirmacionSalida, TurnoPresencialEntrada
from model.esquemas.disponibilidad import DisponibilidadSalida, FranjaDisponible
from dependencies import FranjaServiceDep, TurnoServiceDep, UsuarioActualDep, DisponibilidadServiceDep
from model.rol import (
    PERMISO_GESTIONAR_FRANJAS,
    PERMISO_GESTIONAR_TURNOS,
)
from utils import tiempo
from dependencies import ClienteServiceDep, ReservaServiceDep
from model.esquemas.publico import PresencialClienteEntrada

router = APIRouter(prefix="/admin", tags=["administración"])


@router.post("/turnos-cliente", response_model=ConfirmacionSalida, status_code=201)
@protected(permiso=PERMISO_GESTIONAR_TURNOS)
def crear_turno_de_contacto(
    datos: PresencialClienteEntrada, servicio: ReservaServiceDep,
    clientes: ClienteServiceDep, actor: UsuarioActualDep,
):
    cliente = clientes.obtener(actor, datos.cliente_id)
    turno = servicio.crear_presencial_cliente(actor, cliente, **datos.model_dump(exclude={"cliente_id"}))
    return ConfirmacionSalida(id=turno.id, estado=turno.estado)


@router.post("/turnos", response_model=ConfirmacionSalida, status_code=201)
@protected(permiso=PERMISO_GESTIONAR_TURNOS)
def crear_turno_presencial(
    datos: TurnoPresencialEntrada,
    servicio: TurnoServiceDep,
    usuario: UsuarioActualDep,
):
    turno = servicio.crear_turno_presencial(usuario, **datos.model_dump())
    return ConfirmacionSalida(id=turno.id, estado=turno.estado)


@router.get("/disponibilidad", response_model=DisponibilidadSalida)
@protected(permiso=PERMISO_GESTIONAR_TURNOS)
def consultar_disponibilidad_presencial(
    servicio: DisponibilidadServiceDep,
    fecha: date = Query(..., description="Fecha local YYYY-MM-DD"),
):
    return DisponibilidadSalida(
        fecha=fecha,
        franjas=[
            FranjaDisponible(
                franja_horaria_id=franja.id,
                hora=tiempo.formatear_hora(franja.hora),
            )
            for franja in servicio.consultar(fecha)
        ],
    )


@router.get("/turnos", response_model=AgendaSalida)
@protected(permiso=PERMISO_GESTIONAR_TURNOS)
def listar_agenda(
    servicio: TurnoServiceDep,
    fecha: date = Query(..., description="Fecha local YYYY-MM-DD"),
):
    filas = servicio.listar_agenda_admin(fecha)
    return AgendaSalida(
        fecha=fecha,
        turnos=[
            AdminTurnoSalida(
                id=turno.id,
                fecha=turno.fecha,
                hora=tiempo.formatear_hora(franja.hora),
                estado=estado,
                tipo_corte_id=turno.tipo_corte_id,
                detalle=turno.detalle,
                vence_en=turno.vence_en,
                cliente=ClienteSalida(
                    id=turno.usuario_id,
                    cliente_id=turno.cliente_id,
                    nombre=turno.nombre_contacto or cliente.nombre,
                    apellido=getattr(cliente, "apellido", ""),
                    celular=turno.celular_contacto or cliente.celular,
                    email=turno.email_contacto or cliente.email,
                ),
            )
            for turno, franja, cliente, estado in filas
        ],
    )


@router.post(
    "/turnos/{turno_id}/cancelar", response_model=CancelacionSalida
)
@protected(permiso=PERMISO_GESTIONAR_TURNOS)
def cancelar_turno(turno_id: int, servicio: TurnoServiceDep):
    turno = servicio.cancelar_turno_admin(turno_id)
    return CancelacionSalida(id=turno.id, estado=turno.estado)


@router.post(
    "/turnos/{turno_id}/rechazar-cancelacion",
    response_model=ConfirmacionSalida,
)
@protected(permiso=PERMISO_GESTIONAR_TURNOS)
def rechazar_cancelacion(turno_id: int, servicio: TurnoServiceDep):
    turno = servicio.rechazar_cancelacion_admin(turno_id)
    return ConfirmacionSalida(id=turno.id, estado=turno.estado)


def _franja_salida(franja) -> FranjaSalida:
    return FranjaSalida(
        id=franja.id,
        dia=franja.dia,
        hora=tiempo.formatear_hora(franja.hora),
        habilitada=franja.habilitada,
    )


@router.get("/franjas", response_model=list[FranjaSalida])
@protected(permiso=PERMISO_GESTIONAR_FRANJAS)
def listar_franjas(servicio: FranjaServiceDep):
    return [
        _franja_salida(franja) for franja in servicio.listar_todas()
    ]


@router.patch("/franjas/{franja_id}", response_model=FranjaSalida)
@protected(permiso=PERMISO_GESTIONAR_FRANJAS)
def actualizar_franja(
    franja_id: int,
    datos: FranjaActualizarEntrada,
    servicio: FranjaServiceDep,
):
    franja = servicio.cambiar_habilitada(franja_id, datos.habilitada)
    return _franja_salida(franja)
