"""Esquema inicial del sistema de reservas con RBAC.

Revision ID: 0001_esquema_inicial
Revises:
Create Date: 2026-11-27
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_esquema_inicial"
down_revision = None
branch_labels = None
depends_on = None

CONDICION_ACTIVOS = (
    "estado IN ('pendiente', 'confirmado', 'cancelacion_solicitada')"
)


def upgrade() -> None:
    op.create_table(
        "usuario",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("apellido", sa.String(length=80), nullable=False),
        sa.Column("celular", sa.String(length=30), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("contrasena_hash", sa.String(length=255), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_usuario_email"),
    )

    op.create_table(
        "franja_horaria",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dia", sa.Integer(), nullable=False),
        sa.Column("hora", sa.Time(), nullable=False),
        sa.Column(
            "habilitada",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.CheckConstraint(
            "dia BETWEEN 1 AND 7", name="ck_franja_horaria_dia"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "dia", "hora", name="uq_franja_horaria_dia_hora"
        ),
    )

    op.create_table(
        "turno",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("franja_horaria_id", sa.Integer(), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("estado", sa.String(length=30), nullable=False),
        sa.Column(
            "codigo_verificacion_hash", sa.String(length=64), nullable=True
        ),
        sa.Column(
            "intentos_codigo",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "ultimo_envio_codigo_en",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("vence_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("detalle", sa.String(length=500), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "estado IN ('pendiente', 'confirmado', 'cancelacion_solicitada', "
            "'cancelado', 'vencido')",
            name="ck_turno_estado",
        ),
        sa.CheckConstraint(
            "intentos_codigo >= 0", name="ck_turno_intentos"
        ),
        sa.ForeignKeyConstraint(
            ["franja_horaria_id"],
            ["franja_horaria.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"], ["usuario.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_turno_fecha", "turno", ["fecha"], unique=False)
    op.create_index(
        "ix_turno_usuario_estado",
        "turno",
        ["usuario_id", "estado"],
        unique=False,
    )
    op.create_index(
        "uq_turno_fecha_franja_activo",
        "turno",
        ["fecha", "franja_horaria_id"],
        unique=True,
        sqlite_where=sa.text(CONDICION_ACTIVOS),
        postgresql_where=sa.text(CONDICION_ACTIVOS),
    )

    op.create_table(
        "rol",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=50), nullable=False),
        sa.Column("descripcion", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nombre", name="uq_rol_nombre"),
    )

    op.create_table(
        "permiso",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nombre", sa.String(length=80), nullable=False),
        sa.Column("descripcion", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nombre", name="uq_permiso_nombre"),
    )

    op.create_table(
        "usuario_rol",
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("rol_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["usuario_id"], ["usuario.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["rol_id"], ["rol.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("usuario_id", "rol_id"),
    )

    op.create_table(
        "rol_permiso",
        sa.Column("rol_id", sa.Integer(), nullable=False),
        sa.Column("permiso_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["rol_id"], ["rol.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["permiso_id"], ["permiso.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("rol_id", "permiso_id"),
    )


def downgrade() -> None:
    op.drop_table("rol_permiso")
    op.drop_table("usuario_rol")
    op.drop_table("permiso")
    op.drop_table("rol")
    op.drop_index("uq_turno_fecha_franja_activo", table_name="turno")
    op.drop_index("ix_turno_usuario_estado", table_name="turno")
    op.drop_index("ix_turno_fecha", table_name="turno")
    op.drop_table("turno")
    op.drop_table("franja_horaria")
    op.drop_table("usuario")
