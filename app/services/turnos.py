import logging
import math
from datetime import date, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import tiempo
from app.errores import ErrorApi
from app.models.franja_horaria import FranjaHoraria
from app.models.tipos import ESTADOS_ACTIVOS, EstadoTurno
from app.models.turno import Turno
from app.models.usuario import Usuario
from app.repositories import franjas as repo_franjas
from app.repositories import turnos as repo_turnos
from app.repositories import usuarios as repo_usuarios
from app.repositories.transacciones import transaccion
from app.security.codigos import generar_codigo, hashear_codigo, verificar_codigo
from app.services import correo

logger = logging.getLogger(__name__)

MAX_TURNOS_ACTIVOS = 2
MAX_INTENTOS_CODIGO = 5
SEGUNDOS_ENTRE_REENVIOS = 60


def _inicio(turno: Turno, franja: FranjaHoraria) -> datetime:
    return tiempo.inicio_turno(turno.fecha, franja.hora)


def _es_activo_futuro(
    turno: Turno, franja: FranjaHoraria, ahora: datetime
) -> bool:
    if _inicio(turno, franja) <= ahora:
        return False
    if turno.estado == EstadoTurno.pendiente:
        return turno.vence_en > ahora
    return True


def _estado_visible(turno: Turno, ahora: datetime) -> EstadoTurno:
    if turno.estado == EstadoTurno.pendiente and turno.vence_en <= ahora:
        return EstadoTurno.vencido
    return turno.estado


def _enviar_codigo(
    usuario: Usuario, codigo: str, vence_en: datetime
) -> bool:
    try:
        return correo.enviar_codigo(
            usuario.email, codigo, usuario.nombre, vence_en
        )
    except Exception:
        logger.exception("Error inesperado al enviar el correo de verificación.")
        return False


def crear_turno(
    sesion: Session,
    usuario: Usuario,
    fecha: date,
    franja_horaria_id: int,
    detalle: str | None = None,
    ahora: datetime | None = None,
) -> tuple[Turno, bool]:
    ahora = ahora or tiempo.ahora_utc()
    hoy, limite = tiempo.rango_fechas_permitidas(ahora)
    if fecha < hoy or fecha > limite:
        raise ErrorApi(
            400,
            "fecha_fuera_de_rango",
            f"La fecha debe estar entre {hoy.isoformat()} y {limite.isoformat()}.",
        )
    if fecha.isoweekday() not in tiempo.DIAS_ATENCION:
        raise ErrorApi(
            400,
            "dia_no_habilitado",
            "La barbería no atiende ese día.",
        )

    codigo: str | None = None
    vence_en: datetime | None = None
    turno: Turno | None = None

    try:
        with transaccion(sesion):
            # Serializa las altas del mismo cliente antes de contar su cupo.
            if repo_usuarios.bloquear_por_id(sesion, usuario.id) is None:
                raise ErrorApi(
                    401, "no_autenticado", "La sesión ya no es válida."
                )

            franja = repo_franjas.obtener_por_id(
                sesion, franja_horaria_id, bloquear=True
            )
            if franja is None:
                raise ErrorApi(
                    404, "franja_no_encontrada", "La franja no existe."
                )
            if franja.dia != fecha.isoweekday():
                raise ErrorApi(
                    400,
                    "franja_no_corresponde_al_dia",
                    "La franja no corresponde al día de la fecha indicada.",
                )
            if not franja.habilitada:
                raise ErrorApi(
                    409,
                    "franja_deshabilitada",
                    "La franja ya no admite nuevas reservas.",
                )

            inicio = tiempo.inicio_turno(fecha, franja.hora)
            if inicio <= ahora:
                raise ErrorApi(
                    400,
                    "horario_pasado",
                    "El horario del turno ya comenzó.",
                )

            activos = repo_turnos.listar_activos_de_usuario(sesion, usuario.id)
            cantidad_activos = sum(
                1
                for turno_activo, franja_activa in activos
                if _es_activo_futuro(turno_activo, franja_activa, ahora)
            )
            if cantidad_activos >= MAX_TURNOS_ACTIVOS:
                raise ErrorApi(
                    409,
                    "limite_turnos",
                    "Ya tenés 2 turnos activos futuros. Cancelá uno para reservar otro.",
                )

            # Libera el horario de un pendiente vencido antes de insertar.
            repo_turnos.marcar_vencidos_de_franja(
                sesion, fecha, franja.id, ahora
            )

            codigo = generar_codigo()
            vence_en = min(ahora + tiempo.DURACION_CODIGO, inicio)
            turno = repo_turnos.crear(
                sesion,
                usuario_id=usuario.id,
                franja_horaria_id=franja.id,
                fecha=fecha,
                estado=EstadoTurno.pendiente,
                codigo_verificacion_hash=hashear_codigo(codigo),
                vence_en=vence_en,
                ultimo_envio_codigo_en=ahora,
                detalle=detalle,
            )
    except IntegrityError:
        sesion.rollback()
        raise ErrorApi(
            409,
            "horario_ocupado",
            "El horario ya fue ocupado. Actualizá la disponibilidad.",
        )

    if turno is None or codigo is None or vence_en is None:
        raise RuntimeError("No se pudo crear el turno.")
    correo_enviado = _enviar_codigo(usuario, codigo, vence_en)
    return turno, correo_enviado


