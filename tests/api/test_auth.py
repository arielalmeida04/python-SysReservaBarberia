from tests.comunes import login, registrar


def test_salud_es_publico(entorno_api):
    respuesta = entorno_api.cliente.get("/salud")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


def test_registro_crea_cliente_con_solo_rol_cliente(entorno_api):
    usuario = registrar(entorno_api.cliente, "ana@ejemplo.com")

    assert usuario["email"] == "ana@ejemplo.com"
    assert [rol["nombre"] for rol in usuario["roles"]] == ["cliente"]
    assert "contrasena" not in usuario
    assert "contrasena_hash" not in usuario


def test_registro_normaliza_email(entorno_api):
    usuario = registrar(entorno_api.cliente, "  Ana.Ejemplo@Ejemplo.COM ")
    assert usuario["email"] == "ana.ejemplo@ejemplo.com"


def test_registro_rechaza_rol_elegido_por_el_cliente(entorno_api):
    respuesta = entorno_api.cliente.post(
        "/auth/registro",
        json={
            "nombre": "Ana",
            "apellido": "Prueba",
            "celular": "3435000000",
            "email": "ana2@ejemplo.com",
            "contrasena": "Cliente123456",
            "roles": ["admin"],
        },
    )
    assert respuesta.status_code == 422


def test_registro_rechaza_contrasena_corta(entorno_api):
    respuesta = entorno_api.cliente.post(
        "/auth/registro",
        json={
            "nombre": "Ana",
            "apellido": "Prueba",
            "celular": "3435000000",
            "email": "ana3@ejemplo.com",
            "contrasena": "corta",
        },
    )
    assert respuesta.status_code == 422


def test_registro_duplicado_devuelve_409(entorno_api):
    registrar(entorno_api.cliente, "ana4@ejemplo.com")
    respuesta = entorno_api.cliente.post(
        "/auth/registro",
        json={
            "nombre": "Ana",
            "apellido": "Prueba",
            "celular": "3435000000",
            "email": "ANA4@ejemplo.com",
            "contrasena": "Cliente123456",
        },
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "email_duplicado"


def test_login_devuelve_token_de_acceso(entorno_api):
    registrar(entorno_api.cliente, "ana5@ejemplo.com")
    token = login(entorno_api.cliente, "ANA5@ejemplo.com")
    assert token
    assert token.count(".") == 2


def test_login_con_credenciales_invalidas_devuelve_401(entorno_api):
    registrar(entorno_api.cliente, "ana6@ejemplo.com")
    respuesta = entorno_api.cliente.post(
        "/auth/login",
        json={"email": "ana6@ejemplo.com", "contrasena": "Incorrecta123"},
    )
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"]["codigo"] == "credenciales_invalidas"
