# AGENTS.md — Sistema de reservas para barbería

## 1. Alcance

Trabajá solo en el backend con Python, FastAPI y Uvicorn. El frontend se hace por separado; coordiná el contrato con el equipo antes de modificar las rutas.

El sistema cubre registro, login, consulta de disponibilidad, reserva, confirmación por correo y cancelación. El dueño administra las franjas, los tipos de corte y los turnos. Los pagos se hacen en el local, fuera del sistema.

### Base de datos

- **PostgreSQL es el único motor de base de datos.** No se usa SQLite en ningún entorno: ni desarrollo, ni pruebas, ni producción.
- La base local se llama `sysbarberia25dejunio`. La URL va en `URL_BASE_DATOS` con el driver `psycopg` (`postgresql+psycopg://...`) y es obligatoria: la aplicación no arranca sin ella.
- Todo el acceso a datos pasa por `repositories/`; no se usan funciones exclusivas de un motor.
- Los instantes se guardan como `timestamptz` y la sesión de base trabaja en UTC. La aplicación interpreta las fechas y horas de agenda en `America/Argentina/Cordoba`.
- PostgreSQL bloquea filas: el bloqueo de la fila del cliente (`SELECT ... FOR UPDATE`) serializa las altas del mismo cliente y la prueba de concurrencia es real.
- La defensa final contra duplicados es el índice único parcial sobre `(fecha, franja_horaria_id)` para los estados activos.
- La librería de acceso a datos y migraciones es SQLAlchemy + Alembic; los cambios de esquema se hacen con migraciones.

## 2. Horarios y modelo de datos

La barbería está en Entre Ríos. Usá `America/Argentina/Cordoba` para interpretar fechas y horarios de agenda. Guardá instantes como `vence_en` con zona horaria (`timestamptz`) y comparalos como instantes absolutos, no como cadenas ni horas sin zona.

La barbería abre **de martes a sábado**, con turnos de 30 minutos:

- Mañana: de 09:30 a 13:00. Último inicio: 12:30.
- Tarde: de 16:30 a 20:00. Último inicio: 19:30.
- Son 14 franjas por día, 70 en total. Domingo y lunes no tienen franjas.

### `usuario`

| Campo | Regla |
| --- | --- |
| id | Clave primaria |
| nombre, apellido, celular | Datos del cliente |
| email | Único. Normalizar antes de guardar y buscar |
| contrasena_hash | Nunca guardar ni exponer la contraseña en texto plano |
| creado_en | Instante UTC del alta |
| roles | Relación N:M con `rol` a través de `usuario_rol`; **no hay campo `rol`** |

### `rol`, `permiso` y relaciones

| Tabla | Regla |
| --- | --- |
| `rol` | `id`, `nombre` único, `descripcion` opcional. Base: `cliente`, `admin` y `recepcionista` |
| `permiso` | `id`, `nombre` único, `descripcion` opcional. Catálogo por grupos funcionales |
| `usuario_rol` | PK `(usuario_id, rol_id)`; un usuario puede tener varios roles |
| `rol_permiso` | PK `(rol_id, permiso_id)`; un rol puede tener varios permisos |

Los permisos incluyen `turnos_propios`, `gestionar_turnos`, `gestionar_franjas`,
`gestionar_usuarios`, `gestionar_roles`, `gestionar_permisos`,
`consultar_clientes`, `registrar_clientes` y `gestionar_tipos_cortes`.
`cliente` recibe `turnos_propios`.
`admin` representa al único dueño y tiene acceso a todas las funciones.
`recepcionista` recibe `gestionar_turnos`, `consultar_clientes` y
`registrar_clientes`. Un usuario sin autorización responde `403`.

### `tipos_cortes`

| Campo | Regla |
| --- | --- |
| id | Clave primaria |
| nombre | Nombre del tipo de corte o servicio; único |
| precio | Precio del servicio (`Numeric(10,2)`, mayor o igual a cero) |
| genero | `UNISEX`, `MASCULINO` o `FEMENINO` |

