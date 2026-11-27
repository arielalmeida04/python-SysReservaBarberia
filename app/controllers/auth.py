from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import obtener_sesion
from app.schemas.auth import (
    LoginEntrada,
    RegistroEntrada,
    TokenSalida,
    UsuarioSalida,
)
from app.services import autenticacion

router = APIRouter(prefix="/auth", tags=["autenticación"])


@router.post("/registro", response_model=UsuarioSalida, status_code=201)
def registrar(
    datos: RegistroEntrada,
    sesion: Session = Depends(obtener_sesion),
):
    return autenticacion.registrar_cliente(sesion, datos)


@router.post("/login", response_model=TokenSalida)
def iniciar_sesion(
    datos: LoginEntrada,
    sesion: Session = Depends(obtener_sesion),
):
    token, _expira = autenticacion.iniciar_sesion(
        sesion, datos.email, datos.contrasena
    )
    return TokenSalida(access_token=token)
