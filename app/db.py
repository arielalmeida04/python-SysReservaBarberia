from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import configuracion


class Base(DeclarativeBase):
    pass


def crear_engine(url: str, **opciones) -> Engine:
    """Crea un engine portable. En SQLite habilita claves foráneas y timeout."""
    opciones_engine = dict(opciones)
    if url.startswith("sqlite"):
        opciones_engine.setdefault(
            "connect_args", {"check_same_thread": False, "timeout": 30}
        )

    motor = create_engine(url, pool_pre_ping=True, **opciones_engine)

    if url.startswith("sqlite"):

        @event.listens_for(motor, "connect")
        def _habilitar_claves_foraneas(conexion, _registro):
            cursor = conexion.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return motor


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
