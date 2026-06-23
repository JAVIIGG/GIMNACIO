# -*- coding: utf-8 -*-
"""
app.py
Sistema de Asistencia para Gimnasio - Aplicación principal (Flask).

Funcionalidades:
  - Pantalla principal: capturar número de usuario para registrar asistencia diaria.
  - Registro de nuevos usuarios (genera número de usuario consecutivo + SMS de bienvenida).
  - Edición de perfil (con confirmación previa por correo).
  - Panel de administrador (login + lista de usuarios + cobro de mensualidad/anualidad).
  - Todo expuesto como API REST (JSON) para que el frontend (HTML/JS) lo consuma.

Cómo correrlo localmente:
    python app.py

Eso levanta un servidor en http://localhost:5000
"""

import os
import random
from functools import wraps
from datetime import datetime, timedelta

from flask import Flask, request, jsonify, render_template, session, redirect, url_for
from dotenv import load_dotenv

from models import db, Usuario, Administrador, Pago, CodigoVerificacion, PRECIOS
from sms_service import enviar_sms_async
from email_service import enviar_email_async

# ---------------------------------------------------------------------------
# Configuración inicial
# ---------------------------------------------------------------------------
load_dotenv()  # Carga variables desde el archivo .env

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "cambia-esta-clave-en-produccion")

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
# En Windows, os.path.join usa backslashes (\), pero SQLAlchemy/SQLite requieren
# forward slashes (/) en la URL. Por eso convertimos las barras antes de construirla.
_ruta_db = os.path.join(BASE_DIR, "instance", "gimnasio.db").replace("\\", "/")
DATABASE_URL = os.environ.get("DATABASE_URL") or f"sqlite:///{_ruta_db}"
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)

DIAS_MENSUALIDAD = 30
MINUTOS_VIGENCIA_CODIGO = 10


def _generar_codigo_6_digitos():
    """Genera un código numérico de 6 dígitos como string, ej. '042913'."""
    return f"{random.randint(0, 999999):06d}"


def _crear_codigo_verificacion(usuario, tipo):
    """
    Crea (y guarda en BD) un nuevo código de 6 dígitos para el usuario indicado.
    tipo: 'registro' (verificación de cuenta) o 'recuperacion' (cambio de contraseña).
    Devuelve el código en texto plano para poder enviarlo por SMS/correo.
    """
    codigo_texto = _generar_codigo_6_digitos()
    nuevo_codigo = CodigoVerificacion(
        usuario_id=usuario.id,
        codigo=codigo_texto,
        tipo=tipo,
        expira_en=datetime.utcnow() + timedelta(minutes=MINUTOS_VIGENCIA_CODIGO),
    )
    db.session.add(nuevo_codigo)
    db.session.commit()
    return codigo_texto


def _validar_codigo(usuario, codigo_ingresado, tipo):
    """
    Busca el código más reciente y vigente de ese tipo para el usuario,
    y lo marca como usado si coincide. Devuelve True/False.
    """
    registro_codigo = (
        CodigoVerificacion.query
        .filter_by(usuario_id=usuario.id, tipo=tipo, usado=False)
        .order_by(CodigoVerificacion.id.desc())
        .first()
    )
    if not registro_codigo or not registro_codigo.esta_vigente():
        return False
    if registro_codigo.codigo != str(codigo_ingresado).strip():
        return False

    registro_codigo.usado = True
    db.session.commit()
    return True


def login_usuario_requerido(vista):
    """Decorador: protege rutas que solo debe poder usar un usuario con sesión iniciada."""
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if not session.get("usuario_id"):
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "mensaje": "Debes iniciar sesión."}), 401
            return redirect(url_for("pagina_login_usuario"))
        return vista(*args, **kwargs)
    return envoltura


# ---------------------------------------------------------------------------
# Inicialización de base de datos + administrador por defecto
# ---------------------------------------------------------------------------
def inicializar_base_de_datos():
    with app.app_context():
        db.create_all()

        # Si no existe ningún administrador, creamos uno por defecto.
        if Administrador.query.count() == 0:
            admin_user = os.environ.get("ADMIN_USUARIO_DEFAULT", "admin")
            admin_pass = os.environ.get("ADMIN_PASSWORD_DEFAULT", "admin123")
            nuevo_admin = Administrador(usuario_admin=admin_user)
            nuevo_admin.set_password(admin_pass)
            db.session.add(nuevo_admin)
            db.session.commit()
            print(f"[INFO] Administrador creado -> usuario: '{admin_user}' / password: '{admin_pass}'")
            print("[INFO] *** CAMBIA esta contraseña en producción (ver .env) ***")


