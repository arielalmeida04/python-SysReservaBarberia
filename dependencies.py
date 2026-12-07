from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from model.usuario import Usuario
from repositories.database import obtener_sesion
from repositories.franjas import FranjaRepository
from repositories.permisos import PermisoRepository
from repositories.roles import RolRepository
from repositories.turnos import TurnoRepository
from repositories.tipos_cortes import TipoCorteRepository
from repositories.usuarios import UsuarioRepository
from repositories.clientes import ClienteRepository
from repositories.limites_publicos import LimitePublicoRepository
from services.autenticacion import AutenticacionService
from services.cancelacion_turnos import CancelacionTurnoService
from services.consulta_turnos import ConsultaTurnosService
from services.correo import CorreoService
from services.disponibilidad import DisponibilidadService
from services.franjas import FranjaService
from services.jwt import JWTService
from services.permisos import PermisoService
from services.reservas import ReservaService
from services.roles import RolService
from services.turnos import TurnoService
from services.tipos_cortes import TipoCorteService
from services.usuarios import UsuarioService
from services.verificacion_turnos import VerificacionTurnoService
from services.clientes import ClienteService
from services.limites_publicos import LimitesPublicosService
from services.reservas_publicas import ReservasPublicasService
from utils.errores import ErrorApi

SessionDep = Annotated[Session, Depends(obtener_sesion)]


