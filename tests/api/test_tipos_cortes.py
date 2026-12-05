from sqlalchemy import delete, select

from model.tipo_corte import TipoCorte
from repositories.seed import sembrar_tipos_cortes
from tests.comunes import (
    cabecera,
    crear_turno,
    dia_y_franja_libre,
    login,
    registrar,
    tipo_corte_inicial,
    token_admin,
)


def _admin(entorno_api):
    return cabecera(token_admin(entorno_api.cliente))


def _cliente(entorno_api, email="cliente-tipos@ejemplo.com"):
    registrar(entorno_api.cliente, email)
    return cabecera(login(entorno_api.cliente, email))


def _recepcionista(entorno_api):
    admin = _admin(entorno_api)
    roles = entorno_api.cliente.get("/roles", headers=admin).json()
    rol = next(r for r in roles if r["nombre"] == "recepcionista")
    respuesta = entorno_api.cliente.post(
        "/usuarios",
        json={
            "nombre": "Recepción",
            "apellido": "Tipos",
            "celular": "3435000003",
            "email": "recepcion-tipos@ejemplo.com",
            "contrasena": "Cliente123456",
            "roles_ids": [rol["id"]],
        },
        headers=admin,
    )
    assert respuesta.status_code == 201, respuesta.text
    return cabecera(login(entorno_api.cliente, "recepcion-tipos@ejemplo.com"))


def test_catalogo_inicial_visible_para_cliente_y_recepcion(entorno_api):
    admin = _admin(entorno_api)
    respuesta = entorno_api.cliente.get("/tipos-cortes", headers=admin)
    assert respuesta.status_code == 200, respuesta.text
    catalogo = respuesta.json()
    assert len(catalogo) == 1
    assert catalogo[0]["nombre"] == "Corte de pelo + barba"
    assert catalogo[0]["precio"] == 12000
    assert catalogo[0]["genero"] == "UNISEX"

    for headers in (_cliente(entorno_api), _recepcionista(entorno_api)):
        consulta = entorno_api.cliente.get("/tipos-cortes", headers=headers)
        assert consulta.status_code == 200, consulta.text
        assert consulta.json()[0]["id"] == catalogo[0]["id"]

    sin_token = entorno_api.cliente.get("/tipos-cortes")
    assert sin_token.status_code == 401


def test_admin_crea_actualiza_y_elimina_tipos_de_corte(entorno_api):
    admin = _admin(entorno_api)

    creado = entorno_api.cliente.post(
        "/tipos-cortes",
        json={
            "nombre": "Corte clásico",
            "precio": 9500.50,
            "genero": "MASCULINO",
        },
        headers=admin,
    )
    assert creado.status_code == 201, creado.text
    tipo = creado.json()
    assert tipo["precio"] == 9500.50
    assert tipo["genero"] == "MASCULINO"

    actualizado = entorno_api.cliente.patch(
        f"/tipos-cortes/{tipo['id']}",
        json={
            "nombre": "Corte clásico premium",
            "precio": 10500,
            "genero": "UNISEX",
        },
        headers=admin,
    )
    assert actualizado.status_code == 200, actualizado.text
    assert actualizado.json() == {
        "id": tipo["id"],
        "nombre": "Corte clásico premium",
        "precio": 10500,
        "genero": "UNISEX",
    }

    eliminado = entorno_api.cliente.delete(
        f"/tipos-cortes/{tipo['id']}", headers=admin
    )
    assert eliminado.status_code == 204

    restantes = entorno_api.cliente.get("/tipos-cortes", headers=admin).json()
    assert [t["id"] for t in restantes] == [tipo_corte_inicial(
        entorno_api.cliente, token_admin(entorno_api.cliente)
    )]


def test_recepcion_y_cliente_no_administran_tipos_de_corte(entorno_api):
    admin = _admin(entorno_api)
    tipo_id = entorno_api.cliente.get("/tipos-cortes", headers=admin).json()[0][
        "id"
    ]

    for headers in (_recepcionista(entorno_api), _cliente(entorno_api)):
        respuestas = [
            entorno_api.cliente.post(
                "/tipos-cortes",
                json={"nombre": "Otro", "precio": 1, "genero": "UNISEX"},
                headers=headers,
            ),
            entorno_api.cliente.patch(
                f"/tipos-cortes/{tipo_id}",
                json={"precio": 1},
                headers=headers,
            ),
            entorno_api.cliente.delete(
                f"/tipos-cortes/{tipo_id}", headers=headers
            ),
        ]
        for respuesta in respuestas:
            assert respuesta.status_code == 403, respuesta.text
            assert respuesta.json()["detail"]["codigo"] == "sin_permiso"


