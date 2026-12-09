from io import BytesIO

from django.conf import settings
from django.core import signing
from django.http import Http404
from django.urls import reverse
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

TICKET_SALT = "registrations.ticket"
TICKET_MAX_AGE = 60 * 60 * 24 * 30


def ticket_download_url(registration):
    token = signing.dumps(registration.registration_id, salt=TICKET_SALT)
    path = reverse(
        "registrations:ticket_pdf",
        args=[registration.registration_id, token],
    )
    return f"{settings.SITE_URL.rstrip('/')}{path}"


def ticket_verification_url(registration):
    token = signing.dumps(registration.registration_id, salt=TICKET_SALT)
    path = reverse(
        "registrations:ticket_verification",
        args=[registration.registration_id, token],
    )
    return f"{settings.SITE_URL.rstrip('/')}{path}"


def verify_ticket_token(registration_id, token):
    try:
        signed_id = signing.loads(
            token, salt=TICKET_SALT, max_age=TICKET_MAX_AGE
        )
    except signing.BadSignature as error:
        raise Http404("Invalid or expired ticket link.") from error
    if signed_id != registration_id:
        raise Http404("Invalid or expired ticket link.")


def render_ticket_pdf(registration, url):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    pdf.setTitle(f"Event ticket - {registration.registration_id}")
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(54, 735, registration.event.name[:70])
    pdf.setFont("Helvetica", 12)
    pdf.drawString(54, 700, f"Attendee: {registration.participant_name[:90]}")
    pdf.drawString(
        54,
        678,
        f"Ticket: {registration.ticket_category.name[:70]}",
    )
    pdf.drawString(
        54,
        656,
        f"Date: {registration.event.event_date:%d %B %Y}",
    )
    pdf.drawString(
        54,
        634,
        f"Registration ID: {registration.registration_id}",
    )

    qr = QrCodeWidget(url)
    bounds = qr.getBounds()
    size = 150
    drawing = Drawing(
        size,
        size,
        transform=[
            size / (bounds[2] - bounds[0]),
            0,
            0,
            size / (bounds[3] - bounds[1]),
            0,
            0,
        ],
    )
    drawing.add(qr)
    renderPDF.draw(drawing, pdf, 54, 430)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(54, 410, "Scan to verify this ticket.")
    pdf.save()
    buffer.seek(0)
    return buffer
