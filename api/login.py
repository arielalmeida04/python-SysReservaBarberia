from fastapi import APIRouter

from model.esquemas.auth import (
    LoginEntrada,
    RegistroEntrada,
    TokenSalida,
    UsuarioSalida,
)
from dependencies import AutenticacionServiceDep

router = APIRouter(prefix="/auth", tags=["autenticación"])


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