El seed carga **Corte de pelo + barba**, precio **12000** y género **UNISEX**. La carga es idempotente: si el nombre ya existe, no se duplica ni se sobrescribe. Solo el dueño puede crear, modificar o eliminar tipos de corte y sus precios; recepción y los clientes únicamente consultan el catálogo. No se elimina un tipo de corte que tenga turnos asociados.

### Política de dueño y recepción

- Solo el dueño administra cuentas existentes, roles, permisos, franjas y
  tipos de corte. Asignar permisos administrativos a otro rol no habilita esas
  operaciones.
- Recepción puede consultar clientes, dar de alta clientes, gestionar turnos y
  consultar el catálogo de tipos de corte para seleccionar uno al cargar una
  reserva. No puede crear, modificar ni eliminar tipos de corte ni sus precios.
  El alta presencial usa los mismos datos obligatorios que el registro público,
  incluida contraseña y email; siempre crea un cliente, sin roles elegibles.
- La API no crea un segundo dueño ni permite quitar su rol o eliminar su cuenta.
  El dueño se provisiona con el seed manual, que rechaza un email distinto si
  ya existe un administrador. Cambiar de dueño no forma parte del flujo público.
- `GET /usuarios` y `GET /usuarios/{id}` permiten a recepción consultar clientes;
  no exponen cuentas del dueño ni del personal. El dueño consulta todas las cuentas.
- `POST /usuarios/clientes` permite el alta presencial con `registrar_clientes`.
- `POST /admin/turnos` carga un turno para un cliente existente con
  `gestionar_turnos`. Nace `confirmado`, no genera ni envía código, y valida
  fecha, franja, disponibilidad y cupo con las mismas reglas de la reserva normal.
- La confirmación directa autorizada no cambia el flujo de reserva por internet.
- `GET /admin/disponibilidad` permite al personal consultar horarios libres.
- Recepción y el alta presencial trabajan con cuentas con rol `cliente`, sin
  funciones de personal. El dueño consulta todas las cuentas; las agendas
  conservan la información de cada titular.
- En un turno presencial, `vence_en` guarda el inicio por compatibilidad con
  la columna obligatoria; no es un plazo de confirmación de ese turno.
- El dueño único se protege en la API y el seed secuencial. No hay una nueva
  restricción SQL: no ejecutar seeds concurrentes ni crear dueños por SQL.

### `franja_horaria`

| Campo | Regla |
| --- | --- |
| id | Clave primaria |
| dia | Día de la semana |
| hora | Hora local de inicio del bloque |
| habilitada | Indica si se pueden tomar nuevas reservas en esta franja |

La combinación `(dia, hora)` es única. La franja es una **plantilla semanal**: una reserva no cambia `habilitada`. Si una franja ya tiene turnos asociados, no editar su día ni su hora ni borrarla. Para cambiar el horario, deshabilitá la anterior y usá la franja que corresponda. Los turnos existentes conservan su horario y pueden continuar su flujo normal.

### `turno`

| Campo | Regla |
| --- | --- |
| id | Clave primaria |
| usuario_id | FK obligatoria a `usuario` |
| franja_horaria_id | FK obligatoria a `franja_horaria` |
| tipo_corte_id | FK obligatoria a `tipos_cortes`; identifica el servicio reservado |
| fecha | Fecha local concreta de la reserva |
| estado | Uno de los estados definidos abajo |
| codigo_verificacion_hash | Huella del código de confirmación; no se devuelve por API |
| intentos_codigo | Intentos fallidos; empieza en cero |
| ultimo_envio_codigo_en | Instante del último intento de envío para limitar reenvíos |
| vence_en | Instante hasta el que se puede confirmar |
| detalle | Observación opcional |

