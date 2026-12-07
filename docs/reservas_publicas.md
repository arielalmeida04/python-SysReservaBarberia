# Reservas públicas y comprobación local

La pantalla inicial permite elegir servicio, fecha y horario sin sesión. Después
pide nombre, celular y correo. La reserva permanece pendiente hasta ingresar el
código recibido por correo. El acceso del personal abre el login existente y
consulta `/auth/me`. La interfaz pública no tiene registro, historial ni portal
de cancelaciones. Los componentes y rutas privados anteriores se conservan.

## Datos y compatibilidad

`cliente` contiene nombre completo, celular, correo normalizado único y fecha de
alta. No tiene contraseña, roles ni permisos. `usuario` conserva las cuentas,
contraseñas y relaciones de autorización existentes. Se utiliza el mismo correo
normalizado para identificar el contacto y contar el cupo, incluso entre pestañas
y entre reservas públicas, privadas y presenciales. No se verifica la propiedad
del celular ni se impide que una persona utilice varios correos.

Todo turno tiene `cliente_id`. Los turnos anteriores conservan además su
`usuario_id`, sin cambios en sus estados, fechas, códigos, intentos ni historial.
Las reservas públicas tienen `usuario_id = NULL`, incluso si el correo coincide
con una cuenta. Por eso no crean sesiones ni quedan accesibles mediante una
cuenta cuyo correo se haya escrito en el formulario. Los datos enviados se
guardan también en el turno: no reemplazan el nombre o teléfono de un contacto
o cuenta existente, y la respuesta pública solo devuelve esos datos de la
solicitud actual. La agenda muestra estos datos informados por el solicitante.

El alta de contactos desde recepción ya no exige contraseña. Un turno presencial
para un contacto con una cuenta de cliente anterior conserva también el vínculo
con esa cuenta y sus mecanismos privados de consulta y cancelación. Los
contactos sin cuenta se gestionan desde la agenda del personal. La consulta de
contactos excluye correos asociados a cuentas del personal; las cuentas completas
siguen disponibles para el dueño en Usuarios.

## Rutas

| Método y ruta | Acceso y resultado |
| --- | --- |
| `GET /publico/servicios` | Catálogo público real, sin información de clientes |
| `GET /publico/disponibilidad?fecha=YYYY-MM-DD` | Solo identificadores y horas libres |
| `POST /publico/reservas` | Nombre, celular, email, fecha, franja_horaria_id, tipo_corte_id; devuelve la reserva pendiente |
| `GET /publico/reservas/actual` | Consulta únicamente la reserva asociada a la referencia de esa pestaña; permite recuperar un resultado incierto |
| `POST /publico/reservas/confirmar` | Referencia y cuerpo `{ "codigo": "123456" }`; el código es obligatorio |
| `POST /publico/reservas/reenviar-codigo` | Referencia y límites de reenvío; no crea otro turno |
| `GET /clientes` | Personal con `consultar_clientes` |
| `POST /clientes` | Personal con `registrar_clientes`; nombre, celular y email, sin credenciales |
| `POST /admin/turnos-cliente` | `gestionar_turnos` y acceso al contacto con `consultar_clientes`; cliente_id, fecha, franja_horaria_id, tipo_corte_id y detalle opcional; confirmado directamente |

Los endpoints privados anteriores mantienen autenticación y autorización. La
agenda agrega `cliente.cliente_id`; `cliente.id` sigue siendo el ID de usuario
para reservas anteriores y es `null` para contactos sin cuenta. Este cambio
aditivo y la nulabilidad deben contemplarse en otros consumidores de la agenda.

## Referencia, duplicación y límites

Antes del POST, el navegador genera 32 bytes criptográficos y los envía como 64
caracteres hexadecimales en `X-Reserva-Token`. La referencia queda solo en memoria
de la pestaña: no se guarda en URL, localStorage ni sessionStorage, y no es un JWT.
El backend guarda una huella HMAC con separación de propósito y el secreto
`PEPPER_CODIGO`. Guardar o reenviar una referencia permite actuar únicamente sobre
esa solicitud, y confirmar sigue requiriendo el código del correo. No sirve para
consultar historial ni administrar turnos ajenos. Caduca con `vence_en`.

