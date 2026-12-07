from fastapi import APIRouter

from api.middlewares.protected import protected

from model.esquemas.auth import (
    LoginEntrada,
    RegistroEntrada,
    TokenSalida,
    UsuarioSalida,
    UsuarioActualSalida,
)
from dependencies import AutenticacionServiceDep, UsuarioActualDep

router = APIRouter(prefix="/auth", tags=["autenticación"])


@router.get("/me", response_model=UsuarioActualSalida)
@protected
def consultar_usuario_actual(
    usuario: UsuarioActualDep,
    servicio: AutenticacionServiceDep,
):
    return UsuarioActualSalida(
        **UsuarioSalida.model_validate(usuario).model_dump(),
        es_dueno=servicio.es_dueno(usuario),
        permisos=servicio.permisos_efectivos(usuario),
    )


@router.post("/registro", response_model=UsuarioSalida, status_code=201)
def registrar(
    datos: RegistroEntrada,
    servicio: AutenticacionServiceDep,
):
    return servicio.registrar_cliente(
        nombre=datos.nombre,
        apellido=datos.apellido,
        celular=datos.celular,
        email=datos.email,
        contrasena=datos.contrasena,
    )


@router.post("/login", response_model=TokenSalida)
def iniciar_sesion(
    datos: LoginEntrada,
    servicio: AutenticacionServiceDep,
):
    token, _expira = servicio.iniciar_sesion(datos.email, datos.contrasena)
    return TokenSalida(access_token=token)
