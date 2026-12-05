from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Enum as SAEnum,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from model.base import Base
from model.tipos import Genero

if TYPE_CHECKING:
    from model.turno import Turno


class TipoCorte(Base):
    __tablename__ = "tipos_cortes"
    __table_args__ = (
        UniqueConstraint("nombre", name="uq_tipos_cortes_nombre"),
        CheckConstraint("precio >= 0", name="ck_tipos_cortes_precio"),
        CheckConstraint(
            "genero IN ('UNISEX', 'MASCULINO', 'FEMENINO')",
            name="ck_tipos_cortes_genero",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80), nullable=False)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    genero: Mapped[Genero] = mapped_column(
        SAEnum(
            Genero,
            native_enum=False,
            length=20,
            create_constraint=False,
            validate_strings=True,
        ),
        nullable=False,
        default=Genero.UNISEX,
    )

    turnos: Mapped[list[Turno]] = relationship(back_populates="tipo_corte")
