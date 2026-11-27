from services.jwt import JWTService
from tests.comunes import cabecera, login, registrar, token_admin
from utils import tiempo


def test_endpoint_protegido_sin_token_devuelve_401(entorno_api):
    respuesta = entorno_api.cliente.get("/mis-turnos")
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"]["codigo"] == "no_autenticado"


def test_token_invalido_devuelve_401(entorno_api):
    respuesta = entorno_api.cliente.get(
        "/mis-turnos", headers=cabecera("token-no-valido")
    )
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"]["codigo"] == "token_invalido"


def test_token_de_usuario_eliminado_devuelve_401(entorno_api):
    token = JWTService().crear_token_acceso(999999)
    respuesta = entorno_api.cliente.get(
        "/mis-turnos", headers=cabecera(token)
    )
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"]["codigo"] == "token_invalido"


def test_cliente_no_puede_llamar_rutas_de_admin(entorno_api):
    registrar(entorno_api.cliente, "cliente@ejemplo.com")
    headers = cabecera(login(entorno_api.cliente, "cliente@ejemplo.com"))
    fecha = tiempo.fecha_local(tiempo.ahora_utc()).isoformat()

    respuestas = [
        entorno_api.cliente.get("/admin/franjas", headers=headers),
        entorno_api.cliente.get(
            "/admin/turnos", params={"fecha": fecha}, headers=headers
        ),
        entorno_api.cliente.patch(
            "/admin/franjas/1", json={"habilitada": False}, headers=headers
        ),
        entorno_api.cliente.post("/admin/turnos/1/cancelar", headers=headers),
    ]

    for respuesta in respuestas:
        assert respuesta.status_code == 403, respuesta.text
        assert respuesta.json()["detail"]["codigo"] == "sin_permiso"


def test_permiso_se_reevalua_sin_necesitar_token_nuevo(entorno_api):
    cliente = entorno_api.cliente
    admin = cabecera(token_admin(cliente))

    permisos = cliente.get("/permisos", headers=admin).json()
    permiso_id = next(
        p["id"] for p in permisos if p["nombre"] == "gestionar_turnos"
    )
    rol = cliente.post(
        "/roles",
        json={"nombre": "recepcionista", "permisos_ids": [permiso_id]},
        headers=admin,
    ).json()
    cliente.post(
        "/usuarios",
        json={
            "nombre": "Recepcion",
            "apellido": "Prueba",
            "celular": "3435000001",
            "email": "recepcion@ejemplo.com",
            "contrasena": "Cliente123456",
            "roles_ids": [rol["id"]],
        },
        headers=admin,
    )

    headers = cabecera(login(cliente, "recepcion@ejemplo.com"))
    fecha = tiempo.fecha_local(tiempo.ahora_utc()).isoformat()
    assert (
        cliente.get("/admin/turnos", params={"fecha": fecha}, headers=headers).status_code
        == 200
    )

    respuesta = cliente.delete(
        f"/roles/{rol['id']}/permisos/{permiso_id}", headers=admin
    )
    assert respuesta.status_code == 200

    sin_permiso = cliente.get(
        "/admin/turnos", params={"fecha": fecha}, headers=headers
    )
    assert sin_permiso.status_code == 403
    assert sin_permiso.json()["detail"]["codigo"] == "sin_permiso"
