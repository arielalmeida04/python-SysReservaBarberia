from decimal import Decimal

from sqlalchemy.exc import IntegrityError

from model.tipo_corte import TipoCorte
from model.tipos import Genero
from model.usuario import Usuario
from repositories.tipos_cortes import TipoCorteRepository
from repositories.transacciones import transaccion
from services.autenticacion import AutenticacionService
from utils.errores import ErrorApi


class TipoCorteService:
    def __init__(self, tipos_cortes: TipoCorteRepository):
        self.tipos_cortes = tipos_cortes

    def listar(self) -> list[TipoCorte]:
        return self.tipos_cortes.listar()

    def obtener(self, tipo_corte_id: int) -> TipoCorte:
        tipo_corte = self.tipos_cortes.obtener_por_id(tipo_corte_id)
        if tipo_corte is None:
            raise ErrorApi(
                404,
                "tipo_corte_no_encontrado",
                "El tipo de corte no existe.",
            )
        return tipo_corte

    def _validar_nombre_unico(
        self, nombre: str, tipo_corte_id: int | None = None
    ) -> None:
        existente = self.tipos_cortes.obtener_por_nombre(nombre)
        if existente is not None and existente.id != tipo_corte_id:
            raise ErrorApi(
                409,
                "tipo_corte_duplicado",
                "Ya existe un tipo de corte con ese nombre.",
            )

    def crear(
        self,
        actor: Usuario,
        *,
        nombre: str,
        precio: Decimal,
        genero: Genero,
    ) -> TipoCorte:
        AutenticacionService.exigir_dueno(actor)
        self._validar_nombre_unico(nombre)
        try:
            with transaccion(self.tipos_cortes.sesion):
                tipo_corte = self.tipos_cortes.crear(
                    nombre=nombre,
                    precio=precio,
                    genero=genero,
                )
        except IntegrityError:
            raise ErrorApi(
                409,
                "tipo_corte_duplicado",
                "Ya existe un tipo de corte con ese nombre.",
            )
        return tipo_corte

    def actualizar(
        self,
        actor: Usuario,
        tipo_corte_id: int,
        *,
        nombre: str | None = None,
        precio: Decimal | None = None,
        genero: Genero | None = None,
    ) -> TipoCorte:
        AutenticacionService.exigir_dueno(actor)
        tipo_corte = self.obtener(tipo_corte_id)
        if nombre is not None:
            self._validar_nombre_unico(nombre, tipo_corte.id)
        try:
            with transaccion(self.tipos_cortes.sesion):
                self.tipos_cortes.actualizar(
                    tipo_corte,
                    nombre=nombre,
                    precio=precio,
                    genero=genero,
                )
        except IntegrityError:
            raise ErrorApi(
                409,
                "tipo_corte_duplicado",
                "Ya existe un tipo de corte con ese nombre.",
            )
        return tipo_corte

    def eliminar(self, actor: Usuario, tipo_corte_id: int) -> None:
        AutenticacionService.exigir_dueno(actor)
        tipo_corte = self.obtener(tipo_corte_id)
        try:
            with transaccion(self.tipos_cortes.sesion):
                self.tipos_cortes.eliminar(tipo_corte)
        except IntegrityError:
            raise ErrorApi(
                409,
                "tipo_corte_en_uso",
                "El tipo de corte tiene turnos asociados y no se puede eliminar.",
            )
