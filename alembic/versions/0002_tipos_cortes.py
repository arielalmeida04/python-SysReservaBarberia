"""Agrega el catálogo de tipos de corte y su relación con turno.

Revision ID: 0002_tipos_cortes
Revises: 0001_esquema_inicial
Create Date: 2026-12-04
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_tipos_cortes"
down_revision = "0001_esquema_inicial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tipos_cortes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("precio", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("genero", sa.String(length=20), nullable=False),
        sa.CheckConstraint("precio >= 0", name="ck_tipos_cortes_precio"),
        sa.CheckConstraint(
            "genero IN ('UNISEX', 'MASCULINO', 'FEMENINO')",
            name="ck_tipos_cortes_genero",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nombre", name="uq_tipos_cortes_nombre"),
    )

    op.add_column(
        "turno",
        sa.Column("tipo_corte_id", sa.Integer(), nullable=False),
    )
    op.create_foreign_key(
        "fk_turno_tipo_corte",
        "turno",
        "tipos_cortes",
        ["tipo_corte_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_turno_tipo_corte", "turno", type_="foreignkey")
    op.drop_column("turno", "tipo_corte_id")
    op.drop_table("tipos_cortes")
