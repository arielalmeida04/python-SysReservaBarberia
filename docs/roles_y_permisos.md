# Roles y permisos

Se mantienen las tablas usuario, rol, permiso, usuario_rol y rol_permiso.
La entidad `tipos_cortes` agrega su propia tabla y una FK desde `turno`; no se
modifica el modelo de RBAC.

## Política

| Capacidad | Cliente | Recepcionista | Dueño (admin) |
| --- | --- | --- | --- |
| Reservar por internet y consultar turnos propios | Sí | Sí, si además tiene `turnos_propios` | Sí |
| Ver agenda y resolver cancelaciones | No | Sí | Sí |
| Consultar datos de clientes | No | Sí | Sí |
| Dar de alta clientes | Registro propio | Sí, rol cliente fijo | Sí |
| Cargar turnos presenciales confirmados | No | Sí | Sí |
| Consultar tipos de corte y precios | Sí | Sí | Sí |
| Administrar tipos de corte y precios | No | No | Sí |
| Administrar cuentas existentes y asignar roles | No | No | Sí |
| Administrar roles, permisos y franjas | No | No | Sí |
| Crear otro dueño o quitar/eliminar al actual | No | No | No |

El rol `admin` identifica al dueño único. Su acceso no depende de las relaciones
rol_permiso; sigue sujeto a las reglas de reservas y a la titularidad de las
rutas personales. El registro público nunca asigna admin.

El dueño se provisiona con `python -m scripts.inicializar`. Si ya existe otro,
el seed rechaza un email distinto. Repetir el mismo actualiza sus datos como
antes. No se implementa transferencia de titularidad. La protección vive en la
API y el seed secuencial; no es una restricción SQL de unicidad. No ejecutar
seeds concurrentes. Una base con varios dueños requiere revisión manual.

## Catálogo

- `turnos_propios`: reserva, código, consulta y solicitud de cancelación propios.
- `gestionar_turnos`: agenda, disponibilidad del personal, reserva presencial y cancelaciones.
- `consultar_clientes`: listado y consulta de clientes sin funciones de personal.
- `registrar_clientes`: alta con rol cliente fijo.
- `gestionar_usuarios`, `gestionar_roles`, `gestionar_permisos`,
  `gestionar_franjas` y `gestionar_tipos_cortes`: exclusivos del dueño; no se
  delegan a otros roles. Asignaciones antiguas a otros roles no habilitan estas
  operaciones.

El seed asigna turnos_propios al cliente, todos los permisos al dueño y los
tres permisos operativos a recepcionista. También carga el tipo de corte inicial
**Corte de pelo + barba** sin duplicarlo. Crear el rol no asigna automáticamente
usuarios existentes: el dueño elige a quién incorporarlo. Roles y permisos
base no se pueden renombrar ni eliminar.

### Tipos de corte

`gestionar_tipos_cortes` es exclusivo del dueño. `GET /tipos-cortes` está
disponible para cualquier usuario autenticado: el cliente compara precios y
recepción selecciona el servicio al cargar un turno. `POST`, `PATCH` y `DELETE`
se validan con `@protected` y con `TipoCorteService`, que exige al dueño;
recepción y los clientes reciben `403`.

El seed carga **Corte de pelo + barba** sin duplicarlo ni sobrescribir cambios
posteriores. Un nombre repetido responde `409 tipo_corte_duplicado`; eliminar un
tipo con turnos asociados responde `409 tipo_corte_en_uso` (FK `RESTRICT`).

## Validación

La dependencia global JWT carga al usuario y sus roles actuales de la base.
AutenticacionService.tiene_permiso aplica la política antes de ejecutar la ruta.
El JWT no almacena permisos: una revocación rige en el siguiente request.
Los servicios de cuentas, roles y permisos también exigen al dueño para administrar.
El alta de clientes y la reserva presencial verifican su permiso en el servicio.

## Rutas

| Ruta | Acceso |
| --- | --- |
| GET /usuarios, GET /usuarios/{id} | consultar_clientes; dueño ve todas las cuentas |
| POST /usuarios/clientes | registrar_clientes; DTO de registro sin roles elegibles |
| POST /usuarios, PATCH/DELETE /usuarios/{id} | Solo dueño |
| POST/DELETE /usuarios/{id}/roles/{rol_id} | Solo dueño; protege el rol admin |
| /roles, /permisos y sus subrutas | Solo dueño |
| GET/POST /admin/turnos y cancelaciones | gestionar_turnos |
| GET /admin/disponibilidad?fecha=YYYY-MM-DD | gestionar_turnos |
| GET /admin/franjas, PATCH /admin/franjas/{id} | Solo dueño |
| GET /tipos-cortes | Cualquier usuario autenticado |
| POST/PATCH/DELETE /tipos-cortes y subrutas | Solo dueño; recepción recibe 403 |

Recepción no consulta cuentas del dueño o del personal mediante /usuarios:
los IDs excluidos responden 404. Se considera cliente a una cuenta con rol
cliente, sin rol admin ni permisos diferentes de turnos_propios. Las agendas
conservan los datos de los titulares de sus turnos. Ninguna respuesta incluye
contraseñas ni hashes.

## Atención presencial

1. Consultar cliente; si no existe, usar POST /usuarios/clientes con nombre,
   apellido, celular, email y contraseña. No se admite elegir roles ni permisos.
2. Consultar GET /admin/disponibilidad?fecha=YYYY-MM-DD.
3. Enviar POST /admin/turnos con usuario_id, fecha, franja_horaria_id,
   tipo_corte_id y detalle opcional. Devuelve 201 con id y estado confirmado.

No se genera ni envía código. Se reutilizan las reglas de fecha, franja
habilitada, horario libre y máximo dos turnos activos futuros del cliente.
La columna obligatoria vence_en guarda el inicio del turno: no representa
una confirmación pendiente. El cliente puede solicitar cancelación y recepción
o el dueño pueden cancelarlo. La reserva por internet mantiene el flujo con código.

El cupo se garantiza en PostgreSQL con el bloqueo de la fila del cliente y el
índice único parcial; ver `docs/turnos_y_franjas.md`.

La titularidad se valida en `services/reservas.py`, `services/verificacion_turnos.py`
y `services/cancelacion_turnos.py`; `services/consulta_turnos.py` filtra turnos
propios. Las rutas personales responden `404` ante turnos ajenos.
