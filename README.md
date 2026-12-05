# Sistema de reservas para barbería

Backend en **Python + FastAPI + Uvicorn** para registro, login, disponibilidad,
reserva, confirmación por correo y cancelación de turnos. El dueño administra
la agenda, las franjas horarias y el catálogo de tipos de corte.

Usa **PostgreSQL** como único motor de base de datos, con SQLAlchemy + Alembic.
La URL se configura en `URL_BASE_DATOS` y es obligatoria.

## Requisitos

- Python 3.13
- Dependencias de `requirements.txt` / `requirements-dev.txt`

## Puesta en marcha

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# Revisar/ajustar .env (ya hay uno de desarrollo)
cp .env.example .env   # solo si no existe .env

alembic upgrade head
python -m scripts.inicializar

uvicorn main:app --reload
```

La documentación interactiva queda en `http://127.0.0.1:8000/docs`.

El arranque de la app **no siembra datos**: el sembrado es manual. Ejecutar
`python -m scripts.inicializar` todas las veces que haga falta, porque es
idempotente:

- crea roles, permisos y sus relaciones;
- crea las **70 franjas** (martes a sábado, 09:30–12:30 y 16:30–19:30);
- crea el tipo de corte inicial **Corte de pelo + barba** (precio 12000, género
  `UNISEX`) sin duplicarlo en ejecuciones posteriores;
- crea o actualiza el **administrador** con `ADMIN_EMAIL` y `ADMIN_CONTRASENA`
  del entorno, y le asigna el rol `admin`. El registro público nunca crea
  administradores.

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
administrador antes de desplegar**.

### Correo

Si `SMTP_HOST` está vacío o el envío falla, la reserva se crea igual y la API
devuelve `correo_enviado: false`. El código nunca se registra en logs ni se
expone por la API. Para probar localmente podés usar MailHog o cualquier SMTP
de desarrollo configurando las variables `SMTP_*`.

## API

Todas las rutas salvo registro, login y `/salud` requieren
`Authorization: Bearer <token>`. El token no contiene roles ni permisos: el
middleware consulta los vigentes en la base en cada request.

| Método y ruta | Permiso | Descripción |
| --- | --- | --- |
| `POST /auth/registro` | Público | Crea un cliente con el rol `cliente`. No acepta roles. |
| `POST /auth/login` | Público | Devuelve `access_token` (30 min). |
| `GET /disponibilidad?fecha=YYYY-MM-DD` | `turnos_propios` | Franjas libres del día. |
| `GET /tipos-cortes` | Autenticado | Catálogo de cortes y precios. |
| `POST /tipos-cortes` | `gestionar_tipos_cortes` | Solo dueño; crea un tipo de corte. |
| `PATCH /tipos-cortes/{id}` | `gestionar_tipos_cortes` | Solo dueño; edita nombre, precio o género. |
| `DELETE /tipos-cortes/{id}` | `gestionar_tipos_cortes` | Solo dueño; `409` si el tipo tiene turnos. |
| `GET /mis-turnos` | `turnos_propios` | Turnos propios en `proximos` e `historial`. |
| `POST /turnos` | `turnos_propios` | Recibe `fecha`, `franja_horaria_id` y `tipo_corte_id`; crea una reserva pendiente y envía el código. |
| `POST /turnos/{id}/confirmar` | `turnos_propios` | Confirma con el código de 6 dígitos. |
| `POST /turnos/{id}/reenviar-codigo` | `turnos_propios` | Reenvía; máximo 1 vez por minuto. |
| `POST /turnos/{id}/solicitar-cancelacion` | `turnos_propios` | Pasa a `cancelacion_solicitada`. |
| `GET /admin/turnos?fecha=YYYY-MM-DD` | `gestionar_turnos` | Agenda completa de la fecha. |
| `POST /admin/turnos` | `gestionar_turnos` | Turno confirmado: `usuario_id`, `fecha`, `franja_horaria_id`, `tipo_corte_id`, `detalle` opcional. Sin código ni correo. |
| `GET /admin/disponibilidad?fecha=YYYY-MM-DD` | `gestionar_turnos` | Horarios disponibles para carga presencial. |
| `POST /admin/turnos/{id}/cancelar` | `gestionar_turnos` | Cancela o acepta una solicitud. |
| `POST /admin/turnos/{id}/rechazar-cancelacion` | `gestionar_turnos` | Vuelve a `confirmado`. |
| `GET /admin/franjas` | `gestionar_franjas` | Lista las 70 franjas. |
| `PATCH /admin/franjas/{id}` | `gestionar_franjas` | Recibe `habilitada`; afecta nuevas reservas. |
| `GET /usuarios`, `GET /usuarios/{id}` | `consultar_clientes` | Recepción consulta clientes; dueño consulta todas las cuentas. |
| `POST /usuarios/clientes` | `registrar_clientes` | Datos de registro, sin elegir roles. |
| `POST /usuarios` | `gestionar_usuarios` | Solo dueño; crea cuentas, salvo otro admin. |
| `PATCH/DELETE /usuarios/{id}` | `gestionar_usuarios` | Solo dueño; protege su cuenta y rol. |
| `POST/DELETE /usuarios/{id}/roles/{rol_id}` | `gestionar_usuarios` | Asigna o quita un rol. |
| `GET/POST /roles` | `gestionar_roles` | Lista o crea roles con permisos opcionales. |
| `GET/PATCH/DELETE /roles/{id}` | `gestionar_roles` | Consulta, edita o elimina un rol. |
| `POST/DELETE /roles/{id}/permisos/{permiso_id}` | `gestionar_roles` | Asigna o quita un permiso. |
| `GET/POST /permisos` | `gestionar_permisos` | Lista o crea permisos. |
| `GET/PATCH/DELETE /permisos/{id}` | `gestionar_permisos` | Consulta, edita o elimina un permiso. |
| `GET /salud` | Público | Estado del servicio. |

