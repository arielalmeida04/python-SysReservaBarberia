# Pruebas

El proyecto incluye tests automatizados con **pytest** y
`fastapi.testclient.TestClient`. Cubren los controllers, los servicios y los
middlewares. La base es un esquema temporal de PostgreSQL por sesión de tests y
el correo se intercepta.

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

1. Define `SECRETO_JWT`, `PEPPER_CODIGO`, `SMTP_HOST` y las credenciales del
   administrador en el entorno, porque `utils/configuracion.py` se instancia al
   importar. `URL_BASE_DATOS` se toma de `.env` y debe apuntar a PostgreSQL.
2. Crea un esquema temporal `pytest_<aleatorio>` dentro de
   `sysbarberia25dejunio`, aplica `alembic upgrade head` sobre ese esquema y
   siembra roles, permisos, 70 franjas, el tipo de corte inicial y el
   administrador con `repositories.seed.sembrar_todo`. Al terminar la sesión,
   dropea el esquema.
3. Antes de cada test hace `TRUNCATE ... RESTART IDENTITY CASCADE`, vuelve a
   sembrar, sobrescribe la dependencia `obtener_sesion` de `dependencies.py` y
   reemplaza `CorreoService.enviar_codigo` por una función que guarda los
   códigos en una lista. Así `correo_enviado` es `true` y el test puede
   confirmar con el código realmente generado.

El esquema `public` de la aplicación no se toca durante las pruebas.

La fixture `entorno_api` expone:

- `entorno_api.cliente`: el `TestClient`.
- `entorno_api.correos`: los mensajes interceptados, con `codigo` y
  `destinatario`.
- `entorno_api.fabrica_sesion`: para manipular filas directamente (por ejemplo,
  simular un plazo vencido o que pasó el minuto de reenvío).

Los helpers de `tests/comunes.py` agrupan las operaciones repetidas:
`cabecera`, `registrar`, `login`, `token_admin`, `dia_y_franja_libre`,
`tipo_corte_inicial`, `crear_turno` y `crear_y_confirmar`.

## Qué cubre la suite

| Archivo | Controllers / comportamiento |
| --- | --- |
| `tests/api/test_auth.py` | `/salud`, registro y login: rol cliente, normalización de email, errores `422`/`401`/`409`. |
| `tests/api/test_disponibilidad.py` | Rango de fechas, días sin atención y formato de franjas. |
| `tests/api/test_turnos_cliente.py` | Alta, confirmación, reenvío, vencimiento, cupo, titularidad y `mis-turnos`. |
| `tests/api/test_admin.py` | Agenda, cancelaciones, franjas y permisos de administración. |
| `tests/api/test_tipos_cortes.py` | Catálogo inicial, CRUD solo del dueño, validaciones `422`, `403` para recepción y clientes, nombre único, `404`, tipo en uso, seed idempotente sin sobrescritura, turnos presenciales y vínculo con turnos. |
| `tests/api/test_rbac.py` | CRUD de usuarios, roles y permisos; entidades base protegidas. |
| `tests/middlewares/test_auth.py` | Sin token, token inválido, usuario inexistente, roles intermedios y `403` por falta de permiso. |
| `tests/services/test_servicios.py` | Fachada `TurnoService`, helpers de códigos, estado visible y validación de fechas. |
| `tests/api/test_concurrencia.py` | Dos clientes al mismo horario y un cliente con un turno activo reservando dos en paralelo (bloqueo real de filas en PostgreSQL). |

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
.venv/bin/python -m scripts.inicializar
.venv/bin/python -c "from main import app; print(len(app.openapi()['paths']))"
```

No ejecutes `alembic downgrade base` sobre el esquema `public` con datos reales:
borra las tablas. Para validar el ciclo completo de migraciones, usá un esquema
temporal descartable.

## Concurrencia

`tests/api/test_concurrencia.py` lanza peticiones simultáneas con
`ThreadPoolExecutor` y una `Barrier`, y valida sobre PostgreSQL:

- dos clientes que reservan el mismo horario: uno obtiene `201` y el otro `409`
  (`horario_ocupado`);
- un cliente que ya tiene un turno activo y reserva dos horarios en paralelo:
  solo uno pasa y el otro recibe `409` (`limite_turnos`).

El bloqueo de la fila del usuario (`SELECT ... FOR UPDATE`) serializa las altas
del mismo cliente y el índice único parcial protege el horario. Ambas pruebas
usan commits reales, no rollback por test.
