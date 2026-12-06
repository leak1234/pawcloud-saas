from datetime import datetime, timedelta
from app import db


class ProductoInventario(db.Model):
    """Modelo de productos e insumos médicos pertenecientes a una clínica."""

    __tablename__ = 'productos_inventario'

    id = db.Column(db.Integer, primary_key=True)
    clinica_id = db.Column(db.Integer, db.ForeignKey('clinicas.id'), nullable=False)
    codigo_sku = db.Column(db.String(50), nullable=True)
    nombre = db.Column(db.String(150), nullable=False)
    categoria = db.Column(db.String(50), nullable=False, default='Medicamento')
    unidad_medida = db.Column(db.String(30), nullable=False, default='unidad')
    stock_actual = db.Column(db.Integer, nullable=False, default=0)
    stock_minimo = db.Column(db.Integer, nullable=False, default=5)
    precio_costo = db.Column(db.Numeric(10, 2), nullable=False, default=0.0)
    precio_venta = db.Column(db.Numeric(10, 2), nullable=False, default=0.0)
    lote = db.Column(db.String(50), nullable=True)
    fecha_vencimiento = db.Column(db.Date, nullable=True)
    proveedor = db.Column(db.String(120), nullable=True)
    vendible = db.Column(db.Boolean, nullable=False, default=True)
    activo = db.Column(db.Boolean, nullable=False, default=True)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)

    movimientos = db.relationship(
        'MovimientoInventario',
        backref='producto',
        lazy=True,
        cascade='all, delete-orphan'
    )

    __table_args__ = (
        db.Index('ix_prod_clinica_activo', 'clinica_id', 'activo'),
        db.Index('ix_prod_clinica_categoria', 'clinica_id', 'categoria'),
        db.Index('ix_prod_clinica_vencimiento', 'clinica_id', 'fecha_vencimiento'),
        db.Index(
            'uq_prod_clinica_sku',
            'clinica_id',
            'codigo_sku',
            unique=True,
            postgresql_where=db.text("codigo_sku IS NOT NULL AND codigo_sku <> ''")
        ),
    )

    def estado_stock(self):
        """Clasifica el nivel de stock del producto."""
        if self.stock_actual <= 0:
            return 'agotado'
        if self.stock_actual <= self.stock_minimo:
            return 'bajo'
        return 'normal'

    def estado_vencimiento(self):
        """Clasifica la vigencia según la fecha de vencimiento (ventana de 30 días)."""
        if not self.fecha_vencimiento:
            return 'sin_fecha'
        hoy = (datetime.utcnow() - timedelta(hours=4)).date()
        if self.fecha_vencimiento < hoy:
            return 'vencido'
        if self.fecha_vencimiento <= hoy + timedelta(days=30):
            return 'por_vencer'
        return 'vigente'

    def to_dict(self):
        """Serializa el producto para respuestas JSON."""
        return {
            'id': self.id,
            'clinica_id': self.clinica_id,
            'codigo_sku': self.codigo_sku or '',
            'nombre': self.nombre,
            'categoria': self.categoria,
            'unidad_medida': self.unidad_medida,
            'stock_actual': self.stock_actual,
            'stock_minimo': self.stock_minimo,
            'precio_costo': float(self.precio_costo) if self.precio_costo is not None else 0.0,
            'precio_venta': float(self.precio_venta) if self.precio_venta is not None else 0.0,
            'lote': self.lote or '',
            'fecha_vencimiento': self.fecha_vencimiento.strftime('%Y-%m-%d') if self.fecha_vencimiento else None,
            'proveedor': self.proveedor or '',
            'vendible': self.vendible,
            'activo': self.activo,
            'fecha_registro': self.fecha_registro.strftime('%Y-%m-%d %H:%M') if self.fecha_registro else None,
            'estado_stock': self.estado_stock(),
            'estado_vencimiento': self.estado_vencimiento(),
        }


class MovimientoInventario(db.Model):
    """Kardex de entradas, salidas y ajustes de stock por clínica y producto."""

    __tablename__ = 'movimientos_inventario'

    id = db.Column(db.Integer, primary_key=True)
    clinica_id = db.Column(db.Integer, db.ForeignKey('clinicas.id'), nullable=False)
    producto_id = db.Column(db.Integer, db.ForeignKey('productos_inventario.id'), nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    tipo = db.Column(db.String(20), nullable=False)  # 'entrada', 'salida', 'ajuste'
    cantidad = db.Column(db.Integer, nullable=False)
    stock_anterior = db.Column(db.Integer, nullable=False)
    stock_nuevo = db.Column(db.Integer, nullable=False)
    motivo = db.Column(db.String(200), nullable=True)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)

    usuario = db.relationship('Usuario', lazy=True)

    __table_args__ = (
        db.Index('ix_mov_clinica_fecha', 'clinica_id', 'fecha'),
        db.Index('ix_mov_producto_fecha', 'producto_id', 'fecha'),
    )

    def to_dict(self):
        """Serializa el movimiento de inventario para respuestas JSON."""
        fecha_local = (self.fecha - timedelta(hours=4)) if self.fecha else None
        return {
            'id': self.id,
            'clinica_id': self.clinica_id,
            'producto_id': self.producto_id,
            'producto_nombre': self.producto.nombre if self.producto else None,
            'usuario_id': self.usuario_id,
            'usuario_nombre': self.usuario.nombre_completo if self.usuario else 'Sistema',
            'tipo': self.tipo,
            'cantidad': self.cantidad,
            'stock_anterior': self.stock_anterior,
            'stock_nuevo': self.stock_nuevo,
            'motivo': self.motivo or '',
            'fecha': fecha_local.strftime('%Y-%m-%d %H:%M') if fecha_local else None,
        }
