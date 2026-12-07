import re
from datetime import timedelta

from model.esquemas.publico import ReservaPublicaEntrada, ReservaPublicaSalida
from model.tipos import EstadoTurno
from model.turno import Turno
from repositories.turnos import TurnoRepository
from services.limites_publicos import LimitesPublicosService
from services.reservas import ReservaService
from services.verificacion_turnos import VerificacionTurnoService, SEGUNDOS_ENTRE_REENVIOS
from utils import tiempo
from utils.errores import ErrorApi
from utils.referencias import huella_secreta, huella_solicitud


class ReservasPublicasService:
    def __init__(
        self, turnos: TurnoRepository, reservas: ReservaService,
        verificacion: VerificacionTurnoService, limites: LimitesPublicosService,
    ):
        self.turnos = turnos
        self.reservas = reservas
        self.verificacion = verificacion
        self.limites = limites

    def _huella(self, referencia: str | None) -> str:
        # El navegador genera 32 bytes criptográficos antes del POST.
        # No se acepta en URL, no se devuelve ni se usa como JWT.
        if referencia is None or re.fullmatch(r"[0-9a-f]{64}", referencia) is None:
            raise ErrorApi(404, "reserva_no_disponible", "La referencia de reserva no está disponible.")
        return huella_secreta("reserva-publica", referencia)

    def _obtener(self, huella: str) -> Turno:
        turno = self.turnos.obtener_por_referencia(huella)
        if turno is None:
            raise ErrorApi(404, "reserva_no_disponible", "La referencia de reserva no está disponible.")
        if turno.vence_en <= tiempo.ahora_utc():
            raise ErrorApi(410, "referencia_vencida", "Terminó el plazo de esta reserva.")
        return turno

    def _limitar_envio(self, email: str, origen: str) -> None:
        self.limites.exigir("envio-origen", origen, 12, 600)
        self.limites.exigir("envio-destinatario", email, 4, 600)
        self.limites.exigir("envio-destinatario-dia", email, 12, 86400)

    def crear(self, datos: ReservaPublicaEntrada, referencia: str | None, origen: str) -> ReservaPublicaSalida:
        self.limites.exigir("reserva-origen", origen, 20, 600)
        huella = self._huella(referencia)
        solicitud = huella_solicitud(datos.model_dump())
        existente = self.turnos.obtener_por_referencia(huella)
        if existente is not None:
            if existente.solicitud_hash != solicitud:
                raise ErrorApi(409, "referencia_utilizada", "La referencia ya corresponde a otra solicitud.")
            return self._salida(self._obtener(huella))
        self._limitar_envio(datos.email, origen)
        turno, _ = self.reservas.crear_publica(
            contacto={"nombre": datos.nombre, "celular": datos.celular, "email": datos.email},
            referencia_hash=huella, solicitud_hash=solicitud,
            fecha=datos.fecha, franja_horaria_id=datos.franja_horaria_id, tipo_corte_id=datos.tipo_corte_id,
        )
        return self._salida(turno)

    def consultar(self, referencia: str | None) -> ReservaPublicaSalida:
        return self._salida(self._obtener(self._huella(referencia)))

    def confirmar(self, referencia: str | None, codigo: str, origen: str) -> ReservaPublicaSalida:
        self.limites.exigir("confirmacion-origen", origen, 30, 600)
        huella = self._huella(referencia)
        turno = self._obtener(huella)
        self.limites.exigir("confirmacion-destinatario", turno.email_contacto, 10, 600)
        turno = self.verificacion.confirmar_publico(turno.id, huella, codigo)
        return self._salida(turno)

    def reenviar(self, referencia: str | None, origen: str) -> ReservaPublicaSalida:
        self.limites.exigir("reenvio-origen", origen, 20, 600)
        huella = self._huella(referencia)
        turno = self._obtener(huella)
        self._limitar_envio(turno.email_contacto, origen)
        turno, _ = self.verificacion.reenviar_publico(turno.id, huella)
        return self._salida(turno)

    def _salida(self, turno: Turno) -> ReservaPublicaSalida:
        # Solo datos de esta solicitud, nunca datos previos del contacto/cuenta.
        estado = turno.estado
        if estado == EstadoTurno.pendiente and turno.vence_en <= tiempo.ahora_utc():
            estado = EstadoTurno.vencido
        return ReservaPublicaSalida(
            id=turno.id, estado=estado, vence_en=turno.vence_en,
            reenviar_desde=(turno.ultimo_envio_codigo_en + timedelta(seconds=SEGUNDOS_ENTRE_REENVIOS)
                           if turno.ultimo_envio_codigo_en else None),
            correo_enviado=turno.correo_enviado, fecha=turno.fecha,
            hora=tiempo.formatear_hora(turno.franja_horaria.hora),
            servicio=turno.tipo_corte.nombre, precio=float(turno.tipo_corte.precio),
            nombre=turno.nombre_contacto, celular=turno.celular_contacto, email=turno.email_contacto,
        )
