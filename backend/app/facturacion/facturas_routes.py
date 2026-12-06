from decimal import Decimal
from flask import g, jsonify, request
from sqlalchemy import or_

from app import db
from app.auth_utils import ROLES_ADMIN, ROLES_FACTURACION, requerir_jwt
from app.clinica.clinica_models import Consulta, Dueno, Mascota
from app.inventario.models import MovimientoInventario, ProductoInventario
from . import facturacion_bp
from .facturacion_helpers import (
    METODOS_PAGO_VALIDOS,
    calcular_resumen_facturacion,
    construir_item_factura,
    parse_decimal,
    siguiente_numero_factura,
)
from .models import DetalleFactura, Factura


@facturacion_bp.route('/api/clinica/<int:clinica_id>/facturacion', methods=['GET'])
@requerir_jwt(ROLES_FACTURACION)
def listar_facturas(clinica_id):
    """Lista las facturas emitidas por la clínica con filtros y resumen de ingresos."""
    estado = (request.args.get('estado') or '').strip()
    buscar = (request.args.get('buscar') or '').strip()

    consulta = Factura.query.filter_by(clinica_id=clinica_id)
    if estado in ('pagada', 'anulada'):
        consulta = consulta.filter(Factura.estado == estado)

    if buscar:
        patron = f'%{buscar}%'
        consulta = consulta.outerjoin(Dueno, Factura.dueno_id == Dueno.id).filter(
            or_(
                Factura.numero_factura.ilike(patron),
                Dueno.nombre_completo.ilike(patron),
            )
        )

    facturas = consulta.order_by(Factura.fecha_emision.desc(), Factura.id.desc()).limit(200).all()
    return jsonify({
        'facturas': [f.to_dict() for f in facturas],
        'resumen': calcular_resumen_facturacion(clinica_id),
    }), 200


@facturacion_bp.route('/api/clinica/<int:clinica_id>/facturacion/<int:factura_id>', methods=['GET'])
@requerir_jwt(ROLES_FACTURACION)
def obtener_factura(clinica_id, factura_id):
    """Devuelve el detalle completo de una factura perteneciente a la clínica."""
    factura = Factura.query.filter_by(id=factura_id, clinica_id=clinica_id).first()
    if not factura:
        return jsonify({'error': 'Factura no encontrada'}), 404
    return jsonify(factura.to_dict(incluir_detalles=True)), 200


@facturacion_bp.route('/api/clinica/<int:clinica_id>/facturacion/consultas-pendientes', methods=['GET'])
@requerir_jwt(ROLES_FACTURACION)
def listar_consultas_pendientes_cobro(clinica_id):
    """Lista consultas completadas de la clínica que aún no han sido facturadas."""
    cobradas_ids = [
        row[0]
        for row in db.session.query(Factura.consulta_id)
        .filter(Factura.clinica_id == clinica_id, Factura.estado == 'pagada', Factura.consulta_id.isnot(None))
        .all()
    ]
    consulta_q = (
        Consulta.query.join(Mascota, Consulta.mascota_id == Mascota.id)
        .join(Dueno, Mascota.dueno_id == Dueno.id)
        .filter(Dueno.clinica_id == clinica_id, Consulta.estado == 'completada')
    )
    if cobradas_ids:
        consulta_q = consulta_q.filter(Consulta.id.notin_(cobradas_ids))

    pendientes = consulta_q.order_by(Consulta.fecha_consulta.desc()).limit(50).all()
    return jsonify([
        {
            'id': c.id,
            'fecha_consulta': c.fecha_consulta.strftime('%Y-%m-%d %H:%M') if c.fecha_consulta else None,
            'motivo': c.motivo,
            'dueno_id': c.paciente.dueno_id,
            'dueno_nombre': c.paciente.propietario.nombre_completo,
            'mascota_nombre': c.paciente.nombre,
            'servicio_id': c.servicio_id,
            'servicio_nombre': c.servicio.nombre if c.servicio else None,
            'precio_base': float(c.servicio.precio_base or 0) if c.servicio else 0.0,
        }
        for c in pendientes
    ]), 200


