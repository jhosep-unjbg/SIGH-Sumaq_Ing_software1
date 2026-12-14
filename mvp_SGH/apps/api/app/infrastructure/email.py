"""Envío de correos de reserva mediante SMTP, sin bloquear la operación."""

import logging
import smtplib
from email.message import EmailMessage
from email.utils import formataddr

from app.config.settings import settings

logger = logging.getLogger(__name__)


def enviar_correo_reserva(
    *,
    destinatario: str | None,
    nombre: str,
    codigo: str,
    estado: str,
    habitacion: str,
    tipo: str,
    fecha_entrada: str,
    fecha_salida: str,
    numero_huespedes: int,
    total: str,
    moneda: str,
) -> None:
    """Envía comprobante o actualización; si SMTP falla, la reserva se conserva."""
    if not destinatario:
        return
    if not settings.SMTP_ENABLED:
        logger.info("Correo de reserva omitido: SMTP_ENABLED está desactivado")
        return

    required = (
        settings.SMTP_HOST,
        settings.SMTP_USERNAME,
        settings.SMTP_PASSWORD,
        settings.SMTP_FROM_EMAIL,
    )
    if not all(required):
        logger.error("Correo de reserva no enviado: faltan variables SMTP requeridas")
        return

    subject = (
        "Reserva confirmada - Hotel Sumaq"
        if estado == "confirmada"
        else "Comprobante de solicitud - Hotel Sumaq"
    )
    status_text = "CONFIRMADA" if estado == "confirmada" else "PENDIENTE DE CONFIRMACIÓN"
    lines = [
        f"Hola {nombre},",
        "",
        (
            "El hotel confirmó tu reserva. ¡Te esperamos!"
            if estado == "confirmada"
            else "Recibimos tu solicitud. El hotel debe confirmarla antes de que quede confirmada."
        ),
        "",
        f"Estado: {status_text}",
        f"Código de reserva: {codigo}",
        f"Habitación: {habitacion} ({tipo})",
        f"Fechas: {fecha_entrada} al {fecha_salida}",
        f"Huéspedes: {numero_huespedes}",
        f"Total: {total} {moneda}",
        "",
        "Guarda este correo para consultar el estado de tu reserva.",
        "Ingresa el código y este mismo correo en la sección ‘Mi reserva’ de la web de huéspedes.",
    ]
    if settings.GUEST_WEB_URL:
        lines.extend(["", f"Consultar reserva: {settings.GUEST_WEB_URL.rstrip('/')}/#consulta"])

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr((settings.SMTP_FROM_NAME, settings.SMTP_FROM_EMAIL))
    message["To"] = destinatario
    message.set_content("\n".join(lines))

    try:
        if settings.SMTP_USE_SSL:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
                smtp.ehlo()
                if settings.SMTP_USE_STARTTLS:
                    smtp.starttls()
                    smtp.ehlo()
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        logger.error("Falló el envío del correo de reserva; tipo=%s", type(error).__name__)
    else:
        logger.info("Correo transaccional de reserva enviado")
