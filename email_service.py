# -*- coding: utf-8 -*-
"""
email_service.py
Servicio de envío de correos electrónicos vía SMTP (Gmail por defecto),
también usando hilos para no bloquear la aplicación principal.

Se usa para:
- Avisar al usuario "¿Desea editar su perfil?" cuando da clic en Editar perfil.
- Confirmar cuando sus datos fueron actualizados.

Configura estas variables en tu archivo .env:
    EMAIL_REMITENTE=tu_correo@gmail.com
    EMAIL_PASSWORD=tu_contraseña_de_aplicacion_de_gmail

Nota: en Gmail debes generar una "contraseña de aplicación" (App Password),
no tu contraseña normal, porque Gmail bloquea el login directo por SMTP.
"""

import os
import smtplib
import threading
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

EMAIL_REMITENTE = os.environ.get("EMAIL_REMITENTE")
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD")
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))

_email_disponible = bool(EMAIL_REMITENTE and EMAIL_PASSWORD)


def _enviar_correo_en_hilo(destinatario, asunto, cuerpo_html):
    if not _email_disponible:
        print("=" * 60)
        print("[EMAIL SIMULADO - credenciales no configuradas en .env]")
        print(f"Para: {destinatario}")
        print(f"Asunto: {asunto}")
        print(f"Cuerpo:\n{cuerpo_html}")
        print("=" * 60)
        return

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = asunto
        msg["From"] = EMAIL_REMITENTE
        msg["To"] = destinatario
        msg.attach(MIMEText(cuerpo_html, "html"))

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as servidor:
            servidor.starttls()
            servidor.login(EMAIL_REMITENTE, EMAIL_PASSWORD)
            servidor.sendmail(EMAIL_REMITENTE, destinatario, msg.as_string())
        print(f"[EMAIL ENVIADO OK] -> {destinatario}")
    except Exception as error:
        print(f"[ERROR AL ENVIAR EMAIL a {destinatario}] {error}")


def enviar_email_async(destinatario, asunto, cuerpo_html):
    """Lanza el envío de correo en un hilo separado y regresa de inmediato."""
    hilo = threading.Thread(
        target=_enviar_correo_en_hilo,
        args=(destinatario, asunto, cuerpo_html),
        daemon=True,
    )
    hilo.start()
    return hilo
