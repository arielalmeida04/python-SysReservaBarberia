# Sistema de reservas para barbería

Backend en **Python + FastAPI + Uvicorn** para registro, login, disponibilidad,
reserva, confirmación por correo y cancelación de turnos. El dueño administra la
agenda, las franjas horarias y el catálogo de tipos de corte; recepción carga
turnos presenciales.

Usa **PostgreSQL** como único motor de base de datos, con SQLAlchemy + Alembic.
La URL se configura en `URL_BASE_DATOS` y es obligatoria.

## Stack

- Python 3.13, FastAPI y Uvicorn.
- PostgreSQL con SQLAlchemy 2 y Alembic.
- PyJWT para tokens y pwdlib + Argon2 para contraseñas.
- pytest + `TestClient` para las pruebas.

## Puesta en marcha

Requiere Python 3.13 y PostgreSQL en ejecución. Creá la base
`sysbarberia25dejunio` y configurá `URL_BASE_DATOS` en `.env` antes de migrar.

### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env   # solo si no existe .env

alembic upgrade head
python -m scripts.inicializar
uvicorn main:app --reload
```

### Windows

PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt

Copy-Item .env.example .env   # solo si no existe .env

alembic upgrade head
python -m scripts.inicializar
uvicorn main:app --reload
```

En CMD, activá con `.venv\Scripts\activate.bat` y copiá con
`copy .env.example .env`. Si PowerShell bloquea la activación, ejecutá una vez
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

La documentación interactiva queda en `http://127.0.0.1:8000/docs`.

El arranque de la app **no siembra datos**. `scripts.inicializar` es manual e
idempotente:

- crea roles, permisos y sus relaciones;
- crea las **70 franjas**: martes a sábado, 09:30–12:30 y 16:30–19:30;
- crea el tipo de corte inicial **Corte de pelo + barba** (precio 12000, género
  `UNISEX`) sin duplicarlo ni sobrescribir cambios posteriores;
- crea o actualiza el **administrador único** con las credenciales `ADMIN_*` del
  entorno. El registro público nunca crea administradores.

## Modelo de datos

| Tabla | Qué guarda |
| --- | --- |
| `usuario` | Cuenta de cliente, recepción o dueño. Email único y contraseña hasheada. |
| `rol` | Roles base: `cliente`, `admin` y `recepcionista`. |
| `permiso` | Catálogo de permisos funcionales. |
| `usuario_rol` | Relación N:M entre usuarios y roles. |
| `rol_permiso` | Relación N:M entre roles y permisos. |
| `franja_horaria` | Plantilla semanal: día, hora y si admite nuevas reservas. |
| `tipos_cortes` | Catálogo de servicios: nombre único, precio y género. |
| `turno` | Reserva concreta: cliente, franja, tipo de corte, fecha y estado. |

Relaciones principales:

```text
usuario N:M rol N:M permiso
turno -> usuario
turno -> franja_horaria
turno -> tipos_cortes
```

`usuario` no tiene campo `rol`: los roles se asignan mediante `usuario_rol`.
Los turnos se conservan como historial; el estado describe la reserva, no la
asistencia.

### `tipos_cortes`

| Campo | Regla |
| --- | --- |
| `id` | Clave primaria. |
| `nombre` | Único, hasta 80 caracteres. |
| `precio` | `Numeric(10,2)`, mayor o igual a cero. |
| `genero` | `UNISEX`, `MASCULINO` o `FEMENINO`. |

`turno.tipo_corte_id` es obligatorio y usa `ON DELETE RESTRICT`: un tipo con
turnos asociados no se elimina. Solo el dueño crea, edita o borra tipos de corte
y sus precios; recepción y los clientes consultan el catálogo y seleccionan un
tipo al reservar.

## API

Todas las rutas salvo registro, login y `/salud` requieren
`Authorization: Bearer <token>`. El token no contiene roles ni permisos: el
middleware consulta los vigentes en la base en cada request.

### Autenticación y catálogo

