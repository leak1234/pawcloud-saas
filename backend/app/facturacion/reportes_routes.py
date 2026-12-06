from flask import jsonify, send_file
from app import db
from app.auth_utils import ROLES_FACTURACION, requerir_jwt
from app.saas_admin.models import Clinica
from . import facturacion_bp
from .models import Factura
from .pdf_generator import generar_pdf_factura


@facturacion_bp.route('/api/clinica/<int:clinica_id>/facturacion/<int:factura_id>/pdf', methods=['GET'])
@requerir_jwt(ROLES_FACTURACION)
def descargar_pdf_factura(clinica_id, factura_id):
    """Genera y devuelve el comprobante PDF de una factura."""
    factura = Factura.query.filter_by(id=factura_id, clinica_id=clinica_id).first()
    if not factura:
        return jsonify({'error': 'Factura no encontrada'}), 404

    clinica = db.session.get(Clinica, clinica_id)
    pdf_buffer = generar_pdf_factura(clinica, factura)
    return send_file(
        pdf_buffer,
        as_attachment=False,
        download_name=f'{factura.numero_factura}.pdf',
        mimetype='application/pdf',
    )
