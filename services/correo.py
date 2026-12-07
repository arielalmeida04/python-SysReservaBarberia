import logging
import smtplib
from datetime import datetime
from email.message import EmailMessage

from utils import tiempo
from utils.configuracion import configuracion

logger = logging.getLogger(__name__)


class CorreoService:
    def enviar_codigo_seguro(
        self, destinatario: str, codigo: str, nombre: str, vence_en: datetime
    ) -> bool:
        """Evita que una falla inesperada del correo revierta una reserva guardada."""
        try:
            return self.enviar_codigo(destinatario, codigo, nombre, vence_en)
        except Exception as exc:
            # Algunos errores SMTP incluyen el mensaje o el destinatario.
            # Registrar solo el tipo evita filtrar códigos o datos de contacto.
            logger.warning("Error al enviar el correo de verificación (%s).", type(exc).__name__)
            return False

    def enviar_codigo(
        self,
        destinatario: str,
        codigo: str,
        nombre: str,
        vence_en: datetime,
    ) -> bool:
        """Envía el código por SMTP. Devuelve True solo si el servidor lo aceptó."""
        if not configuracion.smtp_host:
            logger.warning(
                "SMTP no configurado: no se envía el correo de verificación."
            )
            return False

        mensaje = EmailMessage()
        mensaje["Subject"] = (
            f"Código de confirmación - {configuracion.nombre_barberia}"
        )
        mensaje["From"] = configuracion.smtp_remitente
        mensaje["To"] = destinatario
        mensaje.set_content(
            "\n".join(
                [
                    f"Hola {nombre}:",
                    "",
                    f"Tu código para confirmar el turno es: {codigo}",
                    "",
                    "El código vence el "
                    f"{tiempo.formatear_fecha_hora(vence_en)} "
                    f"({tiempo.ZONA_BARBERIA.key}).",
                    "",
                    "Si no solicitaste este turno, podés ignorar este mensaje.",
                ]
            )
        )

        try:
            if configuracion.smtp_ssl:
                with smtplib.SMTP_SSL(
                    configuracion.smtp_host,
                    configuracion.smtp_puerto,
                    timeout=10,
                ) as servidor:
                    if configuracion.smtp_usuario:
                        servidor.login(
                            configuracion.smtp_usuario,
                            configuracion.smtp_contrasena or "",
                        )
                    servidor.send_message(mensaje)
            else:
                with smtplib.SMTP(
                    configuracion.smtp_host,
                    configuracion.smtp_puerto,
                    timeout=10,
                ) as servidor:
                    if configuracion.smtp_tls:
                        servidor.starttls()
                    if configuracion.smtp_usuario:
                        servidor.login(
                            configuracion.smtp_usuario,
                            configuracion.smtp_contrasena or "",
                        )
                    servidor.send_message(mensaje)
            return True
        except Exception as exc:
            # No se registra el texto del servidor SMTP ni datos del mensaje.
            logger.warning(
                "No se pudo enviar el correo de verificación (%s).", type(exc).__name__
            )
            return False