Los turnos se conservan como historial. El estado describe la **reserva**, no la asistencia. Para separar **Próximos** de **Historial**, compará el inicio del turno con la hora actual. Un turno cuyo horario ya empezó conserva su estado: **confirmado no significa atendido**. Un pendiente con plazo vencido se muestra como `vencido` aunque todavía no se haya actualizado la fila. No hay botón para marcar asistencia ni se necesita una tarea programada para mover turnos al historial.

### Estados y transiciones

| Estado de origen | Transición permitida |
| --- | --- |
| `pendiente` | A `confirmado` con código válido a tiempo; a `vencido` al vencer el plazo o agotar 5 intentos; a `cancelado` si el admin lo cancela antes del inicio |
| `confirmado` | A `cancelacion_solicitada` si lo pide el titular; a `cancelado` si lo cancela el admin. En ambos casos, antes del inicio |
| `cancelacion_solicitada` | A `cancelado` si el admin acepta o a `confirmado` si rechaza, siempre antes del inicio |
| `cancelado`, `vencido` | No admiten cambios |

Una solicitud de cancelación **no libera el cupo**. Si el turno empieza sin que el dueño responda, la solicitud queda visible en el historial y sale de su lista de acciones pendientes. Al cancelar se libera el cupo futuro, pero solo vuelve a ofrecerse si la franja sigue habilitada.

## 3. Flujo de reserva

1. **Disponibilidad.** Aceptá fechas desde hoy hasta 30 días corridos después, inclusive, según la fecha local de la barbería. Para ese día, ofrecé únicamente franjas habilitadas cuyo inicio todavía no haya llegado. Excluí los confirmados, las cancelaciones solicitadas y los pendientes vigentes. La lista es orientativa: volvé a validar al crear el turno.
2. **Reserva.** El frontend manda `fecha`, `franja_horaria_id` y `tipo_corte_id`; sacá el `usuario_id` de la sesión. Validá la fecha, el día de la semana, la franja habilitada, que el horario sea futuro y que el tipo de corte exista. Permití **hasta 2 turnos activos futuros por cliente**: cuentan los confirmados, las cancelaciones solicitadas y los pendientes vigentes. No cuentes turnos ya iniciados, cancelados ni pendientes vencidos.
3. **Concurrencia.** En una misma transacción, serializá las altas del mismo cliente bloqueando su fila antes de contar el cupo. Coordiná la lectura de la franja con la operación que la deshabilita para no aceptar altas después de que quede cerrada. Marcá como `vencido` el pendiente expirado de ese horario, si lo hay, e insertá la nueva reserva. La defensa final contra duplicados es un **índice único parcial de PostgreSQL** sobre `(fecha, franja_horaria_id)` para `pendiente`, `confirmado` y `cancelacion_solicitada`. No uses la hora actual en el índice. Devolvé `409` si el horario se ocupó o si se alcanzó el cupo, con errores distintos para que el frontend sepa qué mostrar.
4. **Código y plazo.** Creá la reserva como `pendiente`, con un código aleatorio de un solo uso. El plazo es **10 minutos o hasta el inicio del turno, lo que ocurra primero**. Protegé la huella del código corto con un secreto del entorno. Enviá el correo después de confirmar la transacción. Si falla el envío, devolvé igual la reserva creada con `correo_enviado: false`; el cliente no tiene que volver a reservar.
5. **Confirmación y reenvío.** Solo el titular puede confirmar o reenviar mientras el turno esté pendiente y vigente. Validá código, plazo y estado de forma atómica. Al quinto intento fallido, marcá el turno como `vencido` y liberá el cupo. Al confirmar, invalidá el código. Permití un reenvío como máximo por minuto y por turno. Generá un código nuevo, invalidá el anterior y respetá el plazo y el contador de intentos existentes. No mantengas la transacción abierta durante el envío del correo.
6. **Cancelación.** El cliente solicita la cancelación de un confirmado propio. El dueño puede aceptar o rechazar la solicitud y también cancelar directamente un turno futuro activo. Validá titularidad, rol, estado y hora de inicio en backend. Hacé el cambio de estado de manera atómica.

