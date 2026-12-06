import base64
import hashlib
import hmac
import json
import time
from datetime import datetime
from functools import wraps
from flask import current_app, g, jsonify, request

ROLES_SUPERADMIN = ('superadmin',)
ROLES_ADMIN = ('admin', 'superadmin')
ROLES_ADMIN_RECEPCION = ('admin', 'recepcionista', 'superadmin')
ROLES_FACTURACION = ('admin', 'cajero', 'recepcionista', 'superadmin')
ROLES_CLINICA = ('admin', 'veterinario', 'recepcionista', 'cajero', 'peluquero', 'superadmin')


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode('ascii')


def _b64url_decode(segment: str) -> bytes:
    padding = '=' * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def generar_token_jwt(usuario, horas_expiracion=12):
    """Genera un JWT HS256 firmado con SECRET_KEY para el usuario autenticado."""
    ahora = int(time.time())
    header = {'alg': 'HS256', 'typ': 'JWT'}
    payload = {
        'sub': usuario.id,
        'clinica_id': usuario.clinica_id,
        'rol': usuario.rol,
        'iat': ahora,
        'exp': ahora + (horas_expiracion * 3600),
    }
    secret = current_app.config['SECRET_KEY'].encode('utf-8')
    header_b64 = _b64url_encode(json.dumps(header, separators=(',', ':')).encode('utf-8'))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(',', ':')).encode('utf-8'))
    signing_input = f'{header_b64}.{payload_b64}'.encode('ascii')
    firma = hmac.new(secret, signing_input, hashlib.sha256).digest()
    return f'{header_b64}.{payload_b64}.{_b64url_encode(firma)}'


def decodificar_token_jwt(token):
    """Valida firma y expiración de un JWT HS256; retorna el payload o lanza ValueError."""
    partes = token.split('.')
    if len(partes) != 3:
        raise ValueError('Formato de token inválido')

    header_b64, payload_b64, firma_b64 = partes
    secret = current_app.config['SECRET_KEY'].encode('utf-8')
    signing_input = f'{header_b64}.{payload_b64}'.encode('ascii')
    firma_esperada = _b64url_encode(hmac.new(secret, signing_input, hashlib.sha256).digest())

    if not hmac.compare_digest(firma_b64, firma_esperada):
        raise ValueError('Firma de token inválida')

    payload = json.loads(_b64url_decode(payload_b64).decode('utf-8'))
    if int(payload.get('exp', 0)) < int(time.time()):
        raise ValueError('El token ha expirado')

    return payload


def requerir_jwt(roles_permitidos=None):
    """Decorador que valida JWT, estado activo, pertenencia a la clínica y rol."""
    def decorador(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            auth_header = request.headers.get('Authorization', '')
            if not auth_header.startswith('Bearer '):
                return jsonify({'error': 'Token de autorización requerido'}), 401

            token = auth_header.split(' ', 1)[1].strip()
            try:
                payload = decodificar_token_jwt(token)
            except Exception as err:
                return jsonify({'error': str(err)}), 401

            from app import db
            from app.saas_admin.models import Clinica, Usuario

            usuario = db.session.get(Usuario, payload.get('sub'))
            if not usuario:
                return jsonify({'error': 'Usuario no encontrado'}), 401
            if not usuario.activo:
                return jsonify({'error': 'Esta cuenta está suspendida'}), 403

            if usuario.clinica_id:
                clinica = db.session.get(Clinica, usuario.clinica_id)
                if clinica and clinica.fecha_vencimiento and datetime.utcnow() > clinica.fecha_vencimiento:
                    return jsonify({'error': 'La suscripción de esta clínica ha vencido'}), 402

            clinica_id_ruta = kwargs.get('clinica_id')
            if clinica_id_ruta is not None and usuario.rol != 'superadmin':
                if usuario.clinica_id != clinica_id_ruta:
                    return jsonify({'error': 'No tienes permiso para acceder a otra clínica'}), 403

            if roles_permitidos and usuario.rol not in roles_permitidos:
                return jsonify({'error': 'No tienes permisos suficientes para esta acción'}), 403

            g.usuario_actual = usuario
            g.jwt_payload = payload
            return fn(*args, **kwargs)

        return wrapper
    return decorador