Formatos: fechas `YYYY-MM-DD`, horas `HH:MM` y fecha-hora ISO 8601 con zona
para `vence_en`. Un turno ajeno responde `404` igual que uno inexistente.

### Errores

```json
{
  "detail": {
    "codigo": "horario_ocupado",
    "mensaje": "El horario ya fue ocupado. Actualizá la disponibilidad."
  }
}
```

Códigos principales:

- `401 no_autenticado` / `token_invalido`
- `403 sin_permiso`
- `404 turno_no_encontrado` / `franja_no_encontrada` /
  `usuario_no_encontrado` / `rol_no_encontrado` / `permiso_no_encontrado` /
  `tipo_corte_no_encontrado`
- `409 horario_ocupado` / `limite_turnos` / `franja_deshabilitada` /
  `estado_invalido` / `turno_iniciado` / `plazo_vencido` / `codigo_agotado` /
  `email_duplicado` / `rol_duplicado` / `permiso_duplicado` /
  `rol_base` / `permiso_base` / `rol_con_usuarios` / `permiso_asignado` /
  `tipo_corte_duplicado` / `tipo_corte_en_uso`
- `400 codigo_invalido` (incluye `intentos_restantes`) /
  `fecha_fuera_de_rango` / `dia_no_habilitado` /
  `franja_no_corresponde_al_dia` / `horario_pasado`
- `429 reenvio_reciente` (incluye `segundos_restantes`)

Ante `409 horario_ocupado`, el frontend debe refrescar la disponibilidad.

## Roles y permisos

El modelo usa RBAC con `usuario_rol` y `rol_permiso`; `usuario` no tiene campo
`rol`. Permisos sembrados por grupos funcionales:

- `turnos_propios`
- `gestionar_turnos`
- `gestionar_franjas`
- `gestionar_usuarios`
- `gestionar_roles`
- `gestionar_permisos`
- `consultar_clientes`
- `registrar_clientes`
- `gestionar_tipos_cortes`

Roles base: `cliente` (`turnos_propios`), `admin` (único dueño, acceso a todas
las funciones) y `recepcionista` (`gestionar_turnos`, `consultar_clientes`,
`registrar_clientes`). Los roles y permisos base no se pueden renombrar ni eliminar.
Administrar cuentas existentes, roles, permisos, franjas y tipos de corte es
exclusivo del dueño, incluso si otro rol conserva asignaciones antiguas. El dueño
conserva acceso completo aunque se quiten relaciones de permisos a su rol.

La API impide crear un segundo dueño, quitarle su rol o eliminar su cuenta.
El seed rechaza otro email si ya existe un dueño: no transfiere la titularidad.
La protección está en la aplicación y el seed secuencial, no en una nueva
restricción SQL. No ejecutar inicializaciones concurrentes.

Recepción puede consultar clientes sin funciones de personal, darlos de alta y
cargarles turnos confirmados. También consulta el catálogo de tipos de corte y
selecciona uno al cargar la reserva, pero no puede crear, modificar ni eliminar
tipos de corte ni sus precios. El alta exige email y contraseña como el registro
actual. Los turnos presenciales conservan fecha válida, horario libre y cupo de
dos activos. `vence_en` guarda el inicio por compatibilidad, pero el confirmado
no necesita código. La reserva por internet sigue siendo pendiente.
Ver `docs/roles_y_permisos.md`.

## Reglas de negocio

