from datetime import time

from sqlalchemy.exc import OperationalError

from app.config import configuracion
from app.db import SesionLocal
from app.repositories import franjas as repo_franjas
from app.services.autenticacion import crear_o_actualizar_admin

HORAS_MANANA = (
    time(9, 30),
    time(10, 0),
    time(10, 30),
    time(11, 0),
    time(11, 30),
    time(12, 0),
    time(12, 30),
)
HORAS_TARDE = (
    time(16, 30),
    time(17, 0),
    time(17, 30),
    time(18, 0),
    time(18, 30),
    time(19, 0),
    time(19, 30),
)
DIAS_ATENCION = (2, 3, 4, 5, 6)  # martes a sábado


def crear_franjas(sesion) -> int:
    creadas = 0
    for dia in DIAS_ATENCION:
        for hora in HORAS_MANANA + HORAS_TARDE:
            if repo_franjas.obtener_por_dia_y_hora(sesion, dia, hora) is None:
                repo_franjas.crear(sesion, dia=dia, hora=hora)
                creadas += 1
    sesion.commit()
    return creadas


def main() -> None:
    try:
        with SesionLocal() as sesion:
            creadas = crear_franjas(sesion)
            print(f"Franjas creadas: {creadas}")

            if configuracion.admin_email and configuracion.admin_contrasena:
                admin = crear_o_actualizar_admin(
                    sesion,
                    email=configuracion.admin_email,
                    contrasena=configuracion.admin_contrasena,
                    nombre=configuracion.admin_nombre,
                    apellido=configuracion.admin_apellido,
                    celular=configuracion.admin_celular,
                )
                print(f"Administrador listo: {admin.email}")
            else:
                print(
                    "ADMIN_EMAIL o ADMIN_CONTRASENA no configurados: "
                    "no se creó el administrador."
                )
    except OperationalError:
        print(
            "No se pudo acceder a la base. "
            "Ejecutá primero: alembic upgrade head"
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()