La misma referencia y el mismo contenido devuelven la reserva ya creada sin
repetir el alta ni el correo. Cambiar el contenido devuelve `409`. Se comprueba
otra vez bajo el bloqueo del contacto para resolver reintentos simultáneos. Ante
un corte de red, la interfaz conserva datos y referencia, permite consultar el
resultado y solo repite el POST por acción explícita con esa misma clave. Tras
cerrar o recargar la pestaña se pierde la referencia; un pendiente se libera al
vencer. No se implementa recuperación por correo ni un panel público.

Se conservan: 2 turnos activos futuros por contacto; 10 minutos de confirmación o
hasta el inicio, lo que ocurra antes; 5 intentos fallidos; 60 segundos entre
reenvíos. Los bloqueos de contacto y franja, el índice parcial único de fecha y
franja y las transacciones protegen el cupo. El código se relee después de bloquear
el turno, también cuando un reenvío concurrente lo haya sustituido.

Los contadores de `limite_publico` se comparten mediante PostgreSQL y bloqueos de
fila. Sus claves HMAC no almacenan correos o IP en claro. Las ventanas son fijas y
se reinician al siguiente acceso después de vencer:

| Operación | Límite |
| --- | --- |
| Cualquier ruta pública, por origen | 120 por minuto |
| Intentos de alta, por origen | 20 cada 10 minutos |
| Intentos de confirmación, por origen / correo | 30 / 10 cada 10 minutos |
| Intentos de reenvío, por origen | 20 cada 10 minutos |
| Intentos de envío, por origen | 12 cada 10 minutos |
| Intentos de envío, por correo | 4 cada 10 minutos y 12 por día |

También cuentan los intentos fallidos; un rechazo devuelve `429` con
`Retry-After`. Las solicitudes rechazadas por el plazo de reenvío pueden consumir
el límite agregado de intentos. Las claves de los contadores se reutilizan, pero
no se agregó una tarea de purga de identidades antiguas. No hay CAPTCHA ni
dependencias externas. En local se ejecuta Uvicorn con `--no-proxy-headers` para
que un cliente no pueda elegir su origen mediante `X-Forwarded-For`. Si se agrega
un proxy confiable, hay que configurar expresamente sus IP admitidas.

El correo se envía después del commit. Un fallo devuelve la reserva con
`correo_enviado: false`, sin perderla. La aceptación por SMTP no garantiza entrega
en la bandeja. Los logs no incluyen cuerpo, referencia, código, hash ni texto de
errores SMTP que pueda contener esos datos.

## Migración y entorno preparado

Nueva migración: `0003_clientes_reserva_publica`, posterior a
`0002_tipos_cortes`. Copia los contactos de las cuentas existentes, completa
`turno.cliente_id`, permite `usuario_id` nulo y agrega los campos del protocolo
público y los contadores. No se modificaron las migraciones previas. No tiene un
`downgrade` destructivo: revertir requiere restaurar un respaldo comprobado.

El 6 de diciembre de 2026 se creó una base nueva y separada,
`barberia_prueba_8b948bff`, en PostgreSQL 18.4 local (`127.0.0.1:55432`). No se
modificaron las bases existentes. El `.env` de la raíz, ignorado por Git, apunta
solo a esa base de prueba y contiene secretos locales nuevos. La configuración
para pytest está en `frontend/.cache/.env.pruebas`, también ignorada.

La base de prueba quedó migrada y sembrada con las 70 franjas y el servicio
inicial. Tiene un dueño de demostración: su correo y contraseña están en
`ADMIN_EMAIL` y `ADMIN_CONTRASENA` del `.env` local. No publicar ese archivo.
`SMTP_HOST` está vacío: al probar manualmente se obtiene una reserva pendiente
con aviso de fallo de correo; no sale ningún mensaje. Las pruebas automatizadas
interceptan el correo y usan el código capturado para verificar la confirmación.
El envío y la recepción de correo real siguen pendientes de configuración.

La migración de la base de trabajo con datos reales **no se aplicó**. Antes de
hacerlo: confirmar la conexión de destino, obtener y comprobar un respaldo,
probar su restauración en otra base, ensayar allí la migración y contrastar
cuentas, roles, estados, cantidades y vínculos. No ejecutar reset, `create_all`
ni seeds concurrentes sobre la base existente. `AGENTS.md` y `README.md` no se
modificaron; la propuesta de actualización es describir Cliente, las rutas
públicas, la agenda con ID de contacto y la variable de pruebas separada.

