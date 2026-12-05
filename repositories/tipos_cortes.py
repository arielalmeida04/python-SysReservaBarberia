from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from model.tipo_corte import TipoCorte
from model.tipos import Genero


class TipoCorteRepository:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def listar(self) -> list[TipoCorte]:
        return list(
            self.sesion.scalars(select(TipoCorte).order_by(TipoCorte.id))
        )

    def obtener_por_id(
        self, tipo_corte_id: int, *, bloquear: bool = False
    ) -> TipoCorte | None:
        consulta = select(TipoCorte).where(TipoCorte.id == tipo_corte_id)
        if bloquear:
            consulta = consulta.with_for_update()
        return self.sesion.scalar(consulta)

    def obtener_por_nombre(self, nombre: str) -> TipoCorte | None:
        return self.sesion.scalar(
            select(TipoCorte).where(TipoCorte.nombre == nombre)
        )

    def crear(
        self,
        *,
        nombre: str,
        precio: Decimal,
        genero: Genero,
    ) -> TipoCorte:
        tipo_corte = TipoCorte(
            nombre=nombre,
            precio=precio,
            genero=genero,
        )
        self.sesion.add(tipo_corte)
        self.sesion.flush()
        return tipo_corte

    def actualizar(
        self,
        tipo_corte: TipoCorte,
        *,
        nombre: str | None = None,
        precio: Decimal | None = None,
        genero: Genero | None = None,
    ) -> TipoCorte:
        if nombre is not None:
            tipo_corte.nombre = nombre
        if precio is not None:
            tipo_corte.precio = precio
        if genero is not None:
            tipo_corte.genero = genero
        self.sesion.flush()
        return tipo_corte

    def eliminar(self, tipo_corte: TipoCorte) -> None:
        self.sesion.delete(tipo_corte)
        self.sesion.flush()
