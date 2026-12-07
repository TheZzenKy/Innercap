import io
from pathlib import Path
from xml.sax.saxutils import escape

import qrcode
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, Paragraph

from .utils import fecha_larga, rango_fechas

IMG = Path(__file__).resolve().parent / "static" / "img"
W, H = landscape(letter)      # 792 x 612 pt
K = 0.9                       # el diseño se midió en px a 80 dpi: 1 px = 0.9 pt


def X(px):
    return px * K


def Y(px):                    # px medido desde arriba
    return H - px * K


def _ornamento(c, ox, oy, angulo):
    """Tres barras grises con punta. Origen en el borde; apuntan hacia abajo antes de rotar."""
    c.saveState()
    c.translate(X(ox), Y(oy))
    c.rotate(angulo)
    c.scale(K, K)
    c.setLineWidth(0)
    for i in range(3):
        x0 = -27 + i * 18
        p = c.beginPath()
        p.moveTo(x0, 0); p.lineTo(x0 + 9, 0); p.lineTo(x0 + 9, -56); p.lineTo(x0, -48); p.close()
        c.setFillColor(HexColor("#cccccc")); c.drawPath(p, fill=1, stroke=0)
        p = c.beginPath()
        p.moveTo(x0 + 9, 0); p.lineTo(x0 + 18, 0); p.lineTo(x0 + 18, -48); p.lineTo(x0 + 9, -56); p.close()
        c.setFillColor(HexColor("#8f8f8f")); c.drawPath(p, fill=1, stroke=0)
    c.restoreState()


def _marco(c):
    c.setFillColor(HexColor("#e6e6e6"))
    c.rect(X(33), Y(638), 797 * K, 598 * K, fill=1, stroke=0)
    c.setStrokeColor(black); c.setLineWidth(1.3); c.setFillColor(white)
    c.rect(X(66), Y(600), 734 * K, 525 * K, fill=1, stroke=1)
    c.setLineWidth(0.8); c.setFillColor(HexColor("#8f8f8f"))
    c.rect(X(75), Y(591), 716 * K, 507 * K, fill=1, stroke=1)
    c.setFillColor(white)
    c.rect(X(83), Y(583), 700 * K, 491 * K, fill=1, stroke=1)
    _ornamento(c, 436, 40, 0)       # arriba
    _ornamento(c, 436, 638, 180)    # abajo
    _ornamento(c, 33, 340, 90)      # izquierda
    _ornamento(c, 830, 340, -90)    # derecha


def generar_pdf(*, nombre, rut, curso, horas, fecha_inicio, fecha_termino,
                asistencia, fecha_emision, folio, hash_seguridad, url_verificacion):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(W, H))
    c.setTitle(f"Certificado {folio}")
    _marco(c)
    cx = X(440)

    # Logo
    logo = ImageReader(str(IMG / "logo_diploma.png"))
    lw, lh = logo.getSize()
    ancho = 150 * K
    c.drawImage(logo, X(142), Y(152) - ancho * lh / lw, ancho, ancho * lh / lw, mask="auto")

    # Destinatario
    c.setFillColor(black)
    c.setFont("Times-Italic", 11)
    c.drawCentredString(cx, Y(230), "Otorga a")
    tam = 20
    while stringWidth(nombre.upper(), "Times-Bold", tam) > 640 * K and tam > 11:
        tam -= 1
    c.setFont("Times-Bold", tam)
    c.drawCentredString(cx, Y(254), nombre.upper())
    c.setFont("Helvetica", 12)
    c.drawCentredString(cx, Y(277), f"RUT: {rut}")

    # Texto principal (justificado)
    estilo = ParagraphStyle("cuerpo", fontName="Times-Roman", fontSize=12, leading=17.5,
                            alignment=TA_JUSTIFY)
    texto = (f"El presente certificado por su participación en el curso, "
             f"“<b>{escape(curso.upper())}</b>” con una duración de {horas} horas cronológicas, "
             f"realizado {rango_fechas(fecha_inicio, fecha_termino)}, en la ciudad de Antofagasta, "
             f"cumpliendo un {asistencia}% de asistencia.")
    Frame(X(120), Y(440), 640 * K, 125 * K, leftPadding=0, rightPadding=0,
          topPadding=0, bottomPadding=0, showBoundary=0).addFromList([Paragraph(texto, estilo)], c)

    # Firma
    c.setStrokeColor(black); c.setLineWidth(2.4)
    c.line(X(538), Y(432), X(710), Y(432))
    c.setFont("Times-Bold", 10)
    c.drawCentredString(X(624), Y(447), "Leónidas Salvatierra Narváez")
    c.drawCentredString(X(624), Y(461), "Director ejecutivo")

    # Fecha de emisión y folios
    c.setFont("Times-Bold", 10.5)
    c.drawString(X(160), Y(534), f"Antofagasta {fecha_larga(fecha_emision)}")
    c.setFont("Helvetica", 7); c.setFillColor(HexColor("#555555"))
    c.drawString(X(160), Y(551), f"Folio interno: {folio}")
    c.drawString(X(160), Y(562), f"Folio de verificación: {hash_seguridad}")

    # QR de verificación
    img = io.BytesIO()
    qrcode.make(url_verificacion, border=1).save(img)
    img.seek(0)
    c.drawImage(ImageReader(img), X(692), Y(568), 68 * K, 68 * K)
    c.setFont("Helvetica", 6.5)
    c.drawCentredString(X(726), Y(576), "Verifique este certificado")

    c.showPage()
    c.save()
    return buf.getvalue()