# ---------------------------------------------------------------------------
# RUTAS DE PÁGINAS (frontend)
# ---------------------------------------------------------------------------
@app.route("/")
@login_usuario_requerido
def pagina_principal():
    """Pantalla de inicio: capturar número de usuario para registrar asistencia. Requiere sesión."""
    return render_template("index.html")


@app.route("/registro")
def pagina_registro():
    """Formulario para registrar un nuevo usuario."""
    return render_template("registro.html")


@app.route("/verificar")
def pagina_verificar():
    """Pantalla para introducir el código de 6 dígitos enviado por SMS al registrarse."""
    return render_template("verificar.html")


@app.route("/login")
def pagina_login_usuario():
    """Login de usuario normal (correo + contraseña)."""
    return render_template("login_usuario.html")


@app.route("/recuperar")
def pagina_recuperar():
    """Flujo de recuperación de contraseña por correo."""
    return render_template("recuperar.html")


@app.route("/admin")
def pagina_admin():
    """Pantalla de login del administrador."""
    return render_template("admin_login.html")


@app.route("/admin/panel")
def pagina_panel_admin():
    """Panel del administrador (lista de usuarios). Protegido por sesión."""
    if not session.get("admin_autenticado"):
        return render_template("admin_login.html", error="Por favor inicia sesión primero.")
    return render_template("admin_panel.html")


# ---------------------------------------------------------------------------
# API: ASISTENCIA DIARIA (pantalla principal) - requiere sesión de usuario
# ---------------------------------------------------------------------------
@app.route("/api/asistencia", methods=["POST"])
@login_usuario_requerido
def registrar_asistencia():
    """
    Registra la asistencia del usuario que tiene la sesión iniciada.
    - Si es la primera vez en el día -> se marca asistencia y se informa estado de membresía.
    - Si ya había registrado asistencia hoy -> se le avisa que ya se registró.
    """
    usuario = Usuario.query.get(session["usuario_id"])
    if not usuario:
        session.clear()
        return jsonify({"ok": False, "mensaje": "Sesión inválida, inicia sesión de nuevo."}), 401

    hoy = datetime.utcnow().date()
    ya_registrado_hoy = (usuario.ultima_asistencia == hoy)

    if not ya_registrado_hoy:
        usuario.ultima_asistencia = hoy
        db.session.commit()

    respuesta = {
        "ok": True,
        "ya_registrado_hoy": ya_registrado_hoy,
        "fecha": hoy.strftime("%d/%m/%Y"),
        "usuario": usuario.to_dict(),
    }

    if ya_registrado_hoy:
        respuesta["mensaje"] = "Este usuario ya se registró el día de hoy"
    else:
        respuesta["mensaje"] = f"¡Bienvenido {usuario.nombre}! Asistencia registrada correctamente."

    # Alerta de vencimiento de membresía (igual aplique si ya se había registrado hoy o no)
    estado = usuario.estado_membresia()
    respuesta["membresia"] = {
        "dias_restantes": usuario.dias_restantes(),
        "estado": estado,  # "verde", "amarillo", "rojo"
    }
    if estado == "rojo":
        respuesta["membresia"]["mensaje"] = "Se acabó tu mensualidad, ¿desea pagarlo?"

    return jsonify(respuesta)