- Zona horaria de la barbería: `America/Argentina/Cordoba`. Los instantes se
  guardan en UTC y se comparan como instantes absolutos.
- Se puede reservar desde hoy hasta 30 días corridos después, inclusive.
- Solo martes a sábado, franjas de 30 minutos; no se ofrecen horarios pasados.
- El campo `dia` de una franja usa ISO: 1 = lunes, 7 = domingo. La barbería
  atiende los días 2 a 6.
- Hasta 2 turnos activos futuros por cliente. No cuentan los ya iniciados,
  cancelados ni pendientes vencidos.
- La reserva nace `pendiente`; el plazo es el menor entre 10 minutos y el
  inicio del turno.
- El código es de un solo uso, se guarda como HMAC-SHA256 con `PEPPER_CODIGO`
  y se invalida al confirmar o reenviar. Al quinto intento fallido el turno
  pasa a `vencido`.
- La confirmación y el reenvío validan titularidad, estado y plazo en el
  backend. El reenvío no altera el plazo ni el contador de intentos.
- Una solicitud de cancelación **no libera el cupo**; aceptarla sí. Rechazarla
  mantiene la reserva.
- Los turnos son historial: `confirmado` no significa atendido. Próximos e
  historial se separan por el inicio del turno. Un pendiente vencido se
  muestra como `vencido` sin esperar una tarea programada.
- Cambiar la plantilla semanal no mueve turnos existentes.
- Solo el dueño administra los tipos de corte y sus precios. Recepción y los
  clientes consultan el catálogo. Un tipo con turnos asociados no se elimina.
- El índice único parcial sobre `(fecha, franja_horaria_id)` para estados
  activos es la defensa final contra duplicados en PostgreSQL.

## Estructura

```text
main.py                 app FastAPI, middlewares y routers
dependencies.py         inyección de sesión, repositorios, servicios y usuario
api/
  login.py              registro y login
  usuarios.py           administración de usuarios y roles asignados
  roles.py              administración de roles y permisos asignados
  permisos.py           administración del catálogo de permisos
  disponibilidad.py     consulta de franjas libres
  turnos.py             reserva, confirmación, reenvío y cancelación del cliente
  tipos_cortes.py       catálogo de tipos de corte y administración
  admin.py              agenda, cancelaciones y franjas
  middlewares/
    auth.py             validación global del JWT
    protected.py        decorador @protected(permiso=...)
    logging.py          tiempo de respuesta
model/
  base.py               Base declarativa
  tipos.py              enums y FechaHoraUTC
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
  turnos.py              fachada de operaciones de turnos
  reservas.py            creación de reservas y envío inicial
  verificacion_turnos.py confirmación y reenvío de códigos
  cancelacion_turnos.py  cambios de estado por cancelación
  consulta_turnos.py     turnos propios y agenda del administrador
utils/
  configuracion.py  errores.py  tiempo.py  contrasenas.py  codigos.py  emails.py
scripts/inicializar.py  sembrado manual
tests/
  conftest.py           esquema PostgreSQL temporal, migraciones, seed y correo
  api/                  controllers (auth, turnos, admin, RBAC)
  services/             lógica de turnos y códigos
  middlewares/          JWT y permisos
docs/
  jwt.md                tokens y middleware
  pruebas.md            cómo probar
  roles_y_permisos.md   RBAC y relaciones
  turnos_y_franjas.md   entidades turno y franja_horaria
alembic/                migraciones
```

`model/` define tablas, relaciones, restricciones y esquemas que validan formato;
no contiene reglas de negocio. Las reglas de turnos están en `services/`, y
`AutenticacionService` comprueba los permisos a partir de los roles del usuario.
Las reglas de arquitectura y el contrato completo están en `AGENTS.md`.

## Pruebas

```bash
source .venv/bin/activate
pytest -q
```

Los tests automatizados viven en `tests/` y cubren los controllers, los
servicios y los middlewares. Cada sesión de pruebas crea un esquema temporal
`pytest_<aleatorio>` dentro de `sysbarberia25dejunio`, aplica las migraciones y
siembra roles, permisos, franjas, tipos de corte y administrador; cada test limpia
las tablas y el correo se intercepta para no depender de SMTP. Las pautas están en
`docs/pruebas.md`. Las pruebas de **concurrencia real** (dos clientes a la vez,
bloqueo de fila) corren sobre PostgreSQL.

## Pendiente / decisiones a coordinar con el frontend

- `GET /disponibilidad` requiere sesión y el permiso `turnos_propios`. Si el
  frontend necesita mostrarla antes del login, hay que acordar hacerla pública.
- No hay CORS configurado; si el frontend corre en otro origen, hay que
  acordar los orígenes permitidos.
