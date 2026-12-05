from datetime import time
from decimal import Decimal

from sqlalchemy.orm import Session

from model.rol import (
    PERMISO_GESTIONAR_FRANJAS,
    PERMISO_GESTIONAR_PERMISOS,
    PERMISO_GESTIONAR_ROLES,
    PERMISO_GESTIONAR_TIPOS_CORTES,
    PERMISO_GESTIONAR_TURNOS,
    PERMISO_GESTIONAR_USUARIOS,
    PERMISO_TURNOS_PROPIOS,
    PERMISO_CONSULTAR_CLIENTES,
    PERMISO_REGISTRAR_CLIENTES,
    PERMISOS_BASE,
    ROL_ADMIN,
    ROL_CLIENTE,
    ROL_RECEPCIONISTA,
    ROLES_BASE,
)
from model.tipos import Genero
from model.usuario import Usuario
from repositories.franjas import FranjaRepository
from repositories.permisos import PermisoRepository
from repositories.roles import RolRepository
from repositories.tipos_cortes import TipoCorteRepository
from repositories.usuarios import UsuarioRepository
from utils.configuracion import configuracion
from utils.contrasenas import hashear_contrasena
from utils.emails import normalizar_email

HORAS_MANANA = (
    time(9, 30),
    time(10, 0),
    time(10, 30),
    time(11, 0),
    time(11, 30),
    time(12, 0),
    time(12, 30),
)
HORAS_TARDE = (
    time(16, 30),
    time(17, 0),
    time(17, 30),
    time(18, 0),
    time(18, 30),
    time(19, 0),
    time(19, 30),
)
DIAS_ATENCION = (2, 3, 4, 5, 6)  # martes a sábado

DESCRIPCIONES_PERMISOS = {
    PERMISO_TURNOS_PROPIOS: "Reservar, confirmar y cancelar turnos propios.",
    PERMISO_GESTIONAR_TURNOS: "Ver la agenda y gestionar los turnos.",
    PERMISO_GESTIONAR_FRANJAS: "Habilitar o deshabilitar franjas horarias.",
    PERMISO_GESTIONAR_USUARIOS: "Administrar usuarios y sus roles.",
    PERMISO_GESTIONAR_ROLES: "Administrar roles y sus permisos.",
    PERMISO_GESTIONAR_PERMISOS: "Administrar el catálogo de permisos.",
    PERMISO_CONSULTAR_CLIENTES: "Consultar datos de clientes.",
    PERMISO_REGISTRAR_CLIENTES: "Dar de alta clientes sin elegir roles.",
    PERMISO_GESTIONAR_TIPOS_CORTES: "Administrar los tipos de corte y sus precios.",
}

DESCRIPCIONES_ROLES = {
    ROL_CLIENTE: "Cliente de la barbería.",
    ROL_ADMIN: "Administrador de la barbería.",
    ROL_RECEPCIONISTA: "Recepción: clientes y turnos presenciales.",
}

PERMISOS_POR_ROL = {
    ROL_CLIENTE: (PERMISO_TURNOS_PROPIOS,),
    ROL_ADMIN: PERMISOS_BASE,
    ROL_RECEPCIONISTA: (
        PERMISO_GESTIONAR_TURNOS,
        PERMISO_CONSULTAR_CLIENTES,
        PERMISO_REGISTRAR_CLIENTES,
    ),
}


def sembrar_roles_y_permisos(sesion: Session) -> None:
    repo_permisos = PermisoRepository(sesion)
    repo_roles = RolRepository(sesion)

    permisos = {}
    for nombre in PERMISOS_BASE:
        permiso = repo_permisos.obtener_por_nombre(nombre)
        if permiso is None:
            permiso = repo_permisos.crear(
                nombre=nombre,
                descripcion=DESCRIPCIONES_PERMISOS.get(nombre),
            )
        permisos[nombre] = permiso

    for nombre_rol in ROLES_BASE:
        rol = repo_roles.obtener_por_nombre(nombre_rol)
        if rol is None:
            rol = repo_roles.crear(
                nombre=nombre_rol,
                descripcion=DESCRIPCIONES_ROLES.get(nombre_rol),
            )
        for nombre_permiso in PERMISOS_POR_ROL[nombre_rol]:
            repo_roles.asignar_permiso(rol, permisos[nombre_permiso])


def sembrar_franjas(sesion: Session) -> int:
    repo = FranjaRepository(sesion)
    creadas = 0
    for dia in DIAS_ATENCION:
        for hora in HORAS_MANANA + HORAS_TARDE:
            if repo.obtener_por_dia_y_hora(dia, hora) is None:
                repo.crear(dia=dia, hora=hora)
                creadas += 1
    return creadas


def sembrar_tipos_cortes(sesion: Session) -> int:
    repo = TipoCorteRepository(sesion)
    creados = 0
    if repo.obtener_por_nombre("Corte de pelo + barba") is None:
        repo.crear(
            nombre="Corte de pelo + barba",
            precio=Decimal("12000.00"),
            genero=Genero.UNISEX,
        )
        creados += 1
    return creados


def sembrar_admin(
    sesion: Session,
    *,
    email: str,
    contrasena: str,
    nombre: str,
    apellido: str,
    celular: str,
) -> Usuario:
    email = normalizar_email(email)
    if len(contrasena) < 8:
        raise ValueError(
            "La contraseña del administrador debe tener al menos 8 caracteres."
        )

    repo_usuarios = UsuarioRepository(sesion)
    repo_roles = RolRepository(sesion)
    rol_admin = repo_roles.obtener_por_nombre(ROL_ADMIN)
    if rol_admin is None:
        raise RuntimeError(
            "Falta el rol admin. Ejecutá primero el sembrado de roles y permisos."
        )

    usuario = repo_usuarios.obtener_por_email(email)
    administradores = repo_usuarios.listar_administradores()
    if len(administradores) > 1 or any(
        usuario is None or admin.id != usuario.id for admin in administradores
    ):
        raise ValueError(
            "Ya existe un dueño distinto. El seed no crea ni transfiere un segundo administrador."
        )
    hash_contrasena = hashear_contrasena(contrasena)
    if usuario is None:
        usuario = repo_usuarios.crear(
            nombre=nombre,
            apellido=apellido,
            celular=celular,
            email=email,
            contrasena_hash=hash_contrasena,
            roles=[rol_admin],
        )
    else:
        repo_usuarios.actualizar(
            usuario,
            nombre=nombre,
            apellido=apellido,
            celular=celular,
            contrasena_hash=hash_contrasena,
        )
        repo_usuarios.asignar_rol(usuario, rol_admin)
    return usuario


def sembrar_todo(sesion: Session) -> dict[str, object]:
    sembrar_roles_y_permisos(sesion)
    franjas_creadas = sembrar_franjas(sesion)
    tipos_cortes_creados = sembrar_tipos_cortes(sesion)

    admin = None
    if configuracion.admin_email and configuracion.admin_contrasena:
        admin = sembrar_admin(
            sesion,
            email=configuracion.admin_email,
            contrasena=configuracion.admin_contrasena,
            nombre=configuracion.admin_nombre,
            apellido=configuracion.admin_apellido,
            celular=configuracion.admin_celular,
        )

    sesion.commit()
    return {
        "franjas_creadas": franjas_creadas,
        "tipos_cortes_creados": tipos_cortes_creados,
        "admin": admin.email if admin is not None else None,
    }