# ---------------------------------------------------------------------------
# API: REGISTRO DE NUEVOS USUARIOS
# ---------------------------------------------------------------------------
@app.route("/api/registro", methods=["POST"])
def registrar_usuario():
    """
    Registra un nuevo usuario. Campos requeridos:
    nombre, apellidos, correo, telefono, direccion, password, es_estudiante (opcional)

    La cuenta se crea con cuenta_verificada=False. Se envía un código de 6
    dígitos por SMS; la cuenta solo queda activa cuando ese código se valida
    en /api/verificar-codigo. El número de usuario y el aviso de bienvenida
    se mandan junto con el código, en el mismo SMS.
    """
    datos = request.get_json(force=True)

    campos_requeridos = ["nombre", "apellidos", "correo", "telefono", "direccion", "password"]
    faltantes = [c for c in campos_requeridos if not datos.get(c)]
    if faltantes:
        return jsonify({
            "ok": False,
            "mensaje": f"Faltan campos obligatorios: {', '.join(faltantes)}"
        }), 400

    if len(datos["password"]) < 6:
        return jsonify({"ok": False, "mensaje": "La contraseña debe tener al menos 6 caracteres."}), 400

    if Usuario.query.filter_by(correo=datos["correo"].strip()).first():
        return jsonify({"ok": False, "mensaje": "Ya existe una cuenta registrada con ese correo."}), 409

    # Número de usuario = cantidad de usuarios ya registrados + 1 (consecutivo)
    total_usuarios = Usuario.query.count()
    nuevo_numero_usuario = total_usuarios + 1

    fecha_registro = datetime.utcnow()
    fecha_vencimiento = fecha_registro + timedelta(days=DIAS_MENSUALIDAD)

    nuevo_usuario = Usuario(
        numero_usuario=nuevo_numero_usuario,
        nombre=datos["nombre"].strip(),
        apellidos=datos["apellidos"].strip(),
        correo=datos["correo"].strip(),
        telefono=datos["telefono"].strip(),
        direccion=datos["direccion"].strip(),
        es_estudiante=bool(datos.get("es_estudiante", False)),
        fecha_registro=fecha_registro,
        fecha_vencimiento=fecha_vencimiento,
        ultima_asistencia=None,
        cuenta_verificada=False,
    )
    nuevo_usuario.set_password(datos["password"])

    db.session.add(nuevo_usuario)
    db.session.commit()

    # Generamos el código de verificación y lo mandamos por SMS junto con el
    # número de usuario, en un solo mensaje.
    codigo = _crear_codigo_verificacion(nuevo_usuario, tipo="registro")
    mensaje_sms = (
        f"Gracias por inscribirte al Gimnasio tu numero de usuario es {nuevo_numero_usuario}. "
        f"Tu codigo de verificacion es: {codigo}"
    )
    enviar_sms_async(nuevo_usuario.telefono, mensaje_sms)

    return jsonify({
        "ok": True,
        "mensaje": "Usuario registrado. Te enviamos un código de verificación por SMS.",
        "numero_usuario": nuevo_numero_usuario,
        "usuario_id": nuevo_usuario.id,
    }), 201


# ---------------------------------------------------------------------------
# API: VERIFICACIÓN DE CUENTA (código SMS)
# ---------------------------------------------------------------------------
@app.route("/api/verificar-codigo", methods=["POST"])
def verificar_codigo_registro():
    """
    Recibe usuario_id + codigo. Si coincide con el código vigente de tipo
    'registro', activa la cuenta (cuenta_verificada=True).
    """
    datos = request.get_json(force=True)
    usuario_id = datos.get("usuario_id")
    codigo = datos.get("codigo")

    usuario = Usuario.query.get(usuario_id)
    if not usuario:
        return jsonify({"ok": False, "mensaje": "Usuario no encontrado."}), 404

    if usuario.cuenta_verificada:
        return jsonify({"ok": True, "mensaje": "Tu cuenta ya estaba verificada. Ya puedes iniciar sesión."})

    if not codigo:
        return jsonify({"ok": False, "mensaje": "Debes ingresar el código."}), 400

    if not _validar_codigo(usuario, codigo, tipo="registro"):
        return jsonify({"ok": False, "mensaje": "Código incorrecto o expirado."}), 400

    usuario.cuenta_verificada = True
    db.session.commit()

    return jsonify({
        "ok": True,
        "mensaje": "Cuenta verificada correctamente. Ya puedes iniciar sesión.",
        "numero_usuario": usuario.numero_usuario,
    })


@app.route("/api/verificar-codigo/reenviar", methods=["POST"])
def reenviar_codigo_registro():
    """Genera y reenvía un nuevo código de verificación por SMS (por si el anterior expiró)."""
    datos = request.get_json(force=True)
    usuario = Usuario.query.get(datos.get("usuario_id"))
    if not usuario:
        return jsonify({"ok": False, "mensaje": "Usuario no encontrado."}), 404
    if usuario.cuenta_verificada:
        return jsonify({"ok": True, "mensaje": "Tu cuenta ya está verificada."})

    codigo = _crear_codigo_verificacion(usuario, tipo="registro")
    enviar_sms_async(usuario.telefono, f"Tu nuevo codigo de verificacion del Gimnasio es: {codigo}")
    return jsonify({"ok": True, "mensaje": "Te enviamos un nuevo código por SMS."})


