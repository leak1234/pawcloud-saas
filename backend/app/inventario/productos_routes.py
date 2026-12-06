from flask import g, jsonify, request
from sqlalchemy import or_
from app import db
from app.auth_utils import ROLES_ADMIN, ROLES_CLINICA, requerir_jwt
from . import inventario_bp
from .inventario_helpers import (
    calcular_resumen,
    parse_decimal,
    parse_entero,
    parse_fecha,
    serializar_producto,
    validar_sku_unico,
)
from .models import MovimientoInventario, ProductoInventario


@inventario_bp.route('/api/clinica/<int:clinica_id>/inventario', methods=['GET'])
@requerir_jwt(ROLES_CLINICA)
def obtener_productos(clinica_id):
    """Lista los productos del inventario de una clínica con filtros y resumen."""
    estado = request.args.get('estado', 'activos')
    categoria = (request.args.get('categoria') or '').strip()
    buscar = (request.args.get('buscar') or '').strip()
    alerta = (request.args.get('alerta') or '').strip()
    vendible_param = (request.args.get('vendible') or '').strip().lower()

    consulta = ProductoInventario.query.filter_by(
        clinica_id=clinica_id,
        activo=(estado != 'inactivos'),
    )

    if vendible_param in ('true', '1', 'si'):
        consulta = consulta.filter(ProductoInventario.vendible.is_(True))
    elif vendible_param in ('false', '0', 'no'):
        consulta = consulta.filter(ProductoInventario.vendible.is_(False))

    if categoria:
        consulta = consulta.filter(ProductoInventario.categoria == categoria)

    if buscar:
        patron = f'%{buscar}%'
        consulta = consulta.filter(
            or_(
                ProductoInventario.nombre.ilike(patron),
                ProductoInventario.codigo_sku.ilike(patron),
                ProductoInventario.proveedor.ilike(patron),
                ProductoInventario.lote.ilike(patron),
            )
        )

    productos = consulta.order_by(ProductoInventario.nombre.asc()).all()

    if alerta == 'stock_bajo':
        productos = [p for p in productos if p.estado_stock() in ('bajo', 'agotado')]
    elif alerta == 'por_vencer':
        productos = [p for p in productos if p.estado_vencimiento() in ('por_vencer', 'vencido')]

    es_admin = g.usuario_actual.rol in ROLES_ADMIN
    return jsonify({
        'productos': [serializar_producto(p, incluir_costo=es_admin) for p in productos],
        'resumen': calcular_resumen(clinica_id, incluir_costo=es_admin),
    }), 200