No hace falta una tabla de notificaciones: el correo de verificación se envía desde el backend.

## 4. Estructura, capas y seguridad

Árbol de referencia. Los nombres de routers, clases, funciones y tablas siguen
siendo en español:

```
main.py                 app FastAPI, middlewares, routers y health check
dependencies.py         SessionDep, repositorios, servicios y usuario actual
api/
  login.py              POST /auth/registro y /auth/login
  usuarios.py           administración de usuarios y asignación de roles
  roles.py              administración de roles y asignación de permisos
  permisos.py           administración del catálogo de permisos
  disponibilidad.py     GET /disponibilidad
  turnos.py             rutas del cliente
  tipos_cortes.py       catálogo de tipos de corte y administración
  admin.py              agenda, cancelaciones y franjas
  model/                esquemas Pydantic de entrada y salida
  middlewares/
    auth.py             validación global del JWT
    protected.py        decorador @protected(permiso=...)
    logging.py          registro de método, ruta, estado y duración
model/
  base.py               Base declarativa
  tipos.py              enums y tipo FechaHoraUTC
  usuario.py            tabla usuario
  rol.py                rol, permiso, usuario_rol, rol_permiso y constantes
  franja_horaria.py     plantilla semanal
  tipo_corte.py         catálogo de tipos de corte
  turno.py              reservas
  esquemas/             esquemas Pydantic (auth, usuarios, roles, turnos, etc.)
repositories/
  database.py           engine, SesionLocal y obtener_sesion
  transacciones.py      contextmanager de commit/rollback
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
scripts/inicializar.py  seed manual (no se ejecuta al arrancar la app)
tests/                  pytest; controllers, servicios y middlewares
docs/                   jwt.md, pruebas.md, roles_y_permisos.md, turnos_y_franjas.md
alembic/                migraciones
```

Reglas de capas:

- `model/`: tablas, relaciones, restricciones y esquemas Pydantic en `model/esquemas/`. Sin reglas de negocio; los esquemas solo validan y normalizan datos de entrada y salida.
- `repositories/`: engine, consultas, persistencia, transacciones y datos del seed. Clases con el `Session` inyectado. Sin reglas de negocio.
- `services/`: reglas de negocio, titularidad, transiciones y coordinación con el correo. Clases con repositorios inyectados. Sin SQL directo.
- `api/`: routers de FastAPI. Validación de entrada con Pydantic y respuestas HTTP. Sin lógica de negocio.
- `dependencies.py`: alias `Annotated` para inyectar sesión, repositorios, servicios y usuario actual.
- `utils/`: helpers sin estado de dominio.

Usá **pwdlib con Argon2** para contraseñas y **PyJWT** para tokens. El token de
acceso dura **30 minutos** y lleva el ID del usuario en `sub` y el vencimiento en
`exp`; **no contiene permisos**. `JWTAuthMW` valida firma y expiración con el
reloj de la aplicación y busca el usuario y sus permisos vigentes en la base.
`AutenticacionService` comprueba los permisos a partir de los roles del usuario.
Los endpoints se protegen con `@protected` o `@protected(permiso="...")`. Las
claves van en variables de entorno. No incluir contraseñas, códigos ni sus
hashes en respuestas o logs.

