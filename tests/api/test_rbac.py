from tests.comunes import cabecera, login, registrar, token_admin


def _permiso_id(entorno_api, admin, nombre):
    permisos = entorno_api.cliente.get("/permisos", headers=admin).json()
    return next(p["id"] for p in permisos if p["nombre"] == nombre)


def _rol_id(entorno_api, admin, nombre):
    roles = entorno_api.cliente.get("/roles", headers=admin).json()
    return next(r["id"] for r in roles if r["nombre"] == nombre)


def _nuevo_usuario(entorno_api, admin, email, roles_ids=None):
    return entorno_api.cliente.post(
        "/usuarios",
        json={
            "nombre": "Nuevo",
            "apellido": "Usuario",
            "celular": "3435000002",
            "email": email,
            "contrasena": "Cliente123456",
            "roles_ids": roles_ids or [],
        },
        headers=admin,
    )


def test_catalogo_base_y_crud_de_permisos(entorno_api):
    admin = cabecera(token_admin(entorno_api.cliente))

    respuesta = entorno_api.cliente.get("/permisos", headers=admin)
    assert respuesta.status_code == 200
    assert {p["nombre"] for p in respuesta.json()} == {
        "turnos_propios",
        "gestionar_turnos",
        "gestionar_franjas",
        "gestionar_usuarios",
        "gestionar_roles",
        "gestionar_permisos",
        "consultar_clientes",
        "registrar_clientes",
        "gestionar_tipos_cortes",
    }

    creado = entorno_api.cliente.post(
        "/permisos",
        json={"nombre": "auditar_agenda", "descripcion": "Solo lectura"},
        headers=admin,
    )
    assert creado.status_code == 201, creado.text
    permiso_id = creado.json()["id"]
    assert creado.json()["descripcion"] == "Solo lectura"

    duplicado = entorno_api.cliente.post(
        "/permisos", json={"nombre": "auditar_agenda"}, headers=admin
    )
    assert duplicado.status_code == 409
    assert duplicado.json()["detail"]["codigo"] == "permiso_duplicado"

    actualizado = entorno_api.cliente.patch(
        f"/permisos/{permiso_id}",
        json={"descripcion": "Auditoría"},
        headers=admin,
    )
    assert actualizado.status_code == 200
    assert actualizado.json()["descripcion"] == "Auditoría"

    base = _permiso_id(entorno_api, admin, "turnos_propios")
    protegido = entorno_api.cliente.delete(
        f"/permisos/{base}", headers=admin
    )
    assert protegido.status_code == 409
    assert protegido.json()["detail"]["codigo"] == "permiso_base"

    eliminado = entorno_api.cliente.delete(
        f"/permisos/{permiso_id}", headers=admin
    )
    assert eliminado.status_code == 204
    assert (
        entorno_api.cliente.get(f"/permisos/{permiso_id}", headers=admin).status_code
        == 404
    )


def test_roles_base_y_asignacion_de_permisos(entorno_api):
    cliente = entorno_api.cliente
    admin = cabecera(token_admin(cliente))

    roles = cliente.get("/roles", headers=admin).json()
    assert {rol["nombre"] for rol in roles} == {"cliente", "admin", "recepcionista"}
    turnos = _permiso_id(entorno_api, admin, "gestionar_turnos")
    franjas = _permiso_id(entorno_api, admin, "gestionar_franjas")
    consultar = _permiso_id(entorno_api, admin, "consultar_clientes")

    creado = cliente.post(
        "/roles",
        json={
            "nombre": "auxiliar_agenda",
            "descripcion": "Agenda sin franjas",
            "permisos_ids": [turnos],
        },
        headers=admin,
    )
    assert creado.status_code == 201, creado.text
    rol_id = creado.json()["id"]
    assert [p["nombre"] for p in creado.json()["permisos"]] == [
        "gestionar_turnos"
    ]

    duplicado = cliente.post(
        "/roles", json={"nombre": "auxiliar_agenda"}, headers=admin
    )
    assert duplicado.status_code == 409
    assert duplicado.json()["detail"]["codigo"] == "rol_duplicado"

    exclusivo = cliente.post(
        f"/roles/{rol_id}/permisos/{franjas}", headers=admin
    )
    assert exclusivo.status_code == 409
    assert exclusivo.json()["detail"]["codigo"] == "permiso_exclusivo_dueno"

    asignado = cliente.post(
        f"/roles/{rol_id}/permisos/{consultar}", headers=admin
    )
    assert asignado.status_code == 200
    assert {p["nombre"] for p in asignado.json()["permisos"]} == {
        "gestionar_turnos",
        "consultar_clientes",
    }

    quitado = cliente.delete(
        f"/roles/{rol_id}/permisos/{consultar}", headers=admin
    )
    assert quitado.status_code == 200
    assert [p["nombre"] for p in quitado.json()["permisos"]] == [
        "gestionar_turnos"
    ]

    actualizado = cliente.patch(
        f"/roles/{rol_id}", json={"descripcion": "Solo agenda"}, headers=admin
    )
    assert actualizado.status_code == 200
    assert actualizado.json()["descripcion"] == "Solo agenda"

    base = _rol_id(entorno_api, admin, "cliente")
    protegido = cliente.delete(f"/roles/{base}", headers=admin)
    assert protegido.status_code == 409
    assert protegido.json()["detail"]["codigo"] == "rol_base"