# ---------------------------------------------------------------------------
# API: LOGIN / LOGOUT DE USUARIO (correo + contraseña)
# ---------------------------------------------------------------------------
@app.route("/api/login", methods=["POST"])
def login_usuario():
    datos = request.get_json(force=True)
    correo = (datos.get("correo") or "").strip()
    password = datos.get("password") or ""

    usuario = Usuario.query.filter_by(correo=correo).first()
    if not usuario or not usuario.check_password(password):
        return jsonify({"ok": False, "mensaje": "Correo o contraseña incorrectos."}), 401

    if not usuario.cuenta_verificada:
        return jsonify({
            "ok": False,
            "mensaje": "Tu cuenta aún no está verificada. Revisa el SMS que te enviamos.",
            "requiere_verificacion": True,
            "usuario_id": usuario.id,
        }), 403

    session["usuario_id"] = usuario.id
    return jsonify({"ok": True, "mensaje": "Sesión iniciada.", "usuario": usuario.to_dict()})


@app.route("/api/logout", methods=["POST"])
def logout_usuario():
    session.pop("usuario_id", None)
    return jsonify({"ok": True, "mensaje": "Sesión cerrada."})


# ---------------------------------------------------------------------------
# API: RECUPERACIÓN DE CONTRASEÑA (vía correo electrónico)
# ---------------------------------------------------------------------------
@app.route("/api/recuperar/solicitar", methods=["POST"])
def recuperar_solicitar():
    """
    Paso 1: el usuario da su correo. Si existe una cuenta con ese correo,
    se genera un código de 6 dígitos y se manda a ese correo.
    Por seguridad, respondemos el mismo mensaje exista o no la cuenta
    (así no revelamos qué correos están registrados).
    """
    datos = request.get_json(force=True)
    correo = (datos.get("correo") or "").strip()

    mensaje_generico = "Si el correo está registrado, te enviamos un código de recuperación."
    usuario = Usuario.query.filter_by(correo=correo).first()

    if usuario:
        codigo = _crear_codigo_verificacion(usuario, tipo="recuperacion")
        cuerpo_html = f"""
        <h3>Hola {usuario.nombre},</h3>
        <p>Recibimos una solicitud para recuperar tu contraseña del Gimnasio.</p>
        <p>Tu código de recuperación es: <b style="font-size:20px;">{codigo}</b></p>
        <p>Este código vence en {MINUTOS_VIGENCIA_CODIGO} minutos. Si no fuiste tú, ignora este correo.</p>
        """
        enviar_email_async(usuario.correo, "Gimnasio - Código de recuperación de contraseña", cuerpo_html)
        return jsonify({"ok": True, "mensaje": mensaje_generico, "usuario_id": usuario.id})

    return jsonify({"ok": True, "mensaje": mensaje_generico, "usuario_id": None})


@app.route("/api/recuperar/confirmar", methods=["POST"])
def recuperar_confirmar():
    """Paso 2: valida el código de recuperación y, si es correcto, cambia la contraseña."""
    datos = request.get_json(force=True)
    usuario_id = datos.get("usuario_id")
    codigo = datos.get("codigo")
    nueva_password = datos.get("nueva_password") or ""

    usuario = Usuario.query.get(usuario_id)
    if not usuario:
        return jsonify({"ok": False, "mensaje": "Solicitud inválida."}), 404

    if len(nueva_password) < 6:
        return jsonify({"ok": False, "mensaje": "La nueva contraseña debe tener al menos 6 caracteres."}), 400

    if not _validar_codigo(usuario, codigo, tipo="recuperacion"):
        return jsonify({"ok": False, "mensaje": "Código incorrecto o expirado."}), 400

    usuario.set_password(nueva_password)
    db.session.commit()

    enviar_email_async(
        usuario.correo,
        "Gimnasio - Contraseña actualizada",
        f"<p>Hola {usuario.nombre}, tu contraseña fue actualizada correctamente.</p>",
    )

    return jsonify({"ok": True, "mensaje": "Contraseña actualizada. Ya puedes iniciar sesión."})


