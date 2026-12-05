# Turnos y franjas horarias

Este documento describe las entidades de agenda, el catálogo de tipos de corte y
dónde viven sus reglas. Las reglas generales del sistema están en `AGENTS.md` y
el contrato HTTP en `README.md`.

Relaciones:

```text
turno -> usuario
turno -> franja_horaria
turno -> tipos_cortes
```

## `franja_horaria`

Es una **plantilla semanal**, no un turno concreto.

| Campo | Regla |
| --- | --- |
| `id` | Clave primaria. |
| `dia` | Día ISO (1 = lunes, 7 = domingo). Se siembran los días 2 a 6. |
| `hora` | Hora local de inicio del bloque (`HH:MM`). |
| `habilitada` | Si admite **nuevas** reservas. |

- La combinación `(dia, hora)` es única y hay 70 franjas: 7 de 09:30 a 12:30 y
  7 de 16:30 a 19:30, de martes a sábado.
- Una reserva **no cambia** `habilitada`. Si la franja ya tiene turnos, no se
  editan su día ni su hora ni se borra: se deshabilita y se usa otra.
- Los turnos existentes conservan su horario aunque cambie la plantilla.

La gestión está en `services/franjas.py` (`FranjaService`): `listar_todas` y
`cambiar_habilitada`. Las rutas son `GET /admin/franjas` y
`PATCH /admin/franjas/{id}`, con permiso `gestionar_franjas`, exclusivo del dueño.

## `tipos_cortes`

Catálogo de servicios y precios que se puede asignar a una reserva.

| Campo | Regla |
| --- | --- |
| `id` | Clave primaria. |
| `nombre` | Nombre único del tipo de corte o servicio. |
| `precio` | `Numeric(10,2)`, mayor o igual a cero. |
| `genero` | `UNISEX`, `MASCULINO` o `FEMENINO`. |

El seed carga **Corte de pelo + barba** (12000, `UNISEX`) de forma idempotente.
Solo el dueño crea, modifica o elimina tipos de corte; recepción y los clientes
consultan el catálogo. La FK `turno.tipo_corte_id` usa `RESTRICT`: un tipo con
turnos asociados no se elimina. El ORM expone la relación bidireccional
`Turno.tipo_corte` / `TipoCorte.turnos`. La gestión está en
`services/tipos_cortes.py` y las rutas `GET /tipos-cortes` y
`POST/PATCH/DELETE /tipos-cortes`.

`POST /turnos` y `POST /admin/turnos` reciben `tipo_corte_id` obligatorio y
validan que exista antes de crear la reserva. Las respuestas `TurnoSalida` y
`AdminTurnoSalida` incluyen ese id para que el frontend muestre el servicio
reservado.

## `turno`

Es una reserva concreta: fecha local, franja, titular, tipo de corte y estado.

| Campo | Regla |
| --- | --- |
| `id` | Clave primaria. |
| `usuario_id` / `franja_horaria_id` | Foreign keys obligatorias. |
| `tipo_corte_id` | FK obligatoria a `tipos_cortes`; identifica el servicio reservado. |
| `fecha` | Fecha local concreta (`YYYY-MM-DD`). |
| `estado` | `pendiente`, `confirmado`, `cancelacion_solicitada`, `cancelado` o `vencido`. |
| `codigo_verificacion_hash` | HMAC-SHA256 del código con `PEPPER_CODIGO`. Nunca se expone. |
| `intentos_codigo` | Intentos fallidos de confirmación; empieza en 0. |
| `ultimo_envio_codigo_en` | Instante del último envío; limita reenvíos a uno por minuto. |
| `vence_en` | Plazo UTC para pendientes; en presenciales confirmados conserva el inicio del turno por compatibilidad. |
| `detalle` | Observación opcional del cliente. |

### Estados

| Desde | Se puede pasar a |
| --- | --- |
| `pendiente` | `confirmado` (código válido a tiempo), `vencido` (plazo o 5 intentos), `cancelado` (admin). |
| `confirmado` | `cancelacion_solicitada` (titular) o `cancelado` (admin), siempre antes del inicio. |
| `cancelacion_solicitada` | `confirmado` (rechazo) o `cancelado` (aceptación). |
| `cancelado`, `vencido` | No admiten cambios. |

El estado describe la **reserva**, no la asistencia: `confirmado` no significa
atendido. `Próximos` e `Historial` se separan comparando el inicio con la hora
actual. Un `pendiente` con `vence_en` pasado se muestra como `vencido` aunque la
fila todavía no se haya actualizado.

Una solicitud de cancelación **no libera el cupo**; aceptarla sí. Si el turno
empieza sin respuesta del dueño, la solicitud queda en el historial.

### Servicios

El dueño y recepción también pueden cargar una reserva presencial mediante
`POST /admin/turnos`, indicando el `usuario_id` del cliente y el `tipo_corte_id`.
Nace confirmada,
sin código ni correo; conserva las validaciones de fecha, franja, disponibilidad
y cupo. `POST /usuarios/clientes` permite dar de alta al cliente si no tiene
cuenta. El permiso `gestionar_turnos` permite al personal cancelar reservas
y resolver solicitudes; la administración de cuentas y franjas sigue siendo
exclusiva del dueño.

`services/turnos.py` es solo una **fachada** con las mismas firmas públicas que
usa la API. El comportamiento está repartido:

| Servicio | Responsabilidad |
| --- | --- |
| `services/reservas.py` | Disponibilidad y alta; valida fecha, día, franja, tipo de corte, horario futuro y cupo de 2 turnos activos. |
| `services/verificacion_turnos.py` | Confirmación y reenvío: valida titularidad, estado, plazo, código, intentos y minuto de espera. |
| `services/cancelacion_turnos.py` | Solicitud del cliente, cancelación directa del admin y rechazo de solicitudes. |
| `services/consulta_turnos.py` | Turnos propios separados en próximos/historial y agenda del administrador. |

El código de confirmación se genera, hashea y verifica con las funciones puras
de `utils/codigos.py`. El envío está en `services/correo.py` y siempre ocurre
**después** de confirmar la transacción; si falla, la reserva igual se crea y la
API responde `correo_enviado: false`.

### Restricciones de concurrencia en PostgreSQL

- La defensa final contra duplicados es el índice único parcial sobre
  `(fecha, franja_horaria_id)` para `pendiente`, `confirmado` y
  `cancelacion_solicitada`.
- PostgreSQL bloquea filas: la reserva toma `SELECT ... FOR UPDATE` sobre el
  usuario y la franja dentro de la misma transacción, así las altas del mismo
  cliente se serializan.
- Las pruebas reales de concurrencia (dos clientes al mismo horario, mismo
  cliente reservando dos turnos en paralelo) están en
  `tests/api/test_concurrencia.py` y corren con commits reales.
