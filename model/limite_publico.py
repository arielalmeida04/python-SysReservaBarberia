from datetime import datetime

from sqlalchemy import CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from model.base import Base
from model.tipos import FechaHoraUTC


class LimitePublico(Base):
    __tablename__ = "limite_publico"
    __table_args__ = (CheckConstraint("cantidad >= 0", name="ck_limite_cantidad"),)

    clave: Mapped[str] = mapped_column(String(64), primary_key=True)
    inicio: Mapped[datetime] = mapped_column(FechaHoraUTC, nullable=False)
    cantidad: Mapped[int] = mapped_column(Integer, nullable=False)
