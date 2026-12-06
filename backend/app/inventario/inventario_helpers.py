from datetime import datetime
from decimal import Decimal, InvalidOperation
from .models import ProductoInventario


def parse_fecha(valor):
    """Convierte una cadena YYYY-MM-DD a objeto date, o None si viene vacía."""
    if not valor:
        return None
    return datetime.strptime(str(valor).strip(), '%Y-%m-%d').date()


def parse_entero(valor, default=0, minimo=0):
    """Convierte a entero validando cota mínima."""
    if valor is None or valor == '':
        return default
    numero = int(valor)
    if numero < minimo:
        raise ValueError(f'El valor debe ser mayor o igual a {minimo}')
    return numero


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


def validar_sku_unico(clinica_id, codigo_sku, excluir_id=None):
    """Verifica que el SKU no exista en otro producto de la misma clínica."""
    if not codigo_sku:
        return True
    consulta = ProductoInventario.query.filter_by(
        clinica_id=clinica_id,
        codigo_sku=codigo_sku,
    )
    if excluir_id is not None:
        consulta = consulta.filter(ProductoInventario.id != excluir_id)
    return consulta.first() is None


def calcular_resumen(clinica_id, incluir_costo=True):
    """Calcula KPIs de inventario sobre los productos activos de la clínica."""
    activos = ProductoInventario.query.filter_by(clinica_id=clinica_id, activo=True).all()
    stock_bajo = sum(1 for p in activos if p.estado_stock() in ('bajo', 'agotado'))
    agotados = sum(1 for p in activos if p.estado_stock() == 'agotado')
    por_vencer = sum(1 for p in activos if p.estado_vencimiento() in ('por_vencer', 'vencido'))
    valor_venta = sum(float(p.precio_venta or 0) * p.stock_actual for p in activos)
    resumen = {
        'total_productos': len(activos),
        'stock_bajo': stock_bajo,
        'agotados': agotados,
        'por_vencer': por_vencer,
        'valor_venta': round(valor_venta, 2),
    }
    if incluir_costo:
        valor_costo = sum(float(p.precio_costo or 0) * p.stock_actual for p in activos)
        resumen['valor_costo'] = round(valor_costo, 2)
    return resumen


def serializar_producto(producto, incluir_costo=True):
    """Serializa el producto omitiendo precio_costo para usuarios no administradores."""
    data = producto.to_dict()
    if not incluir_costo:
        data.pop('precio_costo', None)
    return data
