"""Separa contactos de cuentas y habilita reservas públicas sin perder historial."""

from alembic import op
import sqlalchemy as sa

revision = "0003_clientes_reserva_publica"
down_revision = "0002_tipos_cortes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cliente",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(161), nullable=False),
        sa.Column("celular", sa.String(30), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("creado_en", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("email", name="uq_cliente_email"),
    )
    # Copia, sin modificar las cuentas ni los turnos existentes.
    op.execute(sa.text("""
        INSERT INTO cliente (nombre, celular, email, creado_en)
        SELECT trim(nombre || ' ' || apellido), celular, email, creado_en FROM usuario
    """))
    op.add_column("turno", sa.Column("cliente_id", sa.Integer(), nullable=True))
    op.execute(sa.text("""
        UPDATE turno SET cliente_id = cliente.id
        FROM usuario JOIN cliente ON cliente.email = usuario.email
        WHERE turno.usuario_id = usuario.id
    """))
    op.alter_column("turno", "cliente_id", nullable=False)
    op.create_foreign_key("fk_turno_cliente", "turno", "cliente", ["cliente_id"], ["id"], ondelete="RESTRICT")
    op.create_index("ix_turno_cliente_estado", "turno", ["cliente_id", "estado"])
    op.alter_column("turno", "usuario_id", nullable=True)
    for nombre, longitud in (
        ("referencia_publica_hash", 64), ("solicitud_hash", 64),
        ("nombre_contacto", 161), ("celular_contacto", 30), ("email_contacto", 254),
    ):
        op.add_column("turno", sa.Column(nombre, sa.String(longitud), nullable=True))
    op.create_unique_constraint("uq_turno_referencia_publica_hash", "turno", ["referencia_publica_hash"])
    op.add_column("turno", sa.Column("correo_enviado", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_table(
        "limite_publico",
        sa.Column("clave", sa.String(64), primary_key=True),
        sa.Column("inicio", sa.DateTime(timezone=True), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.CheckConstraint("cantidad >= 0", name="ck_limite_cantidad"),
    )


def downgrade() -> None:
    # Volver al esquema anterior descartaría clientes sin cuenta o sus turnos.
    # No se ofrece una reversión destructiva automática.
    raise RuntimeError("Esta migración conserva datos nuevos. Restaurá un respaldo verificado para revertirla.")