| Ruta | Acceso | Descripción |
| --- | --- | --- |
| `POST /auth/registro` | Público | Crea un cliente. No acepta roles. |
| `POST /auth/login` | Público | Devuelve `access_token` (30 min). |
| `GET /salud` | Público | Estado del servicio. |
| `GET /disponibilidad?fecha=YYYY-MM-DD` | `turnos_propios` | Franjas libres del día. |
| `GET /tipos-cortes` | Autenticado | Catálogo con `id`, `nombre`, `precio` y `genero`. |
| `POST /tipos-cortes` | Solo dueño | Crea un tipo de corte. |
| `PATCH /tipos-cortes/{id}` | Solo dueño | Edita nombre, precio o género. |
| `DELETE /tipos-cortes/{id}` | Solo dueño | `409` si el tipo tiene turnos asociados. |

### Cliente

| Ruta | Permiso | Descripción |
| --- | --- | --- |
| `GET /mis-turnos` | `turnos_propios` | Turnos propios en `proximos` e `historial`. |
| `POST /turnos` | `turnos_propios` | Recibe `fecha`, `franja_horaria_id` y `tipo_corte_id`; crea una reserva pendiente y envía el código. |
| `POST /turnos/{id}/confirmar` | `turnos_propios` | Confirma con el código de 6 dígitos. |
| `POST /turnos/{id}/reenviar-codigo` | `turnos_propios` | Reenvía; máximo 1 vez por minuto. |
| `POST /turnos/{id}/solicitar-cancelacion` | `turnos_propios` | Pasa a `cancelacion_solicitada`. |

### Personal (dueño y recepción)

| Ruta | Permiso | Descripción |
| --- | --- | --- |
| `GET /admin/turnos?fecha=YYYY-MM-DD` | `gestionar_turnos` | Agenda de la fecha, con `tipo_corte_id`. |
| `POST /admin/turnos` | `gestionar_turnos` | Turno confirmado con `usuario_id`, `fecha`, `franja_horaria_id`, `tipo_corte_id` y `detalle` opcional. Sin código ni correo. |
| `GET /admin/disponibilidad?fecha=YYYY-MM-DD` | `gestionar_turnos` | Horarios libres para carga presencial. |
| `POST /admin/turnos/{id}/cancelar` | `gestionar_turnos` | Cancela o acepta una solicitud. |
| `POST /admin/turnos/{id}/rechazar-cancelacion` | `gestionar_turnos` | Vuelve a `confirmado`. |
| `GET /usuarios`, `GET /usuarios/{id}` | `consultar_clientes` | Recepción consulta clientes; el dueño, todas las cuentas. |
| `POST /usuarios/clientes` | `registrar_clientes` | Alta de cliente sin roles elegibles. |

### Administración del dueño

| Ruta | Permiso | Descripción |
| --- | --- | --- |
| `GET /admin/franjas` | `gestionar_franjas` | Lista las 70 franjas. |
| `PATCH /admin/franjas/{id}` | `gestionar_franjas` | Recibe `habilitada`; afecta nuevas reservas. |
| `POST /usuarios` | `gestionar_usuarios` | Crea cuentas, salvo otro admin. |
| `PATCH/DELETE /usuarios/{id}` | `gestionar_usuarios` | Protege la cuenta y el rol del dueño. |
| `POST/DELETE /usuarios/{id}/roles/{rol_id}` | `gestionar_usuarios` | Asigna o quita roles. |
| `GET/POST /roles` | `gestionar_roles` | Lista o crea roles. |
| `GET/PATCH/DELETE /roles/{id}` | `gestionar_roles` | Consulta, edita o elimina roles. |
| `POST/DELETE /roles/{id}/permisos/{permiso_id}` | `gestionar_roles` | Asigna o quita permisos. |
| `GET/POST /permisos` | `gestionar_permisos` | Lista o crea permisos. |
| `GET/PATCH/DELETE /permisos/{id}` | `gestionar_permisos` | Consulta, edita o elimina permisos. |

Formatos: fechas `YYYY-MM-DD`, horas `HH:MM` y fecha-hora ISO 8601 con zona para
`vence_en`. Un turno ajeno responde `404` igual que uno inexistente.

### Errores

Formato uniforme:

```json
{
  "detail": {
    "codigo": "horario_ocupado",
    "mensaje": "El horario ya fue ocupado. Actualizá la disponibilidad."
  }
}
```

