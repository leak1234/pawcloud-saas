from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from flask import jsonify, send_file
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.auth_utils import ROLES_SUPERADMIN, requerir_jwt
from . import saas_admin_bp
from .models import Clinica, Plan, RegistroAuditoria, Usuario


def _generar_pdf_auditoria():
    logs = RegistroAuditoria.query.order_by(RegistroAuditoria.fecha.desc()).all()
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle('Titulo', parent=estilos['Heading1'], fontSize=16, textColor=colors.HexColor('#1e293b'), spaceAfter=20)
    estilo_celda = ParagraphStyle('Celda', parent=estilos['Normal'], fontSize=9, textColor=colors.HexColor('#1e293b'), leading=12)

    elementos = [
        Paragraph("📋 Historial de Auditoría de PawCloud", estilo_titulo),
        Paragraph(f"Fecha de generación: {datetime.now().strftime('%Y-%m-%d %H:%M')}", estilos['Normal']),
        Spacer(1, 15),
    ]

    datos_tabla = [["Fecha", "Operador", "Acción", "Detalles"]]
    for log in logs:
        datos_tabla.append([
            log.fecha.strftime('%Y-%m-%d %H:%M'),
            escape(log.operador),
            escape(log.accion),
            Paragraph(escape(log.detalles), estilo_celda),
        ])
    if len(datos_tabla) == 1:
        datos_tabla.append(["", "", "Sin registros actuales", ""])

    tabla = Table(datos_tabla, colWidths=[90, 80, 100, 260])
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e293b')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8fafc')),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('FONTSIZE', (0, 1), (-1, -1), 9),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elementos.append(tabla)
    doc.build(elementos)
    buffer.seek(0)
    return send_file(buffer, as_attachment=False, download_name="auditoria_pawcloud.pdf", mimetype='application/pdf')


def _generar_pdf_facturacion_saas():
    clinicas = Clinica.query.order_by(Clinica.id.asc()).all()
    planes_dict = {p.id: p for p in Plan.query.all()}
    ahora = datetime.utcnow()

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle('TituloFacSaaS', parent=estilos['Heading1'], fontSize=16, textColor=colors.HexColor('#0f4c5c'), spaceAfter=14)
    estilo_celda = ParagraphStyle('CeldaFacSaaS', parent=estilos['Normal'], fontSize=9, leading=12)

    datos_tabla = [["Clínica", "Plan", "Estado", "Vencimiento", "Mensual ($)"]]
    mrr_total = 0.0
    activas_count = 0

    for c in clinicas:
        admin_local = Usuario.query.filter_by(clinica_id=c.id, rol='admin').first()
        plan = planes_dict.get(c.plan_id)
        precio_plan = float(plan.precio) if plan else 0.0

        if admin_local and not admin_local.activo:
            estado = "Suspendida"
        elif c.fecha_vencimiento and c.fecha_vencimiento < ahora:
            estado = "Vencida"
        else:
            estado = "Activa"
            activas_count += 1
            mrr_total += precio_plan

        datos_tabla.append([
            Paragraph(escape(c.nombre_negocio), estilo_celda),
            escape(plan.nombre if plan else "Sin Plan"),
            estado,
            c.fecha_vencimiento.strftime('%Y-%m-%d') if c.fecha_vencimiento else "Sin fecha",
            f"${precio_plan:.2f}",
        ])

    if len(datos_tabla) == 1:
        datos_tabla.append(["Sin clínicas registradas", "-", "-", "-", "$0.00"])

    elementos = [
        Paragraph("💰 Reporte de Facturación y Suscripciones (MRR)", estilo_titulo),
        Paragraph(f"Fecha de generación: {datetime.now().strftime('%Y-%m-%d %H:%M')}", estilos['Normal']),
        Paragraph(f"<b>Clínicas Activas:</b> {activas_count} de {len(clinicas)} &nbsp;|&nbsp; <b>MRR Estimado:</b> ${mrr_total:.2f}", estilos['Normal']),
        Spacer(1, 14),
    ]

    tabla = Table(datos_tabla, colWidths=[180, 100, 80, 90, 80])
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f4c5c')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (2, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (4, 0), (4, -1), 'RIGHT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8fafc')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elementos.append(tabla)
    doc.build(elementos)
    buffer.seek(0)
    return send_file(buffer, as_attachment=False, download_name="facturacion_saas_pawcloud.pdf", mimetype='application/pdf')


@saas_admin_bp.route('/api/admin/reportes/pdf/<tipo>', methods=['GET'])
@requerir_jwt(ROLES_SUPERADMIN)
def descargar_pdf(tipo):
    if tipo == 'auditoria':
        return _generar_pdf_auditoria()
    if tipo == 'facturacion':
        return _generar_pdf_facturacion_saas()
    return jsonify({"error": "Tipo de reporte no válido"}), 400