# ---------------------------------------------------------------------------
# API: EDICIÓN DE PERFIL (requiere sesión del propio usuario)
# ---------------------------------------------------------------------------
@app.route("/api/perfil/solicitar-edicion", methods=["POST"])
@login_usuario_requerido
def solicitar_edicion_perfil():
    """
    Paso 1: el usuario da clic en 'Editar perfil'.
    Se le manda un correo preguntando '¿Desea editar su perfil?' (informativo).
    El frontend, tras esto, le muestra directamente los botones Sí/No.
    """
    usuario = Usuario.query.get(session["usuario_id"])
    if not usuario:
        return jsonify({"ok": False, "mensaje": "Usuario no encontrado."}), 404

    cuerpo_html = f"""
    <h3>Hola {usuario.nombre},</h3>
    <p>Detectamos que solicitaste editar tu perfil en el Gimnasio.</p>
    <p><b>¿Desea editar su perfil?</b></p>
    <p>Si fuiste tú, puedes continuar desde la página del gimnasio.
    Si no reconoces esta solicitud, ignora este mensaje.</p>
    """
    enviar_email_async(usuario.correo, "Gimnasio - Confirmación para editar perfil", cuerpo_html)

    return jsonify({
        "ok": True,
        "mensaje": "Se envió un correo de confirmación. ¿Desea editar su perfil?",
        "usuario": usuario.to_dict(),
    })


@app.route("/api/perfil/editar", methods=["PUT"])
@login_usuario_requerido
def editar_perfil():
    """
    Paso 2: el usuario confirmó con 'Sí' en el frontend.
    Aquí sí se actualizan los datos personales: correo, dirección, teléfono.
    A partir de este momento los próximos SMS/correos llegarán a los datos nuevos.
    """
    usuario = Usuario.query.get(session["usuario_id"])
    if not usuario:
        return jsonify({"ok": False, "mensaje": "Usuario no encontrado."}), 404

    datos = request.get_json(force=True)

    if datos.get("correo"):
        usuario.correo = datos["correo"].strip()
    if datos.get("telefono"):
        usuario.telefono = datos["telefono"].strip()
    if datos.get("direccion"):
        usuario.direccion = datos["direccion"].strip()
    if datos.get("nombre"):
        usuario.nombre = datos["nombre"].strip()
    if datos.get("apellidos"):
        usuario.apellidos = datos["apellidos"].strip()

    db.session.commit()

    # Confirmamos al NUEVO correo que los datos fueron actualizados.
    cuerpo_html = f"""
    <h3>Hola {usuario.nombre},</h3>
    <p>Tus datos personales fueron actualizados correctamente.</p>
    <ul>
        <li>Correo: {usuario.correo}</li>
        <li>Teléfono: {usuario.telefono}</li>
        <li>Dirección: {usuario.direccion}</li>
    </ul>
    <p>A partir de ahora, recibirás tus notificaciones en estos nuevos datos.</p>
    """
    enviar_email_async(usuario.correo, "Gimnasio - Perfil actualizado", cuerpo_html)

    return jsonify({
        "ok": True,
        "mensaje": "Perfil actualizado correctamente.",
        "usuario": usuario.to_dict(),
    })


@app.route("/api/usuarios/<int:numero_usuario>", methods=["GET"])
def obtener_usuario(numero_usuario):
    usuario = Usuario.query.filter_by(numero_usuario=numero_usuario).first()
    if not usuario:
        return jsonify({"ok": False, "mensaje": "Usuario no encontrado."}), 404
    return jsonify({"ok": True, "usuario": usuario.to_dict()})


# ---------------------------------------------------------------------------
# API: LOGIN DE ADMINISTRADOR
# ---------------------------------------------------------------------------
@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    datos = request.get_json(force=True)
    usuario_admin = datos.get("usuario", "").strip()
    password = datos.get("password", "")

    admin = Administrador.query.filter_by(usuario_admin=usuario_admin).first()
    if not admin or not admin.check_password(password):
        return jsonify({"ok": False, "mensaje": "Usuario o contraseña incorrectos."}), 401

    session["admin_autenticado"] = True
    session["admin_usuario"] = usuario_admin
    return jsonify({"ok": True, "mensaje": "Sesión iniciada correctamente."})


@app.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    session.pop("admin_autenticado", None)
    session.pop("admin_usuario", None)
    return jsonify({"ok": True, "mensaje": "Sesión cerrada."})


def _admin_requerido():
    """Helper: devuelve True si hay una sesión de admin activa."""
    return bool(session.get("admin_autenticado"))


# ---------------------------------------------------------------------------
# API: PANEL DE ADMINISTRADOR - listado de usuarios
# ---------------------------------------------------------------------------
@app.route("/api/admin/usuarios", methods=["GET"])
def listar_usuarios():
    if not _admin_requerido():
        return jsonify({"ok": False, "mensaje": "No autorizado. Inicia sesión como administrador."}), 401

    usuarios = Usuario.query.order_by(Usuario.numero_usuario.asc()).all()
    return jsonify({
        "ok": True,
        "total": len(usuarios),
        "usuarios": [u.to_dict() for u in usuarios],
    })