def test_nombre_de_tipo_de_corte_no_se_repite(entorno_api):
    admin = _admin(entorno_api)

    duplicado = entorno_api.cliente.post(
        "/tipos-cortes",
        json={
            "nombre": "Corte de pelo + barba",
            "precio": 13000,
            "genero": "UNISEX",
        },
        headers=admin,
    )
    assert duplicado.status_code == 409
    assert duplicado.json()["detail"]["codigo"] == "tipo_corte_duplicado"

    creado = entorno_api.cliente.post(
        "/tipos-cortes",
        json={"nombre": "Degradado", "precio": 8000, "genero": "UNISEX"},
        headers=admin,
    ).json()
    colision = entorno_api.cliente.patch(
        f"/tipos-cortes/{creado['id']}",
        json={"nombre": "Corte de pelo + barba"},
        headers=admin,
    )
    assert colision.status_code == 409
    assert colision.json()["detail"]["codigo"] == "tipo_corte_duplicado"


def test_tipo_de_corte_en_uso_no_se_elimina(entorno_api):
    cliente = _cliente(entorno_api)
    token = cliente["Authorization"].removeprefix("Bearer ")
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    tipo_id = tipo_corte_inicial(entorno_api.cliente, token)
    crear_turno(
        entorno_api.cliente, token, fecha, franja_id, tipo_corte_id=tipo_id
    )

    respuesta = entorno_api.cliente.delete(
        f"/tipos-cortes/{tipo_id}", headers=_admin(entorno_api)
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["detail"]["codigo"] == "tipo_corte_en_uso"


def test_turno_guarda_y_valida_el_tipo_de_corte(entorno_api):
    cliente = _cliente(entorno_api)
    token = cliente["Authorization"].removeprefix("Bearer ")
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    tipo_id = tipo_corte_inicial(entorno_api.cliente, token)

    turno = crear_turno(
        entorno_api.cliente, token, fecha, franja_id, tipo_corte_id=tipo_id
    )
    mios = entorno_api.cliente.get("/mis-turnos", headers=cliente).json()
    assert mios["proximos"][0]["tipo_corte_id"] == tipo_id

    inexistente = entorno_api.cliente.post(
        "/turnos",
        json={
            "fecha": fecha,
            "franja_horaria_id": franja_id,
            "tipo_corte_id": 999999,
        },
        headers=cliente,
    )
    assert inexistente.status_code == 404
    assert (
        inexistente.json()["detail"]["codigo"] == "tipo_corte_no_encontrado"
    )

    sin_tipo = entorno_api.cliente.post(
        "/turnos",
        json={"fecha": fecha, "franja_horaria_id": franja_id},
        headers=cliente,
    )
    assert sin_tipo.status_code == 422

    agenda = entorno_api.cliente.get(
        "/admin/turnos",
        params={"fecha": fecha},
        headers=_admin(entorno_api),
    )
    filas = [f for f in agenda.json()["turnos"] if f["id"] == turno["id"]]
    assert filas[0]["tipo_corte_id"] == tipo_id


def test_turno_presencial_tambien_exige_tipo_de_corte(entorno_api):
    cliente = _cliente(entorno_api)
    token = cliente["Authorization"].removeprefix("Bearer ")
    fecha, franja_id = dia_y_franja_libre(entorno_api.cliente, token)
    tipo_id = tipo_corte_inicial(entorno_api.cliente, token)
    usuario = entorno_api.cliente.get(
        "/usuarios", headers=_admin(entorno_api)
    ).json()
    cliente_id = next(
        u["id"] for u in usuario if u["email"] == "cliente-tipos@ejemplo.com"
    )

    respuesta = entorno_api.cliente.post(
        "/admin/turnos",
        json={
            "usuario_id": cliente_id,
            "fecha": fecha,
            "franja_horaria_id": franja_id,
            "tipo_corte_id": tipo_id,
        },
        headers=_admin(entorno_api),
    )
    assert respuesta.status_code == 201, respuesta.text
    assert respuesta.json()["estado"] == "confirmado"


def test_sembrado_de_tipos_de_corte_es_idempotente(entorno_api):
    with entorno_api.fabrica_sesion() as sesion:
        sesion.execute(delete(TipoCorte))
        sesion.commit()

        assert sembrar_tipos_cortes(sesion) == 1
        sesion.commit()
        assert sembrar_tipos_cortes(sesion) == 0
        sesion.commit()

        tipos = list(sesion.scalars(select(TipoCorte)))
        assert len(tipos) == 1
        assert tipos[0].nombre == "Corte de pelo + barba"
