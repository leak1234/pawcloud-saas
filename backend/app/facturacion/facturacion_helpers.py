from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from app.clinica.clinica_models import Servicio
from app.inventario.models import ProductoInventario
from .models import Factura

METODOS_PAGO_VALIDOS = ('Efectivo', 'QR / Transferencia', 'Tarjeta', 'Mixto')


def parse_decimal(valor, default='0.00', minimo=Decimal('0')):
    """Convierte a Decimal validando cota mínima."""
    if valor is None or valor == '':
        return Decimal(default)
    try:
        numero = Decimal(str(valor))
    except InvalidOperation:
        raise ValueError('Formato numérico inválido')
    if numero < minimo:
        raise ValueError(f'El monto debe ser mayor o igual a {minimo}')
    return numero


def siguiente_numero_factura(clinica_id):
    """Genera el siguiente correlativo FAC-00001 para la clínica."""
    ultima = (
        Factura.query.filter_by(clinica_id=clinica_id)
        .order_by(Factura.id.desc())
        .first()
    )
    if not ultima or not ultima.numero_factura:
        return 'FAC-00001'
    try:
        correlativo = int(str(ultima.numero_factura).split('-')[-1]) + 1
    except ValueError:
        correlativo = Factura.query.filter_by(clinica_id=clinica_id).count() + 1
    return f'FAC-{correlativo:05d}'


def calcular_resumen_facturacion(clinica_id):
    """Calcula KPIs diarios y mensuales de facturación para la clínica."""
    ahora_local = datetime.utcnow() - timedelta(hours=4)
    hoy_fecha = ahora_local.date()
    primer_dia_mes = datetime(ahora_local.year, ahora_local.month, 1)

    facturas = Factura.query.filter_by(clinica_id=clinica_id).all()
    pagadas = [f for f in facturas if f.estado == 'pagada']
    anuladas = sum(1 for f in facturas if f.estado == 'anulada')

    total_hoy = 0.0
    total_mes = 0.0
    for f in pagadas:
        fecha_loc = (f.fecha_emision - timedelta(hours=4)) if f.fecha_emision else None
        if not fecha_loc:
            continue
        if fecha_loc.date() == hoy_fecha:
            total_hoy += float(f.total or 0)
        if fecha_loc >= primer_dia_mes:
            total_mes += float(f.total or 0)

    return {
        'total_hoy': round(total_hoy, 2),
        'total_mes': round(total_mes, 2),
        'cantidad_pagadas': len(pagadas),
        'cantidad_anuladas': anuladas,
    }


def construir_item_factura(clinica_id, item_raw, stock_pendiente):
    """Valida y resuelve una línea de factura usando precios oficiales de catálogo."""
    tipo_item = (item_raw.get('tipo_item') or 'manual').strip().lower()
    if tipo_item not in ('servicio', 'producto', 'manual'):
        raise ValueError('Tipo de ítem inválido')

    try:
        cantidad = int(item_raw.get('cantidad', 1))
    except (TypeError, ValueError):
        raise ValueError('La cantidad debe ser un número entero')
    if cantidad <= 0:
        raise ValueError('La cantidad de cada ítem debe ser mayor a 0')

    servicio_id = None
    producto_id = None

    if tipo_item == 'servicio':
        servicio_id = item_raw.get('servicio_id')
        servicio = Servicio.query.filter_by(
            id=servicio_id, clinica_id=clinica_id, activo=True
        ).first()
        if not servicio:
            raise ValueError('Servicio no encontrado en esta clínica')
        descripcion = servicio.nombre
        precio_unitario = Decimal(str(servicio.precio_base or 0))
    elif tipo_item == 'producto':
        producto_id = item_raw.get('producto_id')
        producto = ProductoInventario.query.filter_by(
            id=producto_id, clinica_id=clinica_id, activo=True
        ).first()
        if not producto:
            raise ValueError('Producto no encontrado en el inventario de esta clínica')
        if not producto.vendible:
            raise ValueError(f'"{producto.nombre}" es de uso interno y no está habilitado para venta directa en caja')

        disponible = stock_pendiente.get(producto.id, producto.stock_actual)
        if disponible < cantidad:
            raise ValueError(
                f'Stock insuficiente para {producto.nombre} (disponible: {disponible})'
            )
        stock_pendiente[producto.id] = disponible - cantidad
        descripcion = producto.nombre
        precio_unitario = Decimal(str(producto.precio_venta or 0))
    else:
        descripcion = (item_raw.get('descripcion') or '').strip()
        if not descripcion:
            raise ValueError('La descripción del ítem manual es obligatoria')
        precio_unitario = parse_decimal(item_raw.get('precio_unitario'), default='0.00')

    subtotal_linea = (precio_unitario * cantidad).quantize(Decimal('0.01'))
    return {
        'tipo_item': tipo_item,
        'servicio_id': servicio_id,
        'producto_id': producto_id,
        'descripcion': descripcion,
        'cantidad': cantidad,
        'precio_unitario': precio_unitario,
        'subtotal': subtotal_linea,
    }