def confirmar_turno(
    sesion: Session,
    usuario: Usuario,
    turno_id: int,
    codigo: str,
    ahora: datetime | None = None,
) -> Turno:
    ahora = ahora or tiempo.ahora_utc()
    error: ErrorApi | None = None
    turno: Turno | None = None

    with transaccion(sesion):
        fila = repo_turnos.obtener_con_franja(
            sesion, turno_id, bloquear=True
        )
        if fila is None or fila[0].usuario_id != usuario.id:
            raise ErrorApi(404, "turno_no_encontrado", "El turno no existe.")
        turno, _franja = fila

        if turno.estado != EstadoTurno.pendiente:
            raise ErrorApi(
                409,
                "estado_invalido",
                "El turno no está pendiente de confirmación.",
            )

        if turno.vence_en <= ahora:
            if repo_turnos.cambiar_estado_si_actual(
                sesion,
                turno.id,
                EstadoTurno.pendiente,
                EstadoTurno.vencido,
                limpiar_codigo=True,
            ):
                error = ErrorApi(
                    409,
                    "plazo_vencido",
                    "El plazo para confirmar el turno venció.",
                )
            else:
                error = ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno ya no está pendiente de confirmación.",
                )
        elif not verificar_codigo(codigo, turno.codigo_verificacion_hash):
            nuevos_intentos = repo_turnos.incrementar_intentos(
                sesion, turno.id
            )
            if nuevos_intentos is None:
                error = ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno ya no está pendiente de confirmación.",
                )
            elif nuevos_intentos >= MAX_INTENTOS_CODIGO:
                repo_turnos.cambiar_estado_si_actual(
                    sesion,
                    turno.id,
                    EstadoTurno.pendiente,
                    EstadoTurno.vencido,
                    limpiar_codigo=True,
                )
                error = ErrorApi(
                    409,
                    "codigo_agotado",
                    "Se agotaron los intentos. El turno quedó vencido.",
                    intentos_restantes=0,
                )
            else:
                error = ErrorApi(
                    400,
                    "codigo_invalido",
                    "El código no es válido.",
                    intentos_restantes=MAX_INTENTOS_CODIGO - nuevos_intentos,
                )
        else:
            confirmado = repo_turnos.confirmar_atomico(
                sesion,
                turno.id,
                turno.codigo_verificacion_hash or "",
                ahora,
            )
            if not confirmado:
                error = ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno ya no está pendiente de confirmación.",
                )
            else:
                sesion.refresh(turno)

    if error is not None:
        raise error
    if turno is None:
        raise RuntimeError("No se pudo confirmar el turno.")
    return turno