- **Cliente:** puede registrarse, ver disponibilidad, consultar el catálogo de tipos de corte, reservar, confirmar, reenviar el código, ver sus turnos y solicitar la cancelación de un turno propio. Requiere `turnos_propios`.
- **Admin:** único dueño, provisionado fuera del registro público. Accede a todas las funciones aunque se quiten relaciones de permisos de su rol. Administra los tipos de corte y sus precios. Respeta las reglas de negocio y la titularidad de las rutas personales.
- **Recepcionista:** consulta y registra clientes, consulta los tipos de corte disponibles, carga turnos confirmados y resuelve cancelaciones. No administra cuentas existentes, roles, permisos, franjas ni tipos de corte.
- **Roles intermedios:** el dueño puede delegar permisos operativos. `gestionar_usuarios`, `gestionar_roles`, `gestionar_permisos`, `gestionar_franjas` y `gestionar_tipos_cortes` son exclusivos del dueño, aunque otro rol conserve asignaciones antiguas.
- El registro público nunca acepta un rol elegido por el cliente. Los servicios validan la titularidad; no alcanza con ocultar botones en el frontend.

## 5. Contrato mínimo con el frontend

| Ruta | Entrada y resultado |
| --- | --- |
| `POST /auth/registro` | Datos de registro; crea solo clientes |
| `POST /auth/login` | Email y contraseña; devuelve token de acceso |
| `GET /disponibilidad?fecha=YYYY-MM-DD` | Devuelve franjas libres con `franja_horaria_id` y `hora` |
| `GET /tipos-cortes` | Catálogo de tipos de corte con `id`, `nombre`, `precio` y `genero`; lo consulta cualquier usuario autenticado |
| `POST /tipos-cortes` | Solo dueño; recibe `nombre`, `precio` y `genero`; devuelve `201` |
| `PATCH /tipos-cortes/{id}` | Solo dueño; actualiza `nombre`, `precio` y/o `genero` |
| `DELETE /tipos-cortes/{id}` | Solo dueño; responde `409` si el tipo tiene turnos asociados |
| `GET /mis-turnos` | Devuelve los turnos propios separados en próximos e historial |
| `POST /turnos` | Recibe `fecha`, `franja_horaria_id` y `tipo_corte_id`; devuelve `201` con `id`, `estado`, `vence_en` y `correo_enviado` |
| `POST /turnos/{id}/confirmar` | Recibe `codigo`; devuelve el estado resultante o un error de validación |
| `POST /turnos/{id}/reenviar-codigo` | Devuelve el resultado del envío y el mismo `vence_en` |
| `POST /turnos/{id}/solicitar-cancelacion` | Pasa a `cancelacion_solicitada` |
| `GET /admin/turnos?fecha=YYYY-MM-DD` | Devuelve la agenda de esa fecha, con `tipo_corte_id` en cada turno |
| `POST /admin/turnos` | Recibe `usuario_id`, `fecha`, `franja_horaria_id`, `tipo_corte_id` y `detalle` opcional; devuelve `201` con `id` y `estado: confirmado`, sin código ni correo |
| `GET /admin/disponibilidad?fecha=YYYY-MM-DD` | Disponibilidad para personal con `gestionar_turnos` |
| `POST /admin/turnos/{id}/cancelar` | Cancela directamente o acepta la solicitud |
| `POST /admin/turnos/{id}/rechazar-cancelacion` | Devuelve a `confirmado` |
| `GET /admin/franjas` | Devuelve las 70 franjas de la plantilla semanal |
| `PATCH /admin/franjas/{id}` | Recibe `habilitada`; afecta solo las nuevas reservas |
| `GET /usuarios`, `GET /usuarios/{id}` | Recepción consulta clientes; dueño consulta todas las cuentas |
| `POST /usuarios/clientes` | Alta de cliente con datos de registro; no acepta roles |
| `POST /usuarios` | Solo dueño; crea cuentas con roles opcionales, salvo admin |
| `PATCH/DELETE /usuarios/{id}` | Solo dueño; protege su cuenta y rol |
| `POST/DELETE /usuarios/{id}/roles/{rol_id}` | Asigna o quita un rol |
| `GET/POST /roles` | Lista o crea roles con permisos opcionales |
| `GET/PATCH/DELETE /roles/{id}` | Consulta, edita o elimina un rol |
| `POST/DELETE /roles/{id}/permisos/{permiso_id}` | Asigna o quita un permiso |
| `GET/POST /permisos` | Lista o crea permisos |
| `GET/PATCH/DELETE /permisos/{id}` | Consulta, edita o elimina un permiso |
| `GET /salud` | Health check público |

