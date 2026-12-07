from datetime import date, datetime, time, timedelta, timezone
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, MetaData, select, text, inspect
from sqlalchemy.orm import sessionmaker

from main import app
from repositories.database import obtener_sesion
from tests.conftest import RAIZ, URL_BASE
from utils.contrasenas import hashear_contrasena


def test_migracion_preserva_cuentas_roles_todos_los_estados_e_historial():
    esquema = "pytest_migracion_" + uuid4().hex[:12]
    motor_admin = create_engine(URL_BASE)
    motor = create_engine(URL_BASE, connect_args={"options": f"-c search_path={esquema} -c timezone=UTC"})
    config = Config(str(RAIZ / "alembic.ini"))
    config.attributes["sqlalchemy_url"] = URL_BASE.render_as_string(hide_password=False)
    config.attributes["connect_args"] = {"options": f"-c search_path={esquema} -c timezone=UTC"}
    ahora = datetime.now(timezone.utc)
    estados = ["pendiente", "confirmado", "cancelacion_solicitada", "cancelado", "vencido"]
    try:
        with motor_admin.begin() as conexion:
            conexion.execute(text(f'CREATE SCHEMA "{esquema}"'))
        command.upgrade(config, "0002_tipos_cortes")
        antes = MetaData()
        antes.reflect(bind=motor)
        with motor.begin() as conexion:
            conexion.execute(antes.tables["usuario"].insert(), [
                dict(id=1, nombre="Ana", apellido="Histórica", celular="3435550303", email="historica@example.com", contrasena_hash=hashear_contrasena("ClaveMigracion123"), creado_en=ahora),
                dict(id=2, nombre="Dueño", apellido="Anterior", celular="3435550404", email="dueno@example.com", contrasena_hash=hashear_contrasena("ClaveMigracion123"), creado_en=ahora),
            ])
            conexion.execute(antes.tables["rol"].insert(), [dict(id=1, nombre="cliente"), dict(id=2, nombre="admin")])
            conexion.execute(antes.tables["permiso"].insert(), dict(id=1, nombre="turnos_propios"))
            conexion.execute(antes.tables["rol_permiso"].insert(), dict(rol_id=1, permiso_id=1))
            conexion.execute(antes.tables["usuario_rol"].insert(), [dict(usuario_id=1, rol_id=1), dict(usuario_id=2, rol_id=2)])
            conexion.execute(antes.tables["franja_horaria"].insert(), dict(id=1, dia=2, hora=time(10), habilitada=True))
            conexion.execute(antes.tables["tipos_cortes"].insert(), dict(id=1, nombre="Servicio histórico", precio=12000, genero="UNISEX"))
            conexion.execute(antes.tables["turno"].insert(), [
                dict(id=i+1, usuario_id=1, franja_horaria_id=1, tipo_corte_id=1,
                     fecha=date(2020, 6, 2) + timedelta(weeks=i), estado=estado,
                     codigo_verificacion_hash="a"*64 if estado == "pendiente" else None,
                     intentos_codigo=2 if estado == "pendiente" else 0,
                     ultimo_envio_codigo_en=ahora, vence_en=ahora, creado_en=ahora, detalle="Conservar")
                for i, estado in enumerate(estados)
            ])
            originales = {nombre: conexion.execute(select(antes.tables[nombre]).order_by(*antes.tables[nombre].primary_key.columns)).all()
                          for nombre in ("usuario", "rol", "permiso", "usuario_rol", "rol_permiso", "turno")}
        command.upgrade(config, "head")
        command.upgrade(config, "head")  # una segunda ejecución no duplica la copia
        with motor.connect() as conexion:
            for nombre, filas in originales.items():
                # Selecciona solo las columnas previas: ninguna se pierde o cambia.
                assert conexion.execute(select(antes.tables[nombre]).order_by(*antes.tables[nombre].primary_key.columns)).all() == filas
            clientes = conexion.execute(text("SELECT nombre, email FROM cliente ORDER BY id")).all()
            assert set(clientes) == {("Ana Histórica", "historica@example.com"), ("Dueño Anterior", "dueno@example.com")}
            assert conexion.execute(text("SELECT count(*) FROM turno t JOIN cliente c ON c.id=t.cliente_id WHERE c.email='historica@example.com'")).scalar_one() == 5
            assert conexion.execute(text("SELECT count(*) FROM turno WHERE usuario_id=1")).scalar_one() == 5
        indice = next(i for i in inspect(motor).get_indexes("turno") if i["name"] == "uq_turno_fecha_franja_activo")
        assert indice["unique"] and "cancelacion_solicitada" in str(indice["dialect_options"]["postgresql_where"])
        assert not next(c for c in inspect(motor).get_columns("turno") if c["name"] == "cliente_id")["nullable"]

        fabrica = sessionmaker(bind=motor)
        def sesion_migrada():
            with fabrica() as sesion:
                yield sesion
        app.dependency_overrides[obtener_sesion] = sesion_migrada
        with TestClient(app) as cliente:
            login = cliente.post("/auth/login", json={"email": "historica@example.com", "contrasena": "ClaveMigracion123"})
            assert login.status_code == 200
            headers = {"Authorization": "Bearer " + login.json()["access_token"]}
            assert cliente.get("/auth/me", headers=headers).json()["permisos"] == ["turnos_propios"]
            historial = cliente.get("/mis-turnos", headers=headers).json()["historial"]
            assert len(historial) == 5
            login_dueno = cliente.post("/auth/login", json={"email": "dueno@example.com", "contrasena": "ClaveMigracion123"})
            headers_dueno = {"Authorization": "Bearer " + login_dueno.json()["access_token"]}
            assert cliente.get("/auth/me", headers=headers_dueno).json()["es_dueno"] is True
    finally:
        app.dependency_overrides.pop(obtener_sesion, None)
        motor.dispose()
        with motor_admin.begin() as conexion:
            conexion.execute(text(f'DROP SCHEMA IF EXISTS "{esquema}" CASCADE'))
        motor_admin.dispose()
