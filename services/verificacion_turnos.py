import math
from datetime import datetime

from model.tipos import EstadoTurno
from model.turno import Turno
from model.usuario import Usuario
from repositories.transacciones import transaccion
from repositories.turnos import TurnoRepository
from services.correo import CorreoService
from utils import tiempo
from utils.codigos import generar_codigo, hashear_codigo, verificar_codigo
from utils.errores import ErrorApi

MAX_INTENTOS_CODIGO = 5
SEGUNDOS_ENTRE_REENVIOS = 60


class VerificacionTurnoService:
    def __init__(self, turnos: TurnoRepository, correo: CorreoService):
        self.turnos = turnos
        self.correo = correo

    def _vencer_pendiente(self, turno: Turno) -> ErrorApi:
        if self.turnos.cambiar_estado_si_actual(
            turno.id,
            EstadoTurno.pendiente,
            EstadoTurno.vencido,
            limpiar_codigo=True,
        ):
            return ErrorApi(
                409,
                "plazo_vencido",
                "El plazo para confirmar el turno venció.",
            )
        return ErrorApi(
            409,
            "estado_invalido",
            "El turno ya no está pendiente de confirmación.",
        )

    def confirmar_turno(
        self,
        usuario: Usuario,
        turno_id: int,
        codigo: str,
        ahora: datetime | None = None,
    ) -> Turno:
        return self._confirmar(usuario, turno_id, codigo, ahora)

    def confirmar_publico(self, turno_id: int, referencia_hash: str, codigo: str) -> Turno:
        return self._confirmar(None, turno_id, codigo, referencia_hash=referencia_hash)

    def _confirmar(
        self, usuario: Usuario | None, turno_id: int, codigo: str,
        ahora: datetime | None = None, *, referencia_hash: str | None = None,
    ) -> Turno:
        ahora = ahora or tiempo.ahora_utc()
        error: ErrorApi | None = None
        turno: Turno | None = None

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None or not self._titular(fila[0], usuario, referencia_hash):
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
                error = self._vencer_pendiente(turno)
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

        # La transacción confirma incluso cuando un intento fallido devuelve error.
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
        return self._reenviar(usuario, turno_id, ahora)

    def reenviar_publico(self, turno_id: int, referencia_hash: str) -> tuple[Turno, bool]:
        return self._reenviar(None, turno_id, referencia_hash=referencia_hash)

    @staticmethod
    def _titular(turno: Turno, usuario: Usuario | None, referencia_hash: str | None) -> bool:
        if usuario is not None:
            return turno.usuario_id == usuario.id
        return referencia_hash is not None and turno.referencia_publica_hash == referencia_hash

    def _reenviar(
        self, usuario: Usuario | None, turno_id: int, ahora: datetime | None = None,
        *, referencia_hash: str | None = None,
    ) -> tuple[Turno, bool]:
        ahora = ahora or tiempo.ahora_utc()
        error: ErrorApi | None = None
        turno: Turno | None = None
        codigo: str | None = None
        vence_en: datetime | None = None

        with transaccion(self.turnos.sesion):
            fila = self.turnos.obtener_con_franja(turno_id, bloquear=True)
            if fila is None or not self._titular(fila[0], usuario, referencia_hash):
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
                error = self._vencer_pendiente(turno)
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
        correo_enviado = self.correo.enviar_codigo_seguro(
            usuario.email if usuario is not None else turno.email_contacto,
            codigo, usuario.nombre if usuario is not None else turno.nombre_contacto, vence_en
        )
        if referencia_hash is not None:
            with transaccion(self.turnos.sesion):
                self.turnos.guardar_resultado_correo(turno.id, correo_enviado)
        return turno, correo_enviado