Códigos principales: `no_autenticado`, `token_invalido`, `sin_permiso`,
`tipo_corte_no_encontrado`, `tipo_corte_duplicado`, `tipo_corte_en_uso`,
`horario_ocupado`, `limite_turnos`, `franja_deshabilitada`, `estado_invalido`,
`plazo_vencido` y `codigo_agotado`. Ante `409 horario_ocupado`, el frontend debe
refrescar la disponibilidad. La lista completa está en `AGENTS.md`.

## Roles y permisos

El modelo usa RBAC con `usuario_rol` y `rol_permiso`; `usuario` no tiene campo
`rol`. Permisos sembrados:

- `turnos_propios`
- `gestionar_turnos`
- `gestionar_franjas`
- `gestionar_usuarios`
- `gestionar_roles`
- `gestionar_permisos`
- `consultar_clientes`
- `registrar_clientes`
- `gestionar_tipos_cortes`

| Rol | Permisos |
| --- | --- |
| `cliente` | `turnos_propios` |
| `recepcionista` | `gestionar_turnos`, `consultar_clientes`, `registrar_clientes` |
| `admin` (dueño único) | Todos; acceso completo aunque se quiten relaciones |

Administrar cuentas existentes, roles, permisos, franjas y tipos de corte es
exclusivo del dueño. Recepción consulta el catálogo de tipos de corte y elige
uno al cargar un turno, pero no puede crear, modificar ni eliminar tipos ni
precios. El registro público y el alta presencial nunca asignan roles
administrativos. Los roles y permisos base no se renombran ni se eliminan.

## Reglas de negocio

- Zona horaria `America/Argentina/Cordoba`; los instantes se guardan en UTC.
- Se reserva desde hoy hasta 30 días corridos después, inclusive.
- Atención de martes a sábado, franjas de 30 minutos; no se ofrecen horarios
  pasados. `dia` usa ISO: 1 = lunes, 7 = domingo.
- Hasta **2 turnos activos futuros** por cliente. No cuentan los iniciados,
  cancelados ni pendientes vencidos.
- La reserva nace `pendiente`; el plazo es el menor entre 10 minutos y el inicio
  del turno.
- El código es de un solo uso, se guarda como HMAC-SHA256 con `PEPPER_CODIGO` y
  se invalida al confirmar o reenviar. Al quinto intento fallido el turno pasa a
  `vencido`.
- Una solicitud de cancelación **no libera el cupo**; aceptarla sí. Rechazarla
  mantiene la reserva.
- El turno presencial nace `confirmado`, sin código ni correo, y conserva las
  validaciones de fecha, franja, disponibilidad y cupo.
- `confirmado` no significa atendido: próximos e historial se separan por el
  inicio del turno.
- El índice único parcial sobre `(fecha, franja_horaria_id)` para estados
  activos es la defensa final contra duplicados en PostgreSQL.

## Estructura

```text
main.py                 app FastAPI, middlewares y routers
dependencies.py         inyección de sesión, repositorios, servicios y usuario
api/
  login.py              registro y login
  usuarios.py           administración de usuarios y asignación de roles
  roles.py              administración de roles y permisos
  permisos.py           administración del catálogo de permisos
  disponibilidad.py     consulta de franjas libres
  turnos.py             rutas del cliente
  tipos_cortes.py       catálogo de tipos de corte y administración
  admin.py              agenda, cancelaciones y franjas
  middlewares/
    auth.py             validación global del JWT
    protected.py        decorador @protected(permiso=...)
    logging.py          tiempo de respuesta
model/
  base.py               Base declarativa
  tipos.py              enums (estados, días, género) y FechaHoraUTC
  usuario.py            tabla usuario
  rol.py                rol, permiso, usuario_rol, rol_permiso y constantes
  franja_horaria.py     plantilla semanal
  tipo_corte.py         catálogo de tipos de corte
  turno.py              reservas
  esquemas/             esquemas Pydantic de entrada y salida
repositories/
  database.py           engine, SesionLocal y obtener_sesion
  transacciones.py      commit/rollback
  usuarios.py  roles.py  permisos.py  franjas.py  tipos_cortes.py  turnos.py  seed.py
services/
  autenticacion.py  usuarios.py  roles.py  permisos.py
  jwt.py  correo.py  disponibilidad.py  franjas.py  tipos_cortes.py
  turnos.py             fachada de operaciones de turnos
  reservas.py           creación de reservas y envío inicial
  verificacion_turnos.py confirmación y reenvío de códigos
  cancelacion_turnos.py  cambios de estado por cancelación
  consulta_turnos.py     turnos propios y agenda del administrador
utils/
  configuracion.py  errores.py  tiempo.py  contrasenas.py  codigos.py  emails.py
scripts/inicializar.py  seed manual
tests/
  conftest.py           esquema PostgreSQL temporal, migraciones, seed y correo
  api/                  controllers (auth, turnos, tipos de corte, admin, RBAC)
  services/             lógica de turnos y códigos
  middlewares/          JWT y permisos
docs/
  jwt.md                tokens y middleware
  pruebas.md            cómo probar
  roles_y_permisos.md   RBAC, recepción y tipos de corte
  turnos_y_franjas.md   turno, franja_horaria y tipos_cortes
alembic/                migraciones
```

