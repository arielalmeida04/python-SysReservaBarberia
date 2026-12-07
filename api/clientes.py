from fastapi import APIRouter, Query

from api.middlewares.protected import protected
from dependencies import ClienteServiceDep, UsuarioActualDep
from model.esquemas.publico import ContactoEntrada, ClienteContactoSalida
from model.rol import PERMISO_CONSULTAR_CLIENTES, PERMISO_REGISTRAR_CLIENTES

router = APIRouter(prefix="/clientes", tags=["contactos de clientes"])


@router.get("", response_model=list[ClienteContactoSalida])
@protected(permiso=PERMISO_CONSULTAR_CLIENTES)
def listar(servicio: ClienteServiceDep, actor: UsuarioActualDep, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200)):
    return servicio.listar(actor, offset, limit)


@router.post("", response_model=ClienteContactoSalida, status_code=201)
@protected(permiso=PERMISO_REGISTRAR_CLIENTES)
def crear(datos: ContactoEntrada, servicio: ClienteServiceDep, actor: UsuarioActualDep):
    return servicio.crear(actor, **datos.model_dump())
