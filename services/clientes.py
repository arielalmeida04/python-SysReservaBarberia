from model.cliente import Cliente
from model.usuario import Usuario
from model.rol import PERMISO_CONSULTAR_CLIENTES, PERMISO_REGISTRAR_CLIENTES
from repositories.clientes import ClienteRepository
from repositories.usuarios import UsuarioRepository
from repositories.transacciones import transaccion
from services.autenticacion import AutenticacionService
from utils.emails import normalizar_email
from utils.errores import ErrorApi


class ClienteService:
    def __init__(self, clientes: ClienteRepository, usuarios: UsuarioRepository):
        self.clientes = clientes
        self.usuarios = usuarios

    def listar(self, actor: Usuario, offset: int, limit: int) -> list[Cliente]:
        AutenticacionService.exigir_permiso(actor, PERMISO_CONSULTAR_CLIENTES)
        return self.clientes.listar(offset, limit)

    def obtener(self, actor: Usuario, cliente_id: int) -> Cliente:
        AutenticacionService.exigir_permiso(actor, PERMISO_CONSULTAR_CLIENTES)
        cliente = self.clientes.obtener_por_id(cliente_id)
        if cliente is not None:
            cuenta = self.usuarios.obtener_por_email(cliente.email)
            if cuenta is not None and self.usuarios.obtener_cliente_por_id(cuenta.id) is None:
                cliente = None
        if cliente is None:
            raise ErrorApi(404, "cliente_no_encontrado", "El cliente no existe.")
        return cliente

    def crear(self, actor: Usuario, *, nombre: str, celular: str, email: str) -> Cliente:
        AutenticacionService.exigir_permiso(actor, PERMISO_REGISTRAR_CLIENTES)
        email = normalizar_email(email)
        with transaccion(self.clientes.sesion):
            if self.clientes.obtener_por_email(email) is not None or self.usuarios.obtener_por_email(email) is not None:
                raise ErrorApi(409, "contacto_existente", "El contacto ya existe. Consultá el listado de clientes.")
            return self.clientes.obtener_o_crear(nombre=nombre, celular=celular, email=email)