def obtener_usuario_actual(request: Request) -> Usuario:
    """Recupera la cuenta autenticada por la dependencia global de JWT."""
    usuario = getattr(request.state, "usuario", None)
    if usuario is None:
        raise ErrorApi(
            401, "no_autenticado", "Se requiere una sesión válida.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return usuario


UsuarioActualDep = Annotated[Usuario, Depends(obtener_usuario_actual)]


def obtener_repositorio_usuarios(sesion: SessionDep) -> UsuarioRepository:
    return UsuarioRepository(sesion)


def obtener_repositorio_clientes(sesion: SessionDep) -> ClienteRepository:
    return ClienteRepository(sesion)


ClienteRepositoryDep = Annotated[ClienteRepository, Depends(obtener_repositorio_clientes)]


def obtener_repositorio_roles(sesion: SessionDep) -> RolRepository:
    return RolRepository(sesion)


def obtener_repositorio_permisos(sesion: SessionDep) -> PermisoRepository:
    return PermisoRepository(sesion)


def obtener_repositorio_franjas(sesion: SessionDep) -> FranjaRepository:
    return FranjaRepository(sesion)


def obtener_repositorio_turnos(sesion: SessionDep) -> TurnoRepository:
    return TurnoRepository(sesion)


def obtener_repositorio_tipos_cortes(sesion: SessionDep) -> TipoCorteRepository:
    return TipoCorteRepository(sesion)


UsuarioRepositoryDep = Annotated[
    UsuarioRepository, Depends(obtener_repositorio_usuarios)
]
RolRepositoryDep = Annotated[RolRepository, Depends(obtener_repositorio_roles)]
PermisoRepositoryDep = Annotated[
    PermisoRepository, Depends(obtener_repositorio_permisos)
]
FranjaRepositoryDep = Annotated[
    FranjaRepository, Depends(obtener_repositorio_franjas)
]
TurnoRepositoryDep = Annotated[
    TurnoRepository, Depends(obtener_repositorio_turnos)
]
TipoCorteRepositoryDep = Annotated[
    TipoCorteRepository, Depends(obtener_repositorio_tipos_cortes)
]


def obtener_servicio_jwt() -> JWTService:
    return JWTService()


def obtener_servicio_correo() -> CorreoService:
    return CorreoService()


JWTServiceDep = Annotated[JWTService, Depends(obtener_servicio_jwt)]
CorreoServiceDep = Annotated[CorreoService, Depends(obtener_servicio_correo)]


def obtener_servicio_autenticacion(
    usuarios: UsuarioRepositoryDep,
    roles: RolRepositoryDep,
    jwt: JWTServiceDep,
    clientes: ClienteRepositoryDep,
) -> AutenticacionService:
    return AutenticacionService(usuarios, roles, jwt, clientes)


def obtener_servicio_usuarios(
    usuarios: UsuarioRepositoryDep,
    roles: RolRepositoryDep,
    actor: UsuarioActualDep,
    clientes: ClienteRepositoryDep,
) -> UsuarioService:
    return UsuarioService(usuarios, roles, actor, clientes)


def obtener_servicio_roles(
    roles: RolRepositoryDep,
    permisos: PermisoRepositoryDep,
    actor: UsuarioActualDep,
) -> RolService:
    return RolService(roles, permisos, actor)


def obtener_servicio_permisos(
    permisos: PermisoRepositoryDep,
    actor: UsuarioActualDep,
) -> PermisoService:
    return PermisoService(permisos, actor)


def obtener_servicio_franjas(
    franjas: FranjaRepositoryDep,
) -> FranjaService:
    return FranjaService(franjas)


def obtener_servicio_tipos_cortes(
    tipos_cortes: TipoCorteRepositoryDep,
) -> TipoCorteService:
    return TipoCorteService(tipos_cortes)


def obtener_servicio_disponibilidad(
    franjas: FranjaRepositoryDep,
    turnos: TurnoRepositoryDep,
) -> DisponibilidadService:
    return DisponibilidadService(franjas, turnos)


def obtener_servicio_reservas(
    turnos: TurnoRepositoryDep,
    franjas: FranjaRepositoryDep,
    tipos_cortes: TipoCorteRepositoryDep,
    usuarios: UsuarioRepositoryDep,
    correo: CorreoServiceDep,
    clientes: ClienteRepositoryDep,
) -> ReservaService:
    return ReservaService(turnos, franjas, tipos_cortes, usuarios, correo, clientes)


def obtener_servicio_verificacion_turnos(
    turnos: TurnoRepositoryDep,
    correo: CorreoServiceDep,
) -> VerificacionTurnoService:
    return VerificacionTurnoService(turnos, correo)


def obtener_servicio_cancelacion_turnos(
    turnos: TurnoRepositoryDep,
) -> CancelacionTurnoService:
    return CancelacionTurnoService(turnos)


def obtener_servicio_consulta_turnos(
    turnos: TurnoRepositoryDep,
) -> ConsultaTurnosService:
    return ConsultaTurnosService(turnos)


ReservaServiceDep = Annotated[ReservaService, Depends(obtener_servicio_reservas)]
VerificacionTurnoServiceDep = Annotated[
    VerificacionTurnoService, Depends(obtener_servicio_verificacion_turnos)
]
CancelacionTurnoServiceDep = Annotated[
    CancelacionTurnoService, Depends(obtener_servicio_cancelacion_turnos)
]
ConsultaTurnosServiceDep = Annotated[
    ConsultaTurnosService, Depends(obtener_servicio_consulta_turnos)
]


def obtener_servicio_turnos(
    reservas: ReservaServiceDep,
    verificacion: VerificacionTurnoServiceDep,
    cancelacion: CancelacionTurnoServiceDep,
    consulta: ConsultaTurnosServiceDep,
) -> TurnoService:
    return TurnoService(reservas, verificacion, cancelacion, consulta)


AutenticacionServiceDep = Annotated[
    AutenticacionService, Depends(obtener_servicio_autenticacion)
]
UsuarioServiceDep = Annotated[UsuarioService, Depends(obtener_servicio_usuarios)]
RolServiceDep = Annotated[RolService, Depends(obtener_servicio_roles)]
PermisoServiceDep = Annotated[PermisoService, Depends(obtener_servicio_permisos)]
FranjaServiceDep = Annotated[FranjaService, Depends(obtener_servicio_franjas)]
TipoCorteServiceDep = Annotated[
    TipoCorteService, Depends(obtener_servicio_tipos_cortes)
]
DisponibilidadServiceDep = Annotated[
    DisponibilidadService, Depends(obtener_servicio_disponibilidad)
]
TurnoServiceDep = Annotated[TurnoService, Depends(obtener_servicio_turnos)]


def obtener_servicio_clientes(clientes: ClienteRepositoryDep, usuarios: UsuarioRepositoryDep) -> ClienteService:
    return ClienteService(clientes, usuarios)


def obtener_limites_publicos(sesion: SessionDep) -> LimitesPublicosService:
    return LimitesPublicosService(LimitePublicoRepository(sesion))


ClienteServiceDep = Annotated[ClienteService, Depends(obtener_servicio_clientes)]
LimitesPublicosServiceDep = Annotated[LimitesPublicosService, Depends(obtener_limites_publicos)]


def obtener_reservas_publicas(
    turnos: TurnoRepositoryDep, reservas: ReservaServiceDep,
    verificacion: VerificacionTurnoServiceDep, limites: LimitesPublicosServiceDep,
) -> ReservasPublicasService:
    return ReservasPublicasService(turnos, reservas, verificacion, limites)


ReservasPublicasServiceDep = Annotated[ReservasPublicasService, Depends(obtener_reservas_publicas)]
