from flask import g, jsonify, request
from app import db
from app.auth_utils import ROLES_ADMIN, ROLES_CLINICA, requerir_jwt
from . import inventario_bp
from .inventario_helpers import parse_entero, serializar_producto
from .models import MovimientoInventario, ProductoInventario


@inventario_bp.route('/api/clinica/<int:clinica_id>/inventario/<int:producto_id>/movimiento', methods=['POST'])
@requerir_jwt(ROLES_CLINICA)
def registrar_movimiento(clinica_id, producto_id):
    """Registra una entrada, salida o ajuste físico de stock para un producto."""
    producto = ProductoInventario.query.filter_by(id=producto_id, clinica_id=clinica_id).first()
    if not producto:
        return jsonify({'error': 'Producto no encontrado'}), 404
    if not producto.activo:
        return jsonify({'error': 'No se pueden registrar movimientos sobre un producto en la papelera'}), 400

    datos = request.get_json() or {}
    tipo = (datos.get('tipo') or '').strip().lower()
    if tipo not in ('entrada', 'salida', 'ajuste'):
        return jsonify({'error': 'Tipo de movimiento inválido (use entrada, salida o ajuste)'}), 400

    try:
        valor_cantidad = parse_entero(datos.get('cantidad'), default=-1, minimo=0)
    except ValueError as err:
        return jsonify({'error': str(err)}), 400

    if valor_cantidad < 0:
        return jsonify({'error': 'La cantidad es obligatoria'}), 400

    stock_anterior = producto.stock_actual

    if tipo == 'entrada':
        if valor_cantidad <= 0:
            return jsonify({'error': 'La cantidad de entrada debe ser mayor a 0'}), 400
        stock_nuevo = stock_anterior + valor_cantidad
        cantidad_mov = valor_cantidad
    elif tipo == 'salida':
        if valor_cantidad <= 0:
            return jsonify({'error': 'La cantidad de salida debe ser mayor a 0'}), 400
        if stock_anterior < valor_cantidad:
            return jsonify({'error': f'Stock insuficiente (disponible: {stock_anterior})'}), 400
        stock_nuevo = stock_anterior - valor_cantidad
        cantidad_mov = valor_cantidad
    else:
        if valor_cantidad == stock_anterior:
            return jsonify({'error': 'El nuevo stock coincide con el stock actual'}), 400
        stock_nuevo = valor_cantidad
        cantidad_mov = abs(stock_nuevo - stock_anterior)

    try:
        producto.stock_actual = stock_nuevo
        movimiento = MovimientoInventario(
            clinica_id=clinica_id,
            producto_id=producto.id,
            usuario_id=g.usuario_actual.id,
            tipo=tipo,
            cantidad=cantidad_mov,
            stock_anterior=stock_anterior,
            stock_nuevo=stock_nuevo,
            motivo=(datos.get('motivo') or '').strip() or f'Movimiento de {tipo}',
        )
        db.session.add(movimiento)
        db.session.commit()
        es_admin = g.usuario_actual.rol in ROLES_ADMIN
        return jsonify({
            'mensaje': 'Movimiento registrado exitosamente',
            'producto': serializar_producto(producto, incluir_costo=es_admin),
            'movimiento': movimiento.to_dict(),
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@inventario_bp.route('/api/clinica/<int:clinica_id>/inventario/<int:producto_id>/movimientos', methods=['GET'])
@requerir_jwt(ROLES_CLINICA)
def historial_producto(clinica_id, producto_id):
    """Devuelve el historial de movimientos (kardex) de un producto de la clínica."""
    producto = ProductoInventario.query.filter_by(id=producto_id, clinica_id=clinica_id).first()
    if not producto:
        return jsonify({'error': 'Producto no encontrado'}), 404

    movimientos = (
        MovimientoInventario.query.filter_by(clinica_id=clinica_id, producto_id=producto_id)
        .order_by(MovimientoInventario.fecha.desc(), MovimientoInventario.id.desc())
        .limit(100)
        .all()
    )
    return jsonify([m.to_dict() for m in movimientos]), 200


@inventario_bp.route('/api/clinica/<int:clinica_id>/inventario/movimientos', methods=['GET'])
@requerir_jwt(ROLES_CLINICA)
def historial_clinica(clinica_id):
    """Devuelve los últimos movimientos de inventario de toda la clínica."""
    movimientos = (
        MovimientoInventario.query.filter_by(clinica_id=clinica_id)
        .order_by(MovimientoInventario.fecha.desc(), MovimientoInventario.id.desc())
        .limit(100)
        .all()
    )
    return jsonify([m.to_dict() for m in movimientos]), 200
