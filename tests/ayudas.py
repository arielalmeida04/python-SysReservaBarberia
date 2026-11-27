from datetime import date, time

CREDENCIALES_CLIENTE = {
    "nombre": "Ana",
    "apellido": "Pérez",
    "celular": "3411234567",
    "email": "cliente@test.com",
    "contrasena": "Clave12345",
}


def datos_registro(**cambios) -> dict:
    datos = dict(CREDENCIALES_CLIENTE)
    datos.update(cambios)
    return datos


def registrar(cliente_api, **cambios):
    return cliente_api.post("/auth/registro", json=datos_registro(**cambios))


def autorizacion(
    cliente_api,
    email: str = CREDENCIALES_CLIENTE["email"],
    contrasena: str = CREDENCIALES_CLIENTE["contrasena"],
) -> dict[str, str]:
    respuesta = registrar(
        cliente_api, email=email, contrasena=contrasena
    )
    assert respuesta.status_code in (201, 409), respuesta.text

    respuesta = cliente_api.post(
        "/auth/login",
        json={"email": email, "contrasena": contrasena},
    )
    assert respuesta.status_code == 200, respuesta.text
    return {
        "Authorization": f"Bearer {respuesta.json()['access_token']}"
    }


def autorizacion_admin(
    cliente_api, admin, contrasena: str = "Admin123456"
) -> dict[str, str]:
    respuesta = cliente_api.post(
        "/auth/login",
        json={"email": admin.email, "contrasena": contrasena},
    )
    assert respuesta.status_code == 200, respuesta.text
    return {
        "Authorization": f"Bearer {respuesta.json()['access_token']}"
    }


def buscar_franja(franjas, dia: int, hora: time):
    for franja in franjas:
        if franja.dia == dia and franja.hora == hora:
            return franja
    raise AssertionError(f"No se encontró la franja {dia} {hora}")


def crear_turno(
    cliente_api,
    cabecera: dict[str, str],
    fecha: date,
    franja_horaria_id: int,
    detalle: str | None = None,
):
    cuerpo = {
        "fecha": fecha.isoformat(),
        "franja_horaria_id": franja_horaria_id,
    }
    if detalle is not None:
        cuerpo["detalle"] = detalle
    return cliente_api.post("/turnos", json=cuerpo, headers=cabecera)


def reservar_y_confirmar(
    cliente_api,
    cabecera: dict[str, str],
    fecha: date,
    franja_horaria_id: int,
    correos: list[dict],
) -> int:
    respuesta = crear_turno(
        cliente_api, cabecera, fecha, franja_horaria_id
    )
    assert respuesta.status_code == 201, respuesta.text
    turno_id = respuesta.json()["id"]
    codigo = correos[-1]["codigo"]
    respuesta = cliente_api.post(
        f"/turnos/{turno_id}/confirmar",
        json={"codigo": codigo},
        headers=cabecera,
    )
    assert respuesta.status_code == 200, respuesta.text
    return turno_id


def horas_disponibles(respuesta) -> list[str]:
    return [franja["hora"] for franja in respuesta.json()["franjas"]]
