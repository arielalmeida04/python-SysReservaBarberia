import logging
import math
from datetime import date, datetime

from sqlalchemy.exc import IntegrityError

from model.franja_horaria import FranjaHoraria
from model.tipos import ESTADOS_ACTIVOS, EstadoTurno
from model.turno import Turno
from model.usuario import Usuario
from repositories.franjas import FranjaRepository
from repositories.transacciones import transaccion
from repositories.turnos import TurnoRepository
from repositories.usuarios import UsuarioRepository
from services.correo import CorreoService
from utils import tiempo
from utils.codigos import generar_codigo, hashear_codigo, verificar_codigo
from utils.errores import ErrorApi

logger = logging.getLogger(__name__)

MAX_TURNOS_ACTIVOS = 2
MAX_INTENTOS_CODIGO = 5
SEGUNDOS_ENTRE_REENVIOS = 60


class TurnoService:
    def __init__(
        self,
        turnos: TurnoRepository,
        franjas: FranjaRepository,
        usuarios: UsuarioRepository,
        correo: CorreoService,
    ):
        self.turnos = turnos
        self.franjas = franjas
        self.usuarios = usuarios
        self.correo = correo

    def _inicio(self, turno: Turno, franja: FranjaHoraria) -> datetime:
        return tiempo.inicio_turno(turno.fecha, franja.hora)

    def _es_activo_futuro(
        self, turno: Turno, franja: FranjaHoraria, ahora: datetime
    ) -> bool:
        if self._inicio(turno, franja) <= ahora:
            return False
        if turno.estado == EstadoTurno.pendiente:
            return turno.vence_en > ahora
        return True

    def _estado_visible(self, turno: Turno, ahora: datetime) -> EstadoTurno:
        if turno.estado == EstadoTurno.pendiente and turno.vence_en <= ahora:
            return EstadoTurno.vencido
        return turno.estado

    def _enviar_codigo(
        self, usuario: Usuario, codigo: str, vence_en: datetime
    ) -> bool:
        try:
            return self.correo.enviar_codigo(
                usuario.email, codigo, usuario.nombre, vence_en
            )
        except Exception:
            logger.exception(
                "Error inesperado al enviar el correo de verificación."
            )
            return False

    def crear_turno(
        self,
        usuario: Usuario,
        *,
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
            with transaccion(self.turnos.sesion):
                # Serializa las altas del mismo cliente antes de contar su cupo.
                if self.usuarios.bloquear_por_id(usuario.id) is None:
                    raise ErrorApi(
                        401, "no_autenticado", "La sesión ya no es válida."
                    )

                franja = self.franjas.obtener_por_id(
                    franja_horaria_id, bloquear=True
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

                activos = self.turnos.listar_activos_de_usuario(usuario.id)
                cantidad_activos = sum(
                    1
                    for turno_activo, franja_activa in activos
                    if self._es_activo_futuro(turno_activo, franja_activa, ahora)
                )
                if cantidad_activos >= MAX_TURNOS_ACTIVOS:
                    raise ErrorApi(
                        409,
                        "limite_turnos",
                        "Ya tenés 2 turnos activos futuros. "
                        "Cancelá uno para reservar otro.",
                    )

                # Libera el horario de un pendiente vencido antes de insertar.
                self.turnos.marcar_vencidos_de_franja(
                    fecha, franja.id, ahora
                )

                codigo = generar_codigo()
                vence_en = min(ahora + tiempo.DURACION_CODIGO, inicio)
                turno = self.turnos.crear(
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
            self.turnos.sesion.rollback()
            raise ErrorApi(
                409,
                "horario_ocupado",
                "El horario ya fue ocupado. Actualizá la disponibilidad.",
            )

        if turno is None or codigo is None or vence_en is None:
            raise RuntimeError("No se pudo crear el turno.")
        correo_enviado = self._enviar_codigo(usuario, codigo, vence_en)
        return turno, correo_enviado

    def confirmar_turno(
        self,
        usuario: Usuario,
        turno_id: int,
        codigo: str,
        ahora: datetime | None = None,
    ) -> Turno:
        ahora = ahora or tiempo.ahora_utc()
        error: ErrorApi | None = None
        turno: Turno | None = None

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None or fila[0].usuario_id != usuario.id:
                raise ErrorApi(
                    404, "turno_no_encontrado", "El turno no existe."
                )
            turno, _franja = fila

            if turno.estado != EstadoTurno.pendiente:
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno no está pendiente de confirmación.",
                )

            if turno.vence_en <= ahora:
                if self.turnos.cambiar_estado_si_actual(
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
                nuevos_intentos = self.turnos.incrementar_intentos(turno.id)
                if nuevos_intentos is None:
                    error = ErrorApi(
                        409,
                        "estado_invalido",
                        "El turno ya no está pendiente de confirmación.",
                    )
                elif nuevos_intentos >= MAX_INTENTOS_CODIGO:
                    self.turnos.cambiar_estado_si_actual(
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
                confirmado = self.turnos.confirmar_atomico(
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
                    self.turnos.sesion.refresh(turno)

        if error is not None:
            raise error
        if turno is None:
            raise RuntimeError("No se pudo confirmar el turno.")
        return turno

    def reenviar_codigo(
        self,
        usuario: Usuario,
        turno_id: int,
        ahora: datetime | None = None,
    ) -> tuple[Turno, bool]:
        ahora = ahora or tiempo.ahora_utc()
        error: ErrorApi | None = None
        turno: Turno | None = None
        codigo: str | None = None
        vence_en: datetime | None = None

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None or fila[0].usuario_id != usuario.id:
                raise ErrorApi(
                    404, "turno_no_encontrado", "El turno no existe."
                )
            turno, _franja = fila

            if turno.estado != EstadoTurno.pendiente:
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "Solo se puede reenviar el código de un turno pendiente.",
                )

            if turno.vence_en <= ahora:
                if self.turnos.cambiar_estado_si_actual(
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
        correo_enviado = self._enviar_codigo(usuario, codigo, vence_en)
        return turno, correo_enviado

    def solicitar_cancelacion(
        self,
        usuario: Usuario,
        turno_id: int,
        ahora: datetime | None = None,
    ) -> Turno:
        ahora = ahora or tiempo.ahora_utc()

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None or fila[0].usuario_id != usuario.id:
                raise ErrorApi(
                    404, "turno_no_encontrado", "El turno no existe."
                )
            turno, franja = fila

            if turno.estado != EstadoTurno.confirmado:
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "Solo se puede solicitar la cancelación de un turno confirmado.",
                )
            if self._inicio(turno, franja) <= ahora:
                raise ErrorApi(
                    409,
                    "turno_iniciado",
                    "El turno ya comenzó y no se puede cancelar.",
                )

            if not self.turnos.cambiar_estado_si_actual(
                turno.id,
                EstadoTurno.confirmado,
                EstadoTurno.cancelacion_solicitada,
            ):
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno cambió de estado. Actualizá la información.",
                )
            self.turnos.sesion.refresh(turno)

        return turno

    def listar_mis_turnos(
        self,
        usuario: Usuario,
        ahora: datetime | None = None,
    ) -> tuple[
        list[tuple[Turno, FranjaHoraria, EstadoTurno]],
        list[tuple[Turno, FranjaHoraria, EstadoTurno]],
    ]:
        ahora = ahora or tiempo.ahora_utc()
        filas = self.turnos.listar_de_usuario(usuario.id)

        proximos: list[
            tuple[datetime, tuple[Turno, FranjaHoraria, EstadoTurno]]
        ] = []
        historial: list[
            tuple[datetime, tuple[Turno, FranjaHoraria, EstadoTurno]]
        ] = []

        for turno, franja in filas:
            inicio = self._inicio(turno, franja)
            elemento = (turno, franja, self._estado_visible(turno, ahora))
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
        self, fecha: date, ahora: datetime | None = None
    ) -> list[tuple[Turno, FranjaHoraria, Usuario, EstadoTurno]]:
        ahora = ahora or tiempo.ahora_utc()
        return [
            (turno, franja, usuario, self._estado_visible(turno, ahora))
            for turno, franja, usuario in self.turnos.listar_de_fecha(fecha)
        ]

    def cancelar_turno_admin(
        self, turno_id: int, ahora: datetime | None = None
    ) -> Turno:
        ahora = ahora or tiempo.ahora_utc()

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None:
                raise ErrorApi(
                    404, "turno_no_encontrado", "El turno no existe."
                )
            turno, franja = fila

            if self._inicio(turno, franja) <= ahora:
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
            if not self.turnos.cancelar_si_activo(turno.id):
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno cambió de estado. Actualizá la información.",
                )
            self.turnos.sesion.refresh(turno)

        return turno

    def rechazar_cancelacion_admin(
        self, turno_id: int, ahora: datetime | None = None
    ) -> Turno:
        ahora = ahora or tiempo.ahora_utc()

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None:
                raise ErrorApi(
                    404, "turno_no_encontrado", "El turno no existe."
                )
            turno, franja = fila

            if self._inicio(turno, franja) <= ahora:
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
            if not self.turnos.rechazar_cancelacion_si_corresponde(turno.id):
                raise ErrorApi(
                    409,
                    "estado_invalido",
                    "El turno cambió de estado. Actualizá la información.",
                )
            self.turnos.sesion.refresh(turno)

        return turno