`model/` define tablas, relaciones, restricciones y esquemas que validan formato;
no contiene reglas de negocio. Las reglas de turnos están en `services/`, y
`AutenticacionService` comprueba los permisos a partir de los roles del usuario.
Las reglas de arquitectura y el contrato completo están en `AGENTS.md`.

## Configuración (`.env`)

| Variable | Descripción |
| --- | --- |
| `URL_BASE_DATOS` | URL de PostgreSQL, por ejemplo `postgresql+psycopg://usuario:contraseña@localhost:5432/sysbarberia25dejunio`. Obligatoria. |
| `SECRETO_JWT` | Secreto para firmar los tokens (mínimo 32 bytes recomendado). |
| `ALGORITMO_JWT` | `HS256` por defecto. |
| `MINUTOS_TOKEN_ACCESO` | Duración del token; por defecto 30 minutos. |
| `PEPPER_CODIGO` | Secreto con el que se calcula el HMAC de los códigos. |
| `SMTP_HOST`, `SMTP_PUERTO`, `SMTP_USUARIO`, `SMTP_CONTRASENA` | Servidor de correo. |
| `SMTP_REMITENTE` | Remitente de los correos. |
| `SMTP_TLS`, `SMTP_SSL` | Seguridad de la conexión SMTP. |
| `NOMBRE_BARBERIA` | Nombre que aparece en el correo. |
| `ADMIN_EMAIL`, `ADMIN_CONTRASENA` | Credenciales del administrador a provisionar. |
| `ADMIN_NOMBRE`, `ADMIN_APELLIDO`, `ADMIN_CELULAR` | Datos del administrador. |

El `.env` incluido es de desarrollo: **cambiá los secretos y la contraseña del
administrador antes de desplegar**. Si `SMTP_HOST` está vacío o el envío falla,
la reserva se crea igual y la API devuelve `correo_enviado: false`. El código
nunca se registra en logs ni se expone por la API.

## Pruebas

```bash
source .venv/bin/activate
pytest -q
```

Los tests viven en `tests/` y cubren controllers, servicios y middlewares. Cada
sesión crea un esquema temporal `pytest_<aleatorio>` dentro de
`sysbarberia25dejunio`, aplica las migraciones y siembra roles, permisos,
franjas, tipos de corte y administrador; cada test limpia las tablas y el correo
se intercepta. Las pruebas de **concurrencia real** corren sobre PostgreSQL.
Ver `docs/pruebas.md`.

## Documentación

- `docs/jwt.md`: tokens, middleware y permisos.
- `docs/roles_y_permisos.md`: RBAC, recepción y administración.
- `docs/turnos_y_franjas.md`: entidades de agenda y tipos de corte.
- `docs/pruebas.md`: entorno de pruebas y cobertura.

## Pendiente / a coordinar con el frontend

- `GET /disponibilidad` requiere sesión y el permiso `turnos_propios`. Si el
  frontend necesita mostrarla antes del login, hay que acordar hacerla pública.
- No hay CORS configurado; si el frontend corre en otro origen, hay que acordar
  los orígenes permitidos.