def reenviar_codigo(
    sesion: Session,
    usuario: Usuario,
    turno_id: int,
    ahora: datetime | None = None,
) -> tuple[Turno, bool]:
    ahora = ahora or tiempo.ahora_utc()
    error: ErrorApi | None = None
    turno: Turno | None = None
    codigo: str | None = None
    vence_en: datetime | None = None

    with transaccion(sesion):
        fila = repo_turnos.obtener_con_franja(
            sesion, turno_id, bloquear=True
        )
        if fila is None or fila[0].usuario_id != usuario.id:
            raise ErrorApi(404, "turno_no_encontrado", "El turno no existe.")
        turno, _franja = fila

        if turno.estado != EstadoTurno.pendiente:
            raise ErrorApi(
                409,
                "estado_invalido",
                "Solo se puede reenviar el código de un turno pendiente.",
            )

        if turno.vence_en <= ahora:
            if repo_turnos.cambiar_estado_si_actual(
                sesion,
                turno.id,
                EstadoTurno.pendiente,
                EstadoTurno.vencido,
                limpiar_codigo=True,
            ):
                error = ErrorApi(
                    409,
                    "plazo_vencido",
                    "El plazo para confirmar el turno venció.",
                )
            else:
                error = ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno ya no está pendiente de confirmación.",
                )
        elif turno.ultimo_envio_codigo_en is not None:
            transcurrido = (
                ahora - turno.ultimo_envio_codigo_en
            ).total_seconds()
            if transcurrido < SEGUNDOS_ENTRE_REENVIOS:
                restantes = math.ceil(
                    SEGUNDOS_ENTRE_REENVIOS - transcurrido
                )
                error = ErrorApi(
                    429,
                    "reenvio_reciente",
                    f"Esperá {restantes} segundos para reenviar el código.",
                    segundos_restantes=restantes,
                )

        if error is None:
            codigo = generar_codigo()
            turno.codigo_verificacion_hash = hashear_codigo(codigo)
            turno.ultimo_envio_codigo_en = ahora
            vence_en = turno.vence_en

    if error is not None:
        raise error
    if turno is None or codigo is None or vence_en is None:
        raise RuntimeError("No se pudo reenviar el código.")
    correo_enviado = _enviar_codigo(usuario, codigo, vence_en)
    return turno, correo_enviado


def solicitar_cancelacion(
    sesion: Session,
    usuario: Usuario,
    turno_id: int,
    ahora: datetime | None = None,
) -> Turno:
    ahora = ahora or tiempo.ahora_utc()

    with transaccion(sesion):
        fila = repo_turnos.obtener_con_franja(
            sesion, turno_id, bloquear=True
        )
        if fila is None or fila[0].usuario_id != usuario.id:
            raise ErrorApi(404, "turno_no_encontrado", "El turno no existe.")
        turno, franja = fila

        if turno.estado != EstadoTurno.confirmado:
            raise ErrorApi(
                409,
                "estado_invalido",
                "Solo se puede solicitar la cancelación de un turno confirmado.",
            )
        if _inicio(turno, franja) <= ahora:
            raise ErrorApi(
                409,
                "turno_iniciado",
                "El turno ya comenzó y no se puede cancelar.",
            )

        if not repo_turnos.cambiar_estado_si_actual(
            sesion,
            turno.id,
            EstadoTurno.confirmado,
            EstadoTurno.cancelacion_solicitada,
        ):
            raise ErrorApi(
                409,
                "estado_invalido",
                "El turno cambió de estado. Actualizá la información.",
            )
        sesion.refresh(turno)

    return turno


