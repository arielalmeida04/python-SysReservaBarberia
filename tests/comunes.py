from datetime import timedelta

from utils import tiempo

ADMIN_EMAIL = "admin@pruebas.local"
ADMIN_CONTRASENA = "Admin123456"


def cabecera(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def registrar(cliente, email: str, nombre: str = "Ana") -> dict:
    respuesta = cliente.post(
        "/auth/registro",
        json={
            "nombre": nombre,
            "apellido": "Prueba",
            "celular": "3435000000",
            "email": email,
            "contrasena": "Cliente123456",
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def login(
    cliente, email: str, contrasena: str = "Cliente123456"
) -> str:
    respuesta = cliente.post(
        "/auth/login", json={"email": email, "contrasena": contrasena}
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["access_token"]


def token_admin(cliente) -> str:
    return login(cliente, ADMIN_EMAIL, ADMIN_CONTRASENA)


def dia_y_franja_libre(cliente, token: str, desde: int = 1) -> tuple[str, int]:
    """Devuelve la primera fecha con franjas libres desde `desde` días."""
    hoy = tiempo.fecha_local(tiempo.ahora_utc())
    for desplazamiento in range(desde, desde + 8):
        fecha = hoy + timedelta(days=desplazamiento)
        respuesta = cliente.get(
            "/disponibilidad",
            params={"fecha": fecha.isoformat()},
            headers=cabecera(token),
        )
        assert respuesta.status_code == 200, respuesta.text
        franjas = respuesta.json()["franjas"]
        if franjas:
            return fecha.isoformat(), franjas[0]["franja_horaria_id"]
    raise AssertionError("No se encontró una franja libre en los próximos días.")


def tipo_corte_inicial(cliente, token: str) -> int:
    """Devuelve el id del tipo de corte sembrado que usa la reserva."""
    respuesta = cliente.get("/tipos-cortes", headers=cabecera(token))
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()[0]["id"]


def crear_turno(
    cliente,
    token: str,
    fecha: str,
    franja_id: int,
    tipo_corte_id: int | None = None,
) -> dict:
    tipo_corte_id = tipo_corte_id or tipo_corte_inicial(cliente, token)
    respuesta = cliente.post(
        "/turnos",
        json={
            "fecha": fecha,
            "franja_horaria_id": franja_id,
            "tipo_corte_id": tipo_corte_id,
        },
        headers=cabecera(token),
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def crear_y_confirmar(entorno, token: str) -> dict[str, object]:
    fecha, franja_id = dia_y_franja_libre(entorno.cliente, token)
    turno = crear_turno(entorno.cliente, token, fecha, franja_id)
    codigo = entorno.correos[-1]["codigo"]
    respuesta = entorno.cliente.post(
        f"/turnos/{turno['id']}/confirmar",
        json={"codigo": codigo},
        headers=cabecera(token),
    )
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["estado"] == "confirmado"
    return {"id": turno["id"], "fecha": fecha, "franja_id": franja_id}
