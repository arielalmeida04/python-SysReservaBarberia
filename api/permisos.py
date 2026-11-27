from fastapi import APIRouter, Query

from api.middlewares.protected import protected
from model.esquemas.roles import (
    PermisoActualizarEntrada,
    PermisoCrearEntrada,
    PermisoSalida,
)
from dependencies import PermisoServiceDep
from model.rol import PERMISO_GESTIONAR_PERMISOS

router = APIRouter(prefix="/permisos", tags=["administración de permisos"])


@router.get("", response_model=list[PermisoSalida])
@protected(permiso=PERMISO_GESTIONAR_PERMISOS)
def listar_permisos(
    servicio: PermisoServiceDep,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
):
    return servicio.listar(offset, limit)


@router.get("/{permiso_id}", response_model=PermisoSalida)
@protected(permiso=PERMISO_GESTIONAR_PERMISOS)
def obtener_permiso(permiso_id: int, servicio: PermisoServiceDep):
    return servicio.obtener(permiso_id)


@router.post("", response_model=PermisoSalida, status_code=201)
@protected(permiso=PERMISO_GESTIONAR_PERMISOS)
def crear_permiso(datos: PermisoCrearEntrada, servicio: PermisoServiceDep):
    return servicio.crear(
        nombre=datos.nombre,
        descripcion=datos.descripcion,
    )


@router.patch("/{permiso_id}", response_model=PermisoSalida)
@protected(permiso=PERMISO_GESTIONAR_PERMISOS)
def actualizar_permiso(
    permiso_id: int,
    datos: PermisoActualizarEntrada,
    servicio: PermisoServiceDep,
):
    return servicio.actualizar(
        permiso_id,
        nombre=datos.nombre,
        descripcion=datos.descripcion,
    )


@router.delete("/{permiso_id}", status_code=204)
@protected(permiso=PERMISO_GESTIONAR_PERMISOS)
def eliminar_permiso(permiso_id: int, servicio: PermisoServiceDep):
    servicio.eliminar(permiso_id)
