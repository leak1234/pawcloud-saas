from datetime import datetime, timedelta
from app import db


class Factura(db.Model):
    """Comprobantes de venta de servicios y productos emitidos por una clínica."""

    __tablename__ = 'facturas'

    id = db.Column(db.Integer, primary_key=True)
    clinica_id = db.Column(db.Integer, db.ForeignKey('clinicas.id'), nullable=False)
    numero_factura = db.Column(db.String(30), nullable=False)
    dueno_id = db.Column(db.Integer, db.ForeignKey('duenos.id'), nullable=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=True)
    consulta_id = db.Column(db.Integer, db.ForeignKey('consultas.id'), nullable=True)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0.0)
    descuento = db.Column(db.Numeric(10, 2), nullable=False, default=0.0)
    total = db.Column(db.Numeric(10, 2), nullable=False, default=0.0)
    metodo_pago = db.Column(db.String(40), nullable=False, default='Efectivo')
    estado = db.Column(db.String(20), nullable=False, default='pagada')  # 'pagada', 'anulada'
    notas = db.Column(db.String(255), nullable=True)
    fecha_emision = db.Column(db.DateTime, default=datetime.utcnow)

    dueno = db.relationship('Dueno', lazy=True)
    usuario = db.relationship('Usuario', lazy=True)
    detalles = db.relationship(
        'DetalleFactura',
        backref='factura',
        lazy=True,
        cascade='all, delete-orphan',
    )

    __table_args__ = (
        db.Index('ix_fac_clinica_fecha', 'clinica_id', 'fecha_emision'),
        db.Index('ix_fac_clinica_estado', 'clinica_id', 'estado'),
        db.UniqueConstraint('clinica_id', 'numero_factura', name='uq_fac_clinica_numero'),
    )

    def to_dict(self, incluir_detalles=False):
        """Serializa la factura para respuestas JSON."""
        fecha_local = (self.fecha_emision - timedelta(hours=4)) if self.fecha_emision else None
        data = {
            'id': self.id,
            'clinica_id': self.clinica_id,
            'numero_factura': self.numero_factura,
            'dueno_id': self.dueno_id,
            'dueno_nombre': self.dueno.nombre_completo if self.dueno else 'Cliente Mostrador',
            'usuario_id': self.usuario_id,
            'usuario_nombre': self.usuario.nombre_completo if self.usuario else 'Sistema',
            'consulta_id': self.consulta_id,
            'subtotal': float(self.subtotal) if self.subtotal is not None else 0.0,
            'descuento': float(self.descuento) if self.descuento is not None else 0.0,
            'total': float(self.total) if self.total is not None else 0.0,
            'metodo_pago': self.metodo_pago,
            'estado': self.estado,
            'notas': self.notas or '',
            'fecha_emision': fecha_local.strftime('%Y-%m-%d %H:%M') if fecha_local else None,
            'items_count': len(self.detalles),
        }
        if incluir_detalles:
            data['detalles'] = [d.to_dict() for d in self.detalles]
        return data


class DetalleFactura(db.Model):
    """Líneas de detalle (servicios, productos de inventario o conceptos manuales) de una factura."""

    __tablename__ = 'detalles_factura'

    id = db.Column(db.Integer, primary_key=True)
    factura_id = db.Column(db.Integer, db.ForeignKey('facturas.id'), nullable=False)
    tipo_item = db.Column(db.String(20), nullable=False, default='manual')  # 'servicio', 'producto', 'manual'
    servicio_id = db.Column(db.Integer, db.ForeignKey('servicios.id'), nullable=True)
    producto_id = db.Column(db.Integer, db.ForeignKey('productos_inventario.id'), nullable=True)
    descripcion = db.Column(db.String(200), nullable=False)
    cantidad = db.Column(db.Integer, nullable=False, default=1)
    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False, default=0.0)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False, default=0.0)

    def to_dict(self):
        """Serializa la línea de detalle para respuestas JSON."""
        return {
            'id': self.id,
            'factura_id': self.factura_id,
            'tipo_item': self.tipo_item,
            'servicio_id': self.servicio_id,
            'producto_id': self.producto_id,
            'descripcion': self.descripcion,
            'cantidad': self.cantidad,
            'precio_unitario': float(self.precio_unitario) if self.precio_unitario is not None else 0.0,
            'subtotal': float(self.subtotal) if self.subtotal is not None else 0.0,
        }
