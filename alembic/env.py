from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from model.base import Base
from utils.configuracion import configuracion

# Registra todos los modelos en Base.metadata.
import model  # noqa: F401,E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# La URL sale de la configuración, salvo que un test indique otra.
url = config.attributes.get("sqlalchemy_url", configuracion.url_base_datos)
config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    opciones = {"poolclass": pool.NullPool}
    if "connect_args" in config.attributes:
        opciones["connect_args"] = config.attributes["connect_args"]
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        **opciones,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