Usá fechas `YYYY-MM-DD`, horas de agenda `HH:MM` y fecha-hora ISO 8601 con zona para `vence_en`. `correo_enviado` indica que el servicio de correo aceptó el mensaje, no que llegó a la bandeja. Sin sesión válida: `401`. Con sesión válida pero sin el permiso de la ruta: `403`. Para un turno ajeno en rutas del cliente, responder igual que si no existiera: `404`. Ante `409` por horario ocupado, el frontend refresca la disponibilidad. Los errores de negocio llevan `detail` con `codigo` y `mensaje`.

## 6. Orden de trabajo y pruebas

Primero presentar el plan y esperar el OK. Definir modelos, migraciones y capas. Después implementar autenticación, disponibilidad y la reserva; por último, confirmar, reenviar y cancelar. Todo esto se desarrolla y prueba con PostgreSQL.

El proyecto incluye tests automatizados en `tests/`, organizados por capa (`api/`, `services/`, `middlewares/`) con pytest y `TestClient`. Cada sesión de tests crea un esquema temporal `pytest_<aleatorio>` dentro de `sysbarberia25dejunio`, aplica las migraciones, limpia y siembra antes de cada test y aísla el correo. Las guías de `docs/` describen JWT, cómo probar, roles y permisos, y las entidades `turno`, `franja_horaria` y `tipos_cortes`. Cualquier cambio de estructura se refleja primero en este archivo y después en `README.md`.

La migración a PostgreSQL ya está hecha: la URL, `timestamptz`, el bloqueo de filas y las pruebas de concurrencia reales están implementados y verificados con la suite completa.

- Dos clientes reservan a la vez el mismo horario: uno obtiene `201`, el otro `409` (prueba real de concurrencia). La misma franja en fechas diferentes se puede reservar.
- Un cliente con un turno activo intenta reservar dos horarios en paralelo: solo uno pasa. Los turnos pasados y pendientes vencidos no cuentan para el cupo.
- Un pendiente vencido libera el horario sin esperar una tarea programada; el código viejo no confirma nada.
- Si el turno empieza antes de que pasen 10 minutos, el código vence al inicio. Al quinto intento fallido se libera el horario.
- El reenvío invalida el código anterior sin alterar el plazo ni el contador. Si falla el correo, no se crea otro turno.
- Un confirmado que ya empezó va al historial y no se puede cancelar. Una solicitud abierta conserva el cupo; aceptar la libera y rechazarla mantiene la reserva.
- Cambiar la plantilla semanal no mueve turnos existentes. No se ofrecen turnos fuera de horario, los lunes, los domingos ni pasados los 30 días.
- Solo el dueño administra los tipos de corte; recepción y los clientes consultan el catálogo, y recepción puede seleccionar un tipo al cargar una reserva.
- Un cliente no puede operar sobre turnos ajenos ni acceder a rutas de admin.

Fuera de alcance: pagos, WhatsApp, feriados y cierres puntuales, múltiples barberos, asistencia, refresh tokens, recuperación de contraseña y desarrollo del frontend.

## 7. Reglas de trabajo

- Escribí clases, funciones y tablas con nombres claros en español.
- No sumes dependencias ni funciones fuera del alcance sin acordarlo.
- No hagas commits por tu cuenta. Después de cada cambio, indicá qué archivos tocaste, qué pruebas corriste, qué quedó pendiente y si sugerís un commit.
- No modifiques `AGENTS.md` ni `README.md` sin pedir permiso explícito al desarrollador y esperar su OK, aunque el cambio parezca obvio o venga incluido en otra tarea.