@facturacion_bp.route('/api/clinica/<int:clinica_id>/facturacion', methods=['POST'])
@requerir_jwt(ROLES_FACTURACION)
def crear_factura(clinica_id):
    """Emite una factura, calcula totales y descuenta automáticamente el stock de productos."""
    datos = request.get_json() or {}
    items_raw = datos.get('items') or []
    if not items_raw:
        return jsonify({'error': 'Debe incluir al menos un servicio o producto en la factura'}), 400

    dueno_id = datos.get('dueno_id') or None
    if dueno_id is not None:
        dueno = Dueno.query.filter_by(id=dueno_id, clinica_id=clinica_id).first()
        if not dueno:
            return jsonify({'error': 'El cliente seleccionado no pertenece a esta clínica'}), 404

    consulta_id = datos.get('consulta_id') or None
    if consulta_id is not None:
        consulta = (
            Consulta.query.join(Mascota, Consulta.mascota_id == Mascota.id)
            .join(Dueno, Mascota.dueno_id == Dueno.id)
            .filter(Consulta.id == consulta_id, Dueno.clinica_id == clinica_id)
            .first()
        )
        if not consulta:
            return jsonify({'error': 'La consulta seleccionada no pertenece a esta clínica'}), 404
        ya_facturada = Factura.query.filter_by(
            clinica_id=clinica_id, consulta_id=consulta_id, estado='pagada'
        ).first()
        if ya_facturada:
            return jsonify({'error': f'Esta consulta ya fue cobrada en {ya_facturada.numero_factura}'}), 409

    metodo_pago = (datos.get('metodo_pago') or 'Efectivo').strip()
    if metodo_pago not in METODOS_PAGO_VALIDOS:
        return jsonify({'error': 'Método de pago inválido'}), 400

    try:
        descuento = parse_decimal(datos.get('descuento'), default='0.00').quantize(Decimal('0.01'))
        stock_pendiente = {}
        items_validados = [
            construir_item_factura(clinica_id, item, stock_pendiente) for item in items_raw
        ]
    except ValueError as err:
        return jsonify({'error': str(err)}), 400

    subtotal = sum((item['subtotal'] for item in items_validados), Decimal('0.00'))
    if descuento > subtotal:
        return jsonify({'error': 'El descuento no puede superar el subtotal de la factura'}), 400
    total = (subtotal - descuento).quantize(Decimal('0.01'))

    try:
        numero_factura = siguiente_numero_factura(clinica_id)
        factura = Factura(
            clinica_id=clinica_id,
            numero_factura=numero_factura,
            dueno_id=dueno_id,
            usuario_id=g.usuario_actual.id,
            consulta_id=consulta_id,
            subtotal=subtotal,
            descuento=descuento,
            total=total,
            metodo_pago=metodo_pago,
            estado='pagada',
            notas=(datos.get('notas') or '').strip() or None,
        )
        db.session.add(factura)
        db.session.flush()

        for item in items_validados:
            db.session.add(DetalleFactura(
                factura_id=factura.id,
                tipo_item=item['tipo_item'],
                servicio_id=item['servicio_id'],
                producto_id=item['producto_id'],
                descripcion=item['descripcion'],
                cantidad=item['cantidad'],
                precio_unitario=item['precio_unitario'],
                subtotal=item['subtotal'],
            ))

            if item['tipo_item'] == 'producto' and item['producto_id']:
                producto = db.session.get(ProductoInventario, item['producto_id'])
                stock_anterior = producto.stock_actual
                stock_nuevo = stock_anterior - item['cantidad']
                producto.stock_actual = stock_nuevo
                db.session.add(MovimientoInventario(
                    clinica_id=clinica_id,
                    producto_id=producto.id,
                    usuario_id=g.usuario_actual.id,
                    tipo='salida',
                    cantidad=item['cantidad'],
                    stock_anterior=stock_anterior,
                    stock_nuevo=stock_nuevo,
                    motivo=f'Venta {numero_factura}',
                ))

        db.session.commit()
        return jsonify({
            'mensaje': f'Factura {numero_factura} emitida correctamente',
            'factura': factura.to_dict(incluir_detalles=True),
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@facturacion_bp.route('/api/clinica/<int:clinica_id>/facturacion/<int:factura_id>/anular', methods=['PATCH'])
@requerir_jwt(ROLES_ADMIN)
def anular_factura(clinica_id, factura_id):
    """Anula una factura (solo admin) y revierte al inventario los productos vendidos."""
    factura = Factura.query.filter_by(id=factura_id, clinica_id=clinica_id).first()
    if not factura:
        return jsonify({'error': 'Factura no encontrada'}), 404
    if factura.estado == 'anulada':
        return jsonify({'error': 'Esta factura ya fue anulada'}), 400

    try:
        factura.estado = 'anulada'
        for d in factura.detalles:
            if d.tipo_item == 'producto' and d.producto_id:
                producto = ProductoInventario.query.filter_by(
                    id=d.producto_id, clinica_id=clinica_id
                ).first()
                if producto:
                    stock_anterior = producto.stock_actual
                    stock_nuevo = stock_anterior + d.cantidad
                    producto.stock_actual = stock_nuevo
                    db.session.add(MovimientoInventario(
                        clinica_id=clinica_id,
                        producto_id=producto.id,
                        usuario_id=g.usuario_actual.id,
                        tipo='entrada',
                        cantidad=d.cantidad,
                        stock_anterior=stock_anterior,
                        stock_nuevo=stock_nuevo,
                        motivo=f'Anulación {factura.numero_factura}',
                    ))

        db.session.commit()
        return jsonify({
            'mensaje': f'Factura {factura.numero_factura} anulada y stock restaurado',
            'factura': factura.to_dict(incluir_detalles=True),
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500
