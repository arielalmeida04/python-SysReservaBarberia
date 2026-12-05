from sqlalchemy.exc import OperationalError

from repositories.database import SesionLocal
from repositories.seed import sembrar_todo


def main() -> None:
    try:
        with SesionLocal() as sesion:
            resultado = sembrar_todo(sesion)
    except OperationalError:
        print(
            "No se pudo acceder a la base. "
            "Ejecutá primero: alembic upgrade head"
        )
        raise SystemExit(1)

    print(f"Franjas creadas: {resultado['franjas_creadas']}")
    print(f"Tipos de corte creados: {resultado['tipos_cortes_creados']}")
    if resultado["admin"] is not None:
        print(f"Administrador listo: {resultado['admin']}")
    else:
        print(
            "ADMIN_EMAIL o ADMIN_CONTRASENA no configurados: "
            "no se creó el administrador."
        )


if __name__ == "__main__":
    main()