@inventario_bp.route('/api/clinica/<int:clinica_id>/inventario', methods=['POST'])
@requerir_jwt(ROLES_ADMIN)
def crear_producto(clinica_id):
    """Registra un nuevo producto en el inventario de la clínica."""
    datos = request.get_json() or {}
    nombre = (datos.get('nombre') or '').strip()
    if not nombre:
        return jsonify({'error': 'El nombre del producto es obligatorio'}), 400

    codigo_sku = (datos.get('codigo_sku') or '').strip() or None
    if not validar_sku_unico(clinica_id, codigo_sku):
        return jsonify({'error': f'El código SKU {codigo_sku} ya existe en esta clínica'}), 409

    try:
        stock_actual = parse_entero(datos.get('stock_actual'), default=0, minimo=0)
        stock_minimo = parse_entero(datos.get('stock_minimo'), default=5, minimo=0)
        precio_costo = parse_decimal(datos.get('precio_costo'), default='0.00')
        precio_venta = parse_decimal(datos.get('precio_venta'), default='0.00')
        fecha_vencimiento = parse_fecha(datos.get('fecha_vencimiento'))
    except ValueError as err:
        return jsonify({'error': str(err)}), 400

    try:
        producto = ProductoInventario(
            clinica_id=clinica_id,
            codigo_sku=codigo_sku,
            nombre=nombre,
            categoria=(datos.get('categoria') or 'Medicamento').strip(),
            unidad_medida=(datos.get('unidad_medida') or 'unidad').strip(),
            stock_actual=stock_actual,
            stock_minimo=stock_minimo,
            precio_costo=precio_costo,
            precio_venta=precio_venta,
            lote=(datos.get('lote') or '').strip() or None,
            fecha_vencimiento=fecha_vencimiento,
            proveedor=(datos.get('proveedor') or '').strip() or None,
            vendible=bool(datos.get('vendible', True)),
            activo=True,
        )
        db.session.add(producto)
        db.session.flush()

        if stock_actual > 0:
            db.session.add(MovimientoInventario(
                clinica_id=clinica_id,
                producto_id=producto.id,
                usuario_id=g.usuario_actual.id,
                tipo='entrada',
                cantidad=stock_actual,
                stock_anterior=0,
                stock_nuevo=stock_actual,
                motivo='Stock inicial',
            ))

        db.session.commit()
        return jsonify({
            'mensaje': 'Producto registrado exitosamente',
            'producto': producto.to_dict(),
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@inventario_bp.route('/api/clinica/<int:clinica_id>/inventario/<int:producto_id>', methods=['PUT'])
@requerir_jwt(ROLES_ADMIN)
def editar_producto(clinica_id, producto_id):
    """Actualiza la ficha de un producto perteneciente a la clínica."""
    producto = ProductoInventario.query.filter_by(id=producto_id, clinica_id=clinica_id).first()
    if not producto:
        return jsonify({'error': 'Producto no encontrado'}), 404

    datos = request.get_json() or {}
    nombre = ((datos.get('nombre') if 'nombre' in datos else producto.nombre) or '').strip()
    if not nombre:
        return jsonify({'error': 'El nombre del producto es obligatorio'}), 400

    codigo_sku = (datos.get('codigo_sku') or '').strip() or None if 'codigo_sku' in datos else producto.codigo_sku
    if not validar_sku_unico(clinica_id, codigo_sku, excluir_id=producto.id):
        return jsonify({'error': f'El código SKU {codigo_sku} ya existe en esta clínica'}), 409

    try:
        if 'stock_minimo' in datos:
            producto.stock_minimo = parse_entero(datos.get('stock_minimo'), default=producto.stock_minimo, minimo=0)
        if 'precio_costo' in datos:
            producto.precio_costo = parse_decimal(datos.get('precio_costo'))
        if 'precio_venta' in datos:
            producto.precio_venta = parse_decimal(datos.get('precio_venta'))
        if 'fecha_vencimiento' in datos:
            producto.fecha_vencimiento = parse_fecha(datos.get('fecha_vencimiento'))
    except ValueError as err:
        return jsonify({'error': str(err)}), 400

    try:
        producto.nombre = nombre
        producto.codigo_sku = codigo_sku
        if 'categoria' in datos:
            producto.categoria = (datos.get('categoria') or producto.categoria).strip()
        if 'unidad_medida' in datos:
            producto.unidad_medida = (datos.get('unidad_medida') or producto.unidad_medida).strip()
        if 'lote' in datos:
            producto.lote = (datos.get('lote') or '').strip() or None
        if 'proveedor' in datos:
            producto.proveedor = (datos.get('proveedor') or '').strip() or None
        if 'vendible' in datos:
            producto.vendible = bool(datos['vendible'])

        db.session.commit()
        return jsonify({
            'mensaje': 'Producto actualizado',
            'producto': producto.to_dict(),
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@inventario_bp.route('/api/clinica/<int:clinica_id>/inventario/<int:producto_id>', methods=['DELETE'])
@requerir_jwt(ROLES_ADMIN)
def eliminar_producto(clinica_id, producto_id):
    """Envía un producto a la papelera (baja lógica)."""
    producto = ProductoInventario.query.filter_by(id=producto_id, clinica_id=clinica_id).first()
    if not producto:
        return jsonify({'error': 'Producto no encontrado'}), 404

    producto.activo = False
    db.session.commit()
    return jsonify({'mensaje': 'Producto enviado a la papelera'}), 200


@inventario_bp.route('/api/clinica/<int:clinica_id>/inventario/<int:producto_id>/restaurar', methods=['PATCH'])
@requerir_jwt(ROLES_ADMIN)
def restaurar_producto(clinica_id, producto_id):
    """Restaura un producto previamente enviado a la papelera."""
    producto = ProductoInventario.query.filter_by(id=producto_id, clinica_id=clinica_id).first()
    if not producto:
        return jsonify({'error': 'Producto no encontrado'}), 404

    producto.activo = True
    db.session.commit()
    return jsonify({'mensaje': 'Producto restaurado'}), 200
