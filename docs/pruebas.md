# Pruebas

El proyecto incluye tests automatizados con **pytest** y
`fastapi.testclient.TestClient`. Cubren los controllers, los servicios y los
middlewares. La base SQLite es temporal por test y el correo se intercepta.

## Instalación

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

## Ejecución

```bash
.venv/bin/pytest -q
```

Para correr solo una capa o un archivo:

```bash
.venv/bin/pytest -q tests/api
.venv/bin/pytest -q tests/api/test_turnos_cliente.py
```

## Cómo está armado el entorno

`tests/conftest.py` hace tres cosas antes de importar la aplicación:

1. Define `URL_BASE_DATOS`, `SECRETO_JWT`, `PEPPER_CODIGO`, `SMTP_HOST` y las
   credenciales del administrador en el entorno, porque
   `utils/configuracion.py` se instancia al importar.
2. Crea una base SQLite **por test** en `tmp_path`, aplica el esquema con
   `Base.metadata.create_all` y siembra roles, permisos, 70 franjas y el
   administrador con `repositories.seed.sembrar_todo`.
3. Sobrescribe la dependencia `obtener_sesion` de `dependencies.py` para que la
   app use esa base, y reemplaza `CorreoService.enviar_codigo` por una función
   que guarda los códigos en una lista. Así `correo_enviado` es `true` y el
   test puede confirmar con el código realmente generado.

La fixture `entorno_api` expone:

- `entorno_api.cliente`: el `TestClient`.
- `entorno_api.correos`: los mensajes interceptados, con `codigo` y
  `destinatario`.
- `entorno_api.fabrica_sesion`: para manipular filas directamente (por ejemplo,
  simular un plazo vencido o que pasó el minuto de reenvío).

Los helpers de `tests/comunes.py` agrupan las operaciones repetidas:
`cabecera`, `registrar`, `login`, `token_admin`, `dia_y_franja_libre`,
`crear_turno` y `crear_y_confirmar`.

## Qué cubre la suite

| Archivo | Controllers / comportamiento |
| --- | --- |
| `tests/api/test_auth.py` | `/salud`, registro y login: rol cliente, normalización de email, errores `422`/`401`/`409`. |
| `tests/api/test_disponibilidad.py` | Rango de fechas, días sin atención y formato de franjas. |
| `tests/api/test_turnos_cliente.py` | Alta, confirmación, reenvío, vencimiento, cupo, titularidad y `mis-turnos`. |
| `tests/api/test_admin.py` | Agenda, cancelaciones, franjas y permisos de administración. |
| `tests/api/test_rbac.py` | CRUD de usuarios, roles y permisos; entidades base protegidas. |
| `tests/middlewares/test_auth.py` | Sin token, token inválido, usuario inexistente, roles intermedios y `403` por falta de permiso. |
| `tests/services/test_servicios.py` | Fachada `TurnoService`, helpers de códigos, estado visible y validación de fechas. |

Las pruebas de servicios son unitarias: usan `Mock`/`SimpleNamespace` para
verificar la delegación y las reglas sin levantar la app.

## Fijar el reloj y el correo

Los controllers no exponen el parámetro `ahora`, así que las pruebas HTTP eligen
una fecha futura con `tests.comunes.dia_y_franja_libre`. Para los casos de
plazo vencido o límite de reenvío se modifica la fila del turno:

```python
with entorno_api.fabrica_sesion() as sesion:
    turno = sesion.get(Turno, turno_id)
    turno.vence_en = tiempo.ahora_utc() - timedelta(seconds=1)
    sesion.commit()
```

En los tests de servicios sí se puede pasar `ahora` directamente a los métodos
de `services/reservas.py`, `verificacion_turnos.py`, `cancelacion_turnos.py` y
`consulta_turnos.py`. `services/turnos.py` es solo la fachada que reenvía ese
argumento.

## Verificación manual de la estructura

```bash
.venv/bin/python -m compileall -q api model repositories services utils main.py dependencies.py scripts
.venv/bin/alembic check
.venv/bin/alembic downgrade base && .venv/bin/alembic upgrade head
.venv/bin/python -m scripts.inicializar
.venv/bin/python -c "from main import app; print(len(app.openapi()['paths']))"
```

## Concurrencia

Las pruebas reales de concurrencia (dos clientes reservando el mismo horario,
un cliente reservando dos turnos en paralelo) se hacen **después de migrar a
PostgreSQL**, donde existen el bloqueo de fila y `timestamptz`. En SQLite solo
se valida la lógica y el índice único parcial.