## Comandos (PowerShell desde la raíz del proyecto)

Iniciar el backend con la configuración local preparada, si no está ejecutándose:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
```

En otra terminal, iniciar el frontend:

```powershell
npm.cmd --prefix frontend run dev
```

Abrir `http://127.0.0.1:5173`. Vite envía `/api` a `127.0.0.1:8000`.
Los puertos son fijos; si ya están ocupados por estas instancias no abrir otra.
PostgreSQL debe estar disponible en el puerto indicado en el `.env`.

Pruebas y comprobaciones:

```powershell
$env:URL_BASE_DATOS_PRUEBA = (Get-Content -Encoding UTF8 frontend/.cache/.env.pruebas).Split('=', 2)[1]
.\.venv\Scripts\python.exe -m pytest -q --basetemp=frontend/.cache/pytest
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

La suite exige `URL_BASE_DATOS_PRUEBA` y rechaza `sysbarberia25dejunio`. Crea,
migra y elimina únicamente sus esquemas `pytest_*` dentro de la base indicada;
el esquema de la demo permanece. El test de migración crea además un esquema
temporal en revisión 0002, carga datos sintéticos en todos los estados, aplica
0003 y comprueba conservación, login, identidad e historial.

Para preparar de nuevo **otra base de prueba vacía**, configurar primero su URL
y los secretos en el entorno o `.env`, y luego ejecutar:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.inicializar
```

## Alcance de la verificación

Resultado del 6 de diciembre de 2026: **86 tests de pytest y 46 de Vitest
aprobados**; `typecheck`, compilación Vite y comprobación de sintaxis de los 97
archivos Python correctos. `git diff --check` sin errores. Pytest informa dos
advertencias de deprecación de dependencias existentes (telemetría OpenTelemetry
y TestClient/httpx); no se agregaron bibliotecas.

Pytest usa la API y PostgreSQL reales, incluidos bloqueos y concurrencia; el
correo es simulado. Vitest usa fetch simulado. Se comprobó además HTTP real
mediante Vite y Uvicorn: catálogo, disponibilidad, alta, reintento con la misma
referencia, consulta, login, `/auth/me`, agenda y cancelación por el dueño. La
reserva sintética de esa comprobación se conserva cancelada en la base de prueba.

La revisión visual en escritorio y celular quedó pendiente: el conector de
navegador no estaba disponible y Computer Use detuvo el acceso a Opera porque
no pudo determinar con confianza la URL activa. La aprobación de tests no
sustituye esa revisión ni verifica la entrega de un correo real.

## Archivos de la adaptación

- Flujo público: `api/publico.py`, `model/esquemas/publico.py`,
  `services/reservas_publicas.py`, `utils/referencias.py`.
- Contactos: `model/cliente.py`, `repositories/clientes.py`,
  `services/clientes.py`, `api/clientes.py`.
- Límites persistentes: `model/limite_publico.py`,
  `repositories/limites_publicos.py`, `services/limites_publicos.py`.
- Persistencia y compatibilidad: `model/turno.py`, `model/__init__.py`,
  `repositories/turnos.py`, `services/reservas.py`,
  `services/verificacion_turnos.py`, `services/consulta_turnos.py`,
  `services/turnos.py`, `services/autenticacion.py`, `services/usuarios.py`,
  `services/correo.py`, `api/admin.py`, `model/esquemas/admin.py`,
  `dependencies.py`, `main.py` y la migración 0003.
- Frontend: `App.tsx`, `types.ts`, `api/http.ts`, `api/turnos.ts`,
  `api/administracion.ts`, `componentes/Cabecera.tsx`, `Login.tsx`,
  `ReservarTurno.tsx`, `ConfirmarTurno.tsx`, `Clientes.tsx`,
  `TurnoPresencial.tsx` y `estilos.css`, dentro de `frontend/src/`.
- Pruebas: `tests/conftest.py`, `tests/api/test_reservas_publicas.py`,
  `tests/api/test_concurrencia.py`, `tests/services/test_migracion_clientes.py`,
  `frontend/src/App.test.tsx`, `frontend/src/api/http.test.ts` y
  `frontend/src/componentes/ReservarTurno.test.tsx`.

Se conservaron los cambios locales previos de `/auth/me` en `api/login.py` y
`model/esquemas/auth.py`, así como el diseño y los temas del frontend. No se
hicieron commits, push, merge ni despliegues.
