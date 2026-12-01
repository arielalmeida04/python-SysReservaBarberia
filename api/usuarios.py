from fastapi import APIRouter, Query

from api.middlewares.protected import protected
from model.esquemas.auth import RegistroEntrada
from model.esquemas.usuarios import (
    UsuarioActualizarEntrada,
    UsuarioAdminSalida,
    UsuarioCrearEntrada,
)
from dependencies import UsuarioServiceDep
from model.rol import (
    PERMISO_GESTIONAR_USUARIOS, PERMISO_CONSULTAR_CLIENTES,
    PERMISO_REGISTRAR_CLIENTES,
)

router = APIRouter(prefix="/usuarios", tags=["administración de usuarios"])


@router.get("", response_model=list[UsuarioAdminSalida])
@protected(permiso=PERMISO_CONSULTAR_CLIENTES)
def listar_usuarios(
    servicio: UsuarioServiceDep,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
):
    return servicio.listar(offset, limit)


@router.get("/{usuario_id}", response_model=UsuarioAdminSalida)
@protected(permiso=PERMISO_CONSULTAR_CLIENTES)
def obtener_usuario(usuario_id: int, servicio: UsuarioServiceDep):
    return servicio.obtener(usuario_id)


@router.post("/clientes", response_model=UsuarioAdminSalida, status_code=201)
@protected(permiso=PERMISO_REGISTRAR_CLIENTES)
def crear_cliente(datos: RegistroEntrada, servicio: UsuarioServiceDep):
    return servicio.crear_cliente(**datos.model_dump())


@router.post("", response_model=UsuarioAdminSalida, status_code=201)
@protected(permiso=PERMISO_GESTIONAR_USUARIOS)
def crear_usuario(
    datos: UsuarioCrearEntrada,
    servicio: UsuarioServiceDep,
):
    return servicio.crear(
        nombre=datos.nombre,
        apellido=datos.apellido,
        celular=datos.celular,
        email=datos.email,
        contrasena=datos.contrasena,
        roles_ids=datos.roles_ids,
    )


@router.patch("/{usuario_id}", response_model=UsuarioAdminSalida)
@protected(permiso=PERMISO_GESTIONAR_USUARIOS)
def actualizar_usuario(
    usuario_id: int,
    datos: UsuarioActualizarEntrada,
    servicio: UsuarioServiceDep,
):
    return servicio.actualizar(
        usuario_id,
        nombre=datos.nombre,
        apellido=datos.apellido,
        celular=datos.celular,
        email=datos.email,
        contrasena=datos.contrasena,
        roles_ids=datos.roles_ids,
    )


@router.delete("/{usuario_id}", status_code=204)
@protected(permiso=PERMISO_GESTIONAR_USUARIOS)
def eliminar_usuario(usuario_id: int, servicio: UsuarioServiceDep):
    servicio.eliminar(usuario_id)


@router.post("/{usuario_id}/roles/{rol_id}", response_model=UsuarioAdminSalida)
@protected(permiso=PERMISO_GESTIONAR_USUARIOS)
def asignar_rol(
    usuario_id: int,
    rol_id: int,
    servicio: UsuarioServiceDep,
):
    return servicio.asignar_rol(usuario_id, rol_id)


@router.delete("/{usuario_id}/roles/{rol_id}", response_model=UsuarioAdminSalida)
@protected(permiso=PERMISO_GESTIONAR_USUARIOS)
def quitar_rol(
    usuario_id: int,
    rol_id: int,
    servicio: UsuarioServiceDep,
):
    return servicio.quitar_rol(usuario_id, rol_id)
