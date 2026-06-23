# -*- coding: utf-8 -*-
"""
models.py
Modelos de base de datos para el Sistema de Asistencia del Gimnasio.
Usamos SQLAlchemy para que en el futuro sea fácil migrar de SQLite a
PostgreSQL/MySQL en un hosting en la nube sin reescribir el código.
"""

from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class Usuario(db.Model):
    """Representa a un miembro inscrito en el gimnasio."""
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    numero_usuario = db.Column(db.Integer, unique=True, nullable=False, index=True)

    nombre = db.Column(db.String(80), nullable=False)
    apellidos = db.Column(db.String(120), nullable=False)
    correo = db.Column(db.String(120), nullable=False)
    telefono = db.Column(db.String(20), nullable=False)
    direccion = db.Column(db.String(200), nullable=False)

    es_estudiante = db.Column(db.Boolean, default=False)

    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    fecha_vencimiento = db.Column(db.DateTime, nullable=False)

    # Para controlar "ya se registró el día de hoy" (check-in diario de asistencia)
    ultima_asistencia = db.Column(db.Date, nullable=True)

    creado_en = db.Column(db.DateTime, default=datetime.utcnow)

    # --- Autenticación de usuario (login propio, distinto al de administrador) ---
    password_hash = db.Column(db.String(255), nullable=True)
    cuenta_verificada = db.Column(db.Boolean, default=False, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)

    def dias_restantes(self):
        """Días que le quedan de su mensualidad/anualidad. Puede ser negativo si ya venció."""
        delta = self.fecha_vencimiento.date() - datetime.utcnow().date()
        return delta.days

    def estado_membresia(self):
        """
        Devuelve el color/estado según las reglas:
        - >=11 días restantes -> verde (vigente)
        - entre 1 y 10 días   -> amarillo (por vencer)
        - <=0 días            -> rojo (vencido)
        """
        dias = self.dias_restantes()
        if dias <= 0:
            return "rojo"
        elif dias <= 10:
            return "amarillo"
        else:
            return "verde"

    def to_dict(self):
        return {
            "id": self.id,
            "numero_usuario": self.numero_usuario,
            "nombre": self.nombre,
            "apellidos": self.apellidos,
            "correo": self.correo,
            "telefono": self.telefono,
            "direccion": self.direccion,
            "es_estudiante": self.es_estudiante,
            "fecha_registro": self.fecha_registro.strftime("%Y-%m-%d %H:%M:%S"),
            "fecha_vencimiento": self.fecha_vencimiento.strftime("%Y-%m-%d"),
            "dias_restantes": self.dias_restantes(),
            "estado_membresia": self.estado_membresia(),
            "ultima_asistencia": self.ultima_asistencia.strftime("%Y-%m-%d") if self.ultima_asistencia else None,
            "cuenta_verificada": self.cuenta_verificada,
        }


class Administrador(db.Model):
    """Cuenta de administrador del gimnasio."""
    __tablename__ = "administradores"

    id = db.Column(db.Integer, primary_key=True)
    usuario_admin = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Pago(db.Model):
    """Historial de pagos realizados por los usuarios (mensualidad/anualidad)."""
    __tablename__ = "pagos"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)       # "mensualidad" o "anualidad"
    monto = db.Column(db.Float, nullable=False)
    con_descuento_estudiante = db.Column(db.Boolean, default=False)
    fecha_pago = db.Column(db.DateTime, default=datetime.utcnow)

    usuario = db.relationship("Usuario", backref="pagos")

    def to_dict(self):
        return {
            "id": self.id,
            "usuario_id": self.usuario_id,
            "tipo": self.tipo,
            "monto": self.monto,
            "con_descuento_estudiante": self.con_descuento_estudiante,
            "fecha_pago": self.fecha_pago.strftime("%Y-%m-%d %H:%M:%S"),
        }


class CodigoVerificacion(db.Model):
    """
    Códigos temporales de 6 dígitos, usados para dos propósitos:
      - tipo='registro'   -> verificar la cuenta nueva (se manda por SMS)
      - tipo='recuperacion' -> recuperar contraseña (se manda por correo)
    """
    __tablename__ = "codigos_verificacion"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey("usuarios.id"), nullable=False)
    codigo = db.Column(db.String(6), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # "registro" o "recuperacion"
    usado = db.Column(db.Boolean, default=False)
    creado_en = db.Column(db.DateTime, default=datetime.utcnow)
    expira_en = db.Column(db.DateTime, nullable=False)

    usuario = db.relationship("Usuario", backref="codigos")

    def esta_vigente(self):
        return (not self.usado) and (datetime.utcnow() < self.expira_en)


# ---------------------------------------------------------------------------
# Tabla de precios — fácil de ajustar en un solo lugar
# ---------------------------------------------------------------------------
PRECIOS = {
    "mensualidad": {"normal": 400, "estudiante": 300, "dias": 30},
    "anualidad": {"normal": 4500, "estudiante": 3000, "dias": 365},
}
