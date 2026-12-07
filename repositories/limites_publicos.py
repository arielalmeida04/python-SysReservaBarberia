from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from model.limite_publico import LimitePublico


class LimitePublicoRepository:
    def __init__(self, sesion: Session):
        self.sesion = sesion

    def bloquear_o_crear(self, clave: str, ahora: datetime) -> LimitePublico:
        consulta = select(LimitePublico).where(LimitePublico.clave == clave).with_for_update()
        fila = self.sesion.scalar(consulta.execution_options(populate_existing=True))
        if fila is None:
            try:
                with self.sesion.begin_nested():
                    fila = LimitePublico(clave=clave, inicio=ahora, cantidad=0)
                    self.sesion.add(fila)
                    self.sesion.flush()
            except IntegrityError:
                fila = self.sesion.scalar(consulta.execution_options(populate_existing=True))
                if fila is None:
                    raise
        return fila
