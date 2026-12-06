from datetime import datetime, timedelta
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generar_pdf_factura(clinica, factura):
    """Genera el comprobante PDF de la factura en memoria usando ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36
    )
    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle(
        'TituloFac', parent=estilos['Heading1'], fontSize=16, textColor=colors.HexColor('#0f4c5c')
    )
    estilo_celda = ParagraphStyle('CeldaFac', parent=estilos['Normal'], fontSize=9, leading=12)

    nombre_clinica = escape(clinica.nombre_negocio if clinica else 'PawCloud Vet')
    nit_clinica = escape(clinica.nit) if clinica and clinica.nit else 'S/N'
    dir_clinica = escape(clinica.direccion) if clinica and clinica.direccion else 'Sin dirección'
    fecha_local = (factura.fecha_emision - timedelta(hours=4)) if factura.fecha_emision else datetime.utcnow()
    dueno_nombre = escape(factura.dueno.nombre_completo if factura.dueno else 'Cliente Mostrador')

    elementos = [
        Paragraph(f'🐾 {nombre_clinica}', estilo_titulo),
        Paragraph(f'<b>NIT:</b> {nit_clinica} &nbsp;|&nbsp; <b>Dirección:</b> {dir_clinica}', estilos['Normal']),
        Spacer(1, 10),
        Paragraph(
            f'<b>COMPROBANTE:</b> {escape(factura.numero_factura)} &nbsp;&nbsp; '
            f'<b>ESTADO:</b> {escape(factura.estado.upper())}',
            estilos['Normal'],
        ),
        Paragraph(
            f'<b>Fecha:</b> {fecha_local.strftime("%Y-%m-%d %H:%M")} &nbsp;&nbsp; '
            f'<b>Cliente:</b> {dueno_nombre}',
            estilos['Normal'],
        ),
        Paragraph(
            f'<b>Método de Pago:</b> {escape(factura.metodo_pago)} &nbsp;&nbsp; '
            f'<b>Emitido por:</b> {escape(factura.usuario.nombre_completo if factura.usuario else "Sistema")}',
            estilos['Normal'],
        ),
        Spacer(1, 14),
    ]

    datos_tabla = [['Descripción', 'Tipo', 'Cant.', 'P. Unit. (Bs.)', 'Subtotal (Bs.)']]
    for d in factura.detalles:
        datos_tabla.append([
            Paragraph(escape(d.descripcion), estilo_celda),
            d.tipo_item.capitalize(),
            str(d.cantidad),
            f'{float(d.precio_unitario or 0):.2f}',
            f'{float(d.subtotal or 0):.2f}',
        ])

    tabla = Table(datos_tabla, colWidths=[230, 75, 45, 90, 90])
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0f4c5c')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (2, 0), (-1, -1), 'RIGHT'),
        ('ALIGN', (1, 0), (1, -1), 'CENTER'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
        ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8fafc')),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    elementos.append(tabla)
    elementos.append(Spacer(1, 12))

    elementos.append(Paragraph(f'<b>Subtotal:</b> Bs. {float(factura.subtotal or 0):.2f}', estilos['Normal']))
    elementos.append(Paragraph(f'<b>Descuento:</b> Bs. {float(factura.descuento or 0):.2f}', estilos['Normal']))
    elementos.append(Paragraph(f'<b>TOTAL A PAGAR: Bs. {float(factura.total or 0):.2f}</b>', estilos['Heading3']))
    if factura.notas:
        elementos.append(Spacer(1, 6))
        elementos.append(Paragraph(f'<b>Notas:</b> {escape(factura.notas)}', estilos['Normal']))

    doc.build(elementos)
    buffer.seek(0)
    return buffer
