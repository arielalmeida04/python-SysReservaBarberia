from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from utils.configuracion import configuracion


def crear_engine(url: str, **opciones) -> Engine:
    """Crea el engine de PostgreSQL con zona horaria UTC y pool preventivo."""
    opciones_engine = {
        "pool_pre_ping": True,
        "pool_size": 5,
        "max_overflow": 10,
        "pool_recycle": 1800,
    }
    opciones_engine.update(opciones)

    opciones_conexion = {"options": "-c timezone=UTC"}
    opciones_conexion.update(opciones_engine.get("connect_args", {}))
    opciones_engine["connect_args"] = opciones_conexion

    return create_engine(url, **opciones_engine)


engine = crear_engine(configuracion.url_base_datos)
SesionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)


def obtener_sesion() -> Generator[Session, None, None]:
    sesion = SesionLocal()
    try:
        yield sesion
    finally:
        sesion.close()
