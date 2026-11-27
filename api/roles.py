from fastapi import APIRouter, Query

from api.middlewares.protected import protected
from model.esquemas.roles import (
    RolActualizarEntrada,
    RolCrearEntrada,
    RolSalida,
)
from dependencies import RolServiceDep
from model.rol import PERMISO_GESTIONAR_ROLES

router = APIRouter(prefix="/roles", tags=["administración de roles"])


@router.get("", response_model=list[RolSalida])
@protected(permiso=PERMISO_GESTIONAR_ROLES)
def listar_roles(
    servicio: RolServiceDep,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
):
    return servicio.listar(offset, limit)


@router.get("/{rol_id}", response_model=RolSalida)
@protected(permiso=PERMISO_GESTIONAR_ROLES)
def obtener_rol(rol_id: int, servicio: RolServiceDep):
    return servicio.obtener(rol_id)


@router.post("", response_model=RolSalida, status_code=201)
@protected(permiso=PERMISO_GESTIONAR_ROLES)
def crear_rol(datos: RolCrearEntrada, servicio: RolServiceDep):
    return servicio.crear(
        nombre=datos.nombre,
        descripcion=datos.descripcion,
        permisos_ids=datos.permisos_ids,
    )


@router.patch("/{rol_id}", response_model=RolSalida)
@protected(permiso=PERMISO_GESTIONAR_ROLES)
def actualizar_rol(
    rol_id: int,
    datos: RolActualizarEntrada,
    servicio: RolServiceDep,
):
    return servicio.actualizar(
        rol_id,
        nombre=datos.nombre,
        descripcion=datos.descripcion,
    )


@router.delete("/{rol_id}", status_code=204)
@protected(permiso=PERMISO_GESTIONAR_ROLES)
def eliminar_rol(rol_id: int, servicio: RolServiceDep):
    servicio.eliminar(rol_id)


@router.post("/{rol_id}/permisos/{permiso_id}", response_model=RolSalida)
@protected(permiso=PERMISO_GESTIONAR_ROLES)
def asignar_permiso(
    rol_id: int,
    permiso_id: int,
    servicio: RolServiceDep,
):
    return servicio.asignar_permiso(rol_id, permiso_id)


@router.delete("/{rol_id}/permisos/{permiso_id}", response_model=RolSalida)
@protected(permiso=PERMISO_GESTIONAR_ROLES)
def quitar_permiso(
    rol_id: int,
    permiso_id: int,
    servicio: RolServiceDep,
):
    return servicio.quitar_permiso(rol_id, permiso_id)