def listar_mis_turnos(
    sesion: Session,
    usuario: Usuario,
    ahora: datetime | None = None,
) -> tuple[
    list[tuple[Turno, FranjaHoraria, EstadoTurno]],
    list[tuple[Turno, FranjaHoraria, EstadoTurno]],
]:
    ahora = ahora or tiempo.ahora_utc()
    filas = repo_turnos.listar_de_usuario(sesion, usuario.id)

    proximos: list[
        tuple[datetime, tuple[Turno, FranjaHoraria, EstadoTurno]]
    ] = []
    historial: list[
        tuple[datetime, tuple[Turno, FranjaHoraria, EstadoTurno]]
    ] = []

    for turno, franja in filas:
        inicio = _inicio(turno, franja)
        elemento = (turno, franja, _estado_visible(turno, ahora))
        if inicio > ahora:
            proximos.append((inicio, elemento))
        else:
            historial.append((inicio, elemento))

    proximos.sort(key=lambda par: par[0])
    historial.sort(key=lambda par: par[0], reverse=True)

    return [elemento for _, elemento in proximos], [
        elemento for _, elemento in historial
    ]


def listar_agenda_admin(
    sesion: Session, fecha: date, ahora: datetime | None = None
) -> list[tuple[Turno, FranjaHoraria, Usuario, EstadoTurno]]:
    ahora = ahora or tiempo.ahora_utc()
    return [
        (turno, franja, usuario, _estado_visible(turno, ahora))
        for turno, franja, usuario in repo_turnos.listar_de_fecha(
            sesion, fecha
        )
    ]


def cancelar_turno_admin(
    sesion: Session,
    turno_id: int,
    ahora: datetime | None = None,
) -> Turno:
    ahora = ahora or tiempo.ahora_utc()

    with transaccion(sesion):
        fila = repo_turnos.obtener_con_franja(
            sesion, turno_id, bloquear=True
        )
        if fila is None:
            raise ErrorApi(404, "turno_no_encontrado", "El turno no existe.")
        turno, franja = fila

        if _inicio(turno, franja) <= ahora:
            raise ErrorApi(
                409,
                "turno_iniciado",
                "El turno ya comenzó y no se puede cancelar.",
            )
        if turno.estado not in ESTADOS_ACTIVOS:
            raise ErrorApi(
                409,
                "estado_invalido",
                "El turno no se puede cancelar en su estado actual.",
            )
        if not repo_turnos.cancelar_si_activo(sesion, turno.id):
            raise ErrorApi(
                409,
                "estado_invalido",
                "El turno cambió de estado. Actualizá la información.",
            )
        sesion.refresh(turno)

    return turno


def rechazar_cancelacion_admin(
    sesion: Session,
    turno_id: int,
    ahora: datetime | None = None,
) -> Turno:
    ahora = ahora or tiempo.ahora_utc()

    with transaccion(sesion):
        fila = repo_turnos.obtener_con_franja(
            sesion, turno_id, bloquear=True
        )
        if fila is None:
            raise ErrorApi(404, "turno_no_encontrado", "El turno no existe.")
        turno, franja = fila

        if _inicio(turno, franja) <= ahora:
            raise ErrorApi(
                409,
                "turno_iniciado",
                "El turno ya comenzó y no se puede modificar.",
            )
        if turno.estado != EstadoTurno.cancelacion_solicitada:
            raise ErrorApi(
                409,
                "estado_invalido",
                "El turno no tiene una solicitud de cancelación pendiente.",
            )
        if not repo_turnos.rechazar_cancelacion_si_corresponde(
            sesion, turno.id
        ):
            raise ErrorApi(
                409,
                "estado_invalido",
                "El turno cambió de estado. Actualizá la información.",
            )
        sesion.refresh(turno)

    return turno


def listar_franjas_admin(sesion: Session) -> list[FranjaHoraria]:
    return repo_franjas.listar_todas(sesion)


def cambiar_habilitada_franja(
    sesion: Session, franja_id: int, habilitada: bool
) -> FranjaHoraria:
    with transaccion(sesion):
        franja = repo_franjas.obtener_por_id(
            sesion, franja_id, bloquear=True
        )
        if franja is None:
            raise ErrorApi(404, "franja_no_encontrada", "La franja no existe.")
        repo_franjas.actualizar_habilitada(sesion, franja, habilitada)

    return franja