def test_usuarios_crud_y_asignacion_de_roles(entorno_api):
    cliente = entorno_api.cliente
    admin = cabecera(token_admin(cliente))
    rol_cliente = _rol_id(entorno_api, admin, "cliente")
    rol_admin = _rol_id(entorno_api, admin, "admin")
    rol_recepcion = _rol_id(entorno_api, admin, "recepcionista")

    registrar(cliente, "listado@ejemplo.com")
    usuarios = cliente.get("/usuarios", headers=admin)
    assert usuarios.status_code == 200
    assert {u["email"] for u in usuarios.json()} >= {
        "admin@pruebas.local",
        "listado@ejemplo.com",
    }

    creado = _nuevo_usuario(
        entorno_api, admin, "creado@ejemplo.com", [rol_cliente]
    )
    assert creado.status_code == 201, creado.text
    usuario_id = creado.json()["id"]
    assert [r["nombre"] for r in creado.json()["roles"]] == ["cliente"]
    assert "contrasena_hash" not in creado.json()

    duplicado = _nuevo_usuario(entorno_api, admin, "CREADO@ejemplo.com")
    assert duplicado.status_code == 409
    assert duplicado.json()["detail"]["codigo"] == "email_duplicado"

    inexistente = _nuevo_usuario(entorno_api, admin, "x@ejemplo.com", [999999])
    assert inexistente.status_code == 404
    assert inexistente.json()["detail"]["codigo"] == "rol_no_encontrado"

    obtenido = cliente.get(f"/usuarios/{usuario_id}", headers=admin)
    assert obtenido.status_code == 200
    assert obtenido.json()["email"] == "creado@ejemplo.com"

    actualizado = cliente.patch(
        f"/usuarios/{usuario_id}", json={"nombre": "Editado"}, headers=admin
    )
    assert actualizado.status_code == 200
    assert actualizado.json()["nombre"] == "Editado"
    assert login(cliente, "creado@ejemplo.com")

    con_admin = cliente.post(
        f"/usuarios/{usuario_id}/roles/{rol_admin}", headers=admin
    )
    assert con_admin.status_code == 409
    assert con_admin.json()["detail"]["codigo"] == "dueno_unico"
    assert [r["nombre"] for r in cliente.get(
        f"/usuarios/{usuario_id}", headers=admin
    ).json()["roles"]] == ["cliente"]

    con_recepcion = cliente.post(
        f"/usuarios/{usuario_id}/roles/{rol_recepcion}", headers=admin
    )
    assert con_recepcion.status_code == 200
    assert {r["nombre"] for r in con_recepcion.json()["roles"]} == {
        "cliente",
        "recepcionista",
    }

    sin_recepcion = cliente.delete(
        f"/usuarios/{usuario_id}/roles/{rol_recepcion}", headers=admin
    )
    assert sin_recepcion.status_code == 200
    assert [r["nombre"] for r in sin_recepcion.json()["roles"]] == ["cliente"]

    eliminado = cliente.delete(f"/usuarios/{usuario_id}", headers=admin)
    assert eliminado.status_code == 204
    assert cliente.get(f"/usuarios/{usuario_id}", headers=admin).status_code == 404

    no_encontrado = cliente.get("/usuarios/999999", headers=admin)
    assert no_encontrado.status_code == 404
    assert no_encontrado.json()["detail"]["codigo"] == "usuario_no_encontrado"


def test_no_se_elimina_rol_con_usuarios_ni_permiso_asignado(entorno_api):
    cliente = entorno_api.cliente
    admin = cabecera(token_admin(cliente))
    permiso = cliente.post(
        "/permisos", json={"nombre": "temporal"}, headers=admin
    ).json()
    rol = cliente.post(
        "/roles",
        json={"nombre": "temporal", "permisos_ids": [permiso["id"]]},
        headers=admin,
    ).json()
    usuario = _nuevo_usuario(
        entorno_api, admin, "temporal@ejemplo.com", [rol["id"]]
    ).json()

    ocupado = cliente.delete(f"/roles/{rol['id']}", headers=admin)
    assert ocupado.status_code == 409
    assert ocupado.json()["detail"]["codigo"] == "rol_con_usuarios"

    asignado = cliente.delete(f"/permisos/{permiso['id']}", headers=admin)
    assert asignado.status_code == 409
    assert asignado.json()["detail"]["codigo"] == "permiso_asignado"

    cliente.delete(f"/usuarios/{usuario['id']}", headers=admin)
    cliente.delete(f"/roles/{rol['id']}", headers=admin)
    liberado = cliente.delete(f"/permisos/{permiso['id']}", headers=admin)
    assert liberado.status_code == 204, liberado.text


def test_cliente_no_accede_a_administracion_de_rbac(entorno_api):
    registrar(entorno_api.cliente, "sin-permisos@ejemplo.com")
    headers = cabecera(login(entorno_api.cliente, "sin-permisos@ejemplo.com"))

    respuestas = [
        entorno_api.cliente.get("/usuarios", headers=headers),
        entorno_api.cliente.get("/roles", headers=headers),
        entorno_api.cliente.get("/permisos", headers=headers),
    ]
    for respuesta in respuestas:
        assert respuesta.status_code == 403, respuesta.text
        assert respuesta.json()["detail"]["codigo"] == "sin_permiso"
