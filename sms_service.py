# -*- coding: utf-8 -*-
"""
sms_service.py
Servicio de envío de SMS usando Twilio.

Usamos un hilo (threading.Thread) para enviar el SMS en segundo plano,
de modo que el usuario que está registrándose en la página web NO tenga
que esperar a que Twilio responda: la página le confirma al instante y
el SMS se manda "por detrás".

Si no hay credenciales de Twilio configuradas en el archivo .env,
el sistema NO se cae: simplemente imprime el mensaje en la consola
y lo guarda en logs, para que puedas seguir probando todo lo demás
sin tener una cuenta de Twilio todavía.
"""

import os
import threading
from datetime import datetime

TWILIO_SID = os.environ.get("TWILIO_ACCOUNT_SID")
TWILIO_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
TWILIO_NUMERO = os.environ.get("TWILIO_PHONE_NUMBER")  # Ej: "+1415XXXXXXX"

_cliente_twilio = None
_twilio_disponible = False

try:
    from twilio.rest import Client
    if TWILIO_SID and TWILIO_TOKEN and TWILIO_NUMERO:
        _cliente_twilio = Client(TWILIO_SID, TWILIO_TOKEN)
        _twilio_disponible = True
except ImportError:
    # La librería twilio no está instalada todavía.
    pass


def _normalizar_telefono(telefono, lada_pais="+52"):
    """
    Twilio requiere formato E.164, ej: +5215512345678
    Si el usuario metió solo "5512345678", le anteponemos la lada del país.
    Cambia lada_pais si tu gimnasio no está en México.
    """
    telefono = telefono.strip().replace(" ", "").replace("-", "")
    if telefono.startswith("+"):
        return telefono
    return f"{lada_pais}{telefono}"


def _enviar_sms_en_hilo(telefono_destino, mensaje):
    """Esta función corre DENTRO del hilo en segundo plano."""
    numero_normalizado = _normalizar_telefono(telefono_destino)

    if not _twilio_disponible:
        print("=" * 60)
        print("[SMS SIMULADO - Twilio no configurado en .env todavía]")
        print(f"Para: {numero_normalizado}")
        print(f"Mensaje: {mensaje}")
        print(f"Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)
        return

    try:
        sms = _cliente_twilio.messages.create(
            body=mensaje,
            from_=TWILIO_NUMERO,
            to=numero_normalizado,
        )
        print(f"[SMS ENVIADO OK] SID: {sms.sid} -> {numero_normalizado}")
    except Exception as error:
        # Nunca dejamos que un error de SMS tumbe la aplicación principal.
        print(f"[ERROR AL ENVIAR SMS a {numero_normalizado}] {error}")


def enviar_sms_async(telefono_destino, mensaje):
    """
    Punto de entrada público. Lanza un hilo nuevo y regresa inmediatamente.
    Así el endpoint de Flask que llamó a esta función no se queda esperando.
    """
    hilo = threading.Thread(
        target=_enviar_sms_en_hilo,
        args=(telefono_destino, mensaje),
        daemon=True,
    )
    hilo.start()
    return hilo
