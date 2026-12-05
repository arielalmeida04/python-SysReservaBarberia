from fastapi import APIRouter

from api.middlewares.protected import protected
from dependencies import TipoCorteServiceDep, UsuarioActualDep
from model.esquemas.tipos_cortes import (
    TipoCorteActualizarEntrada,
    TipoCorteCrearEntrada,
    TipoCorteSalida,
)
from model.rol import PERMISO_GESTIONAR_TIPOS_CORTES

router = APIRouter(prefix="/tipos-cortes", tags=["tipos de corte"])


@router.get("", response_model=list[TipoCorteSalida])
@protected
def listar_tipos_cortes(servicio: TipoCorteServiceDep):
    """Catálogo disponible para clientes, recepción y dueño."""
    return servicio.listar()


@router.post("", response_model=TipoCorteSalida, status_code=201)
@protected(permiso=PERMISO_GESTIONAR_TIPOS_CORTES)
def crear_tipo_corte(
    datos: TipoCorteCrearEntrada,
    servicio: TipoCorteServiceDep,
    usuario: UsuarioActualDep,
):
    return servicio.crear(
        usuario,
        nombre=datos.nombre,
        precio=datos.precio,
        genero=datos.genero,
    )


@router.patch("/{tipo_corte_id}", response_model=TipoCorteSalida)
@protected(permiso=PERMISO_GESTIONAR_TIPOS_CORTES)
def actualizar_tipo_corte(
    tipo_corte_id: int,
    datos: TipoCorteActualizarEntrada,
    servicio: TipoCorteServiceDep,
    usuario: UsuarioActualDep,
):
    return servicio.actualizar(
        usuario,
        tipo_corte_id,
        nombre=datos.nombre,
        precio=datos.precio,
        genero=datos.genero,
    )


@router.delete("/{tipo_corte_id}", status_code=204)
@protected(permiso=PERMISO_GESTIONAR_TIPOS_CORTES)
def eliminar_tipo_corte(
    tipo_corte_id: int,
    servicio: TipoCorteServiceDep,
    usuario: UsuarioActualDep,
):
    servicio.eliminar(usuario, tipo_corte_id)