@app.route("/api/admin/usuarios/<int:numero_usuario>", methods=["DELETE"])
def eliminar_usuario(numero_usuario):
    """Elimina (Delete del CRUD) un usuario y su historial de pagos/códigos asociados."""
    if not _admin_requerido():
        return jsonify({"ok": False, "mensaje": "No autorizado. Inicia sesión como administrador."}), 401

    usuario = Usuario.query.filter_by(numero_usuario=numero_usuario).first()
    if not usuario:
        return jsonify({"ok": False, "mensaje": "Usuario no encontrado."}), 404

    CodigoVerificacion.query.filter_by(usuario_id=usuario.id).delete()
    Pago.query.filter_by(usuario_id=usuario.id).delete()
    db.session.delete(usuario)
    db.session.commit()

    return jsonify({"ok": True, "mensaje": f"Usuario #{numero_usuario} eliminado correctamente."})


# ---------------------------------------------------------------------------
# API: COBRO DE MENSUALIDAD / ANUALIDAD (solo administrador)
# ---------------------------------------------------------------------------
@app.route("/api/admin/usuarios/<int:numero_usuario>/pagar", methods=["POST"])
def procesar_pago(numero_usuario):
    """
    El administrador cobra la mensualidad ($400 / $300 estudiante)
    o la anualidad ($4500 / $3000 estudiante).
    Al pagar, se extiende fecha_vencimiento desde HOY + 30 o 365 días.
    """
    if not _admin_requerido():
        return jsonify({"ok": False, "mensaje": "No autorizado. Inicia sesión como administrador."}), 401

    usuario = Usuario.query.filter_by(numero_usuario=numero_usuario).first()
    if not usuario:
        return jsonify({"ok": False, "mensaje": "Usuario no encontrado."}), 404

    datos = request.get_json(force=True)
    tipo = datos.get("tipo")  # "mensualidad" o "anualidad"
    con_descuento = bool(datos.get("descuento_estudiante", False))

    if tipo not in PRECIOS:
        return jsonify({"ok": False, "mensaje": "Tipo de pago inválido. Usa 'mensualidad' o 'anualidad'."}), 400

    info_precio = PRECIOS[tipo]
    monto = info_precio["estudiante"] if con_descuento else info_precio["normal"]
    dias_a_sumar = info_precio["dias"]

    # La nueva fecha de vencimiento se calcula desde HOY (momento del pago).
    hoy = datetime.utcnow()
    usuario.fecha_vencimiento = hoy + timedelta(days=dias_a_sumar)

    nuevo_pago = Pago(
        usuario_id=usuario.id,
        tipo=tipo,
        monto=monto,
        con_descuento_estudiante=con_descuento,
        fecha_pago=hoy,
    )
    db.session.add(nuevo_pago)
    db.session.commit()

    # Confirmación por SMS del pago realizado
    mensaje_sms = (
        f"Pago recibido: {tipo} por ${monto} MXN. "
        f"Tu membresia es valida hasta {usuario.fecha_vencimiento.strftime('%d/%m/%Y')}. Gracias!"
    )
    enviar_sms_async(usuario.telefono, mensaje_sms)

    return jsonify({
        "ok": True,
        "mensaje": f"Pago de {tipo} procesado correctamente.",
        "pago": nuevo_pago.to_dict(),
        "usuario": usuario.to_dict(),
    })


@app.route("/api/precios", methods=["GET"])
def obtener_precios():
    """Expone la tabla de precios para que el frontend la muestre sin hardcodear valores."""
    return jsonify({"ok": True, "precios": PRECIOS})


# ---------------------------------------------------------------------------
# PWA: manifest.json y service-worker.js deben servirse desde la RAÍZ del
# sitio (no desde /static/) para que el navegador los reconozca correctamente.
# ---------------------------------------------------------------------------
@app.route("/manifest.json")
def manifest():
    return app.send_static_file("manifest.json")


@app.route("/service-worker.js")
def service_worker():
    respuesta = app.send_static_file("service-worker.js")
    respuesta.headers["Content-Type"] = "application/javascript"
    respuesta.headers["Service-Worker-Allowed"] = "/"
    return respuesta


# ---------------------------------------------------------------------------
# Arranque de la aplicación
# ---------------------------------------------------------------------------
inicializar_base_de_datos()

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    # debug=True solo para desarrollo local. En producción usar gunicorn (ver Procfile).
    app.run(host="0.0.0.0", port=puerto, debug=True)
