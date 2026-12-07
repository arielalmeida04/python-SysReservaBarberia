from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from model.cliente import Cliente
from model.usuario import Usuario
from model.rol import Rol, Permiso, ROL_ADMIN, ROL_CLIENTE, PERMISO_TURNOS_PROPIOS


class ClienteRepository:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def obtener_por_email(self, email: str, *, bloquear: bool = False) -> Cliente | None:
        consulta = select(Cliente).where(Cliente.email == email)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta.execution_options(populate_existing=True))

    def obtener_por_id(self, cliente_id: int, *, bloquear: bool = False) -> Cliente | None:
        consulta = select(Cliente).where(Cliente.id == cliente_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta.execution_options(populate_existing=True))

    def obtener_o_crear(self, *, email: str, nombre: str, celular: str) -> Cliente:
        cliente = self.obtener_por_email(email, bloquear=True)
        if cliente is None:
            try:
                # La unicidad resuelve dos altas simultáneas; el savepoint
                # preserva la transacción de reserva al perder esa carrera.
                with self.sesion.begin_nested():
                    cliente = Cliente(email=email, nombre=nombre, celular=celular)
                    self.sesion.add(cliente)
                    self.sesion.flush()
            except IntegrityError:
                cliente = self.obtener_por_email(email, bloquear=True)
                if cliente is None:
                    raise
        return cliente

    def listar(self, offset: int, limit: int) -> list[Cliente]:
        # Contactos sin cuenta y cuentas de cliente sin funciones de personal.
        cuenta_personal = select(Usuario.id).where(
            Usuario.email == Cliente.email,
            (~Usuario.roles.any(Rol.nombre == ROL_CLIENTE))
            | Usuario.roles.any(Rol.nombre == ROL_ADMIN)
            | Usuario.roles.any(Rol.permisos.any(Permiso.nombre != PERMISO_TURNOS_PROPIOS)),
        ).exists()
        return list(self.sesion.scalars(
            select(Cliente).where(~cuenta_personal).order_by(Cliente.id).offset(offset).limit(limit)
        ))
