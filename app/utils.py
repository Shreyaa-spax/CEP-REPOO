import io
import os
from flask import render_template
from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor

# A4 dimensions are 595.27 x 841.89 points
# Landscape A4 length is 841.89, height is 595.27, wait, certificates are Portrait.
# Portrait A4 width is 595.27, height is 841.89


def draw_fitted_centred_string(canvas_obj, center_x, y, text, font_name, font_size, color, max_width, min_font_size=16):
    size = font_size
    safe_text = str(text or '')
    while size > min_font_size and pdfmetrics.stringWidth(safe_text, font_name, size) > max_width:
        size -= 1
    canvas_obj.setFont(font_name, size)
    canvas_obj.setFillColor(color)
    canvas_obj.drawCentredString(center_x, y, safe_text)
    return size

def generate_certificate_pdf(cert_type, context):
    """
    Overlays dynamic text onto a pre-rendered base PDF certificate.
    Returns the final PDF as a bytestring.
    """
    try:
        # Determine base PDF and template-specific coordinates mapping
        base_pdf_path = os.path.join('app', 'static', 'certificates', f'{cert_type}_base.pdf')
        if not os.path.exists(base_pdf_path):
            raise FileNotFoundError(f"Base PDF not found at {base_pdf_path}")
            
        # Draw the text overlay
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=A4)
        c.setFont("Times-Roman", 12) # Fallback
        
        # A4 portrait width is 595.27 points. Height is 841.89.
        w, h = A4
        
        center_x = w / 2.0
        
        # ──────────────────────────────────────────────────────────
        # GENERAL DONATION
        # ──────────────────────────────────────────────────────────
        if cert_type=='certificate_general':
            # Donor Name
            c.setFont("Times-Roman", 40)
            c.setFillColor(HexColor('#2c1a04'))
            c.drawCentredString(center_x, 430, context.get('donor_name', ''))
            
            # Amount
            c.setFont("Times-Roman", 24)
            c.setFillColor(HexColor('#2c1a04'))
            c.drawCentredString(center_x+5, 269, f"{context.get('amount', '')}")
            
            # Date
            c.setFont("Times-Italic", 12)
            c.setFillColor(HexColor('#8a6020'))
            c.drawCentredString(center_x, 205, f"Donated on {context.get('donation_date', '')}")
            
            # Certificate ID
            cert_id_num = context.get('certificate_id', '')
            # Certificate ID / Campaign Name
            c.setFont("Helvetica",6)
            c.setFillColor(HexColor('#b8914a'))
            c.drawCentredString(center_x-25, 72.5, f"{cert_id_num}")
        # ──────────────────────────────────────────────────────────
        # CAMPAIGN DONATION
        # ──────────────────────────────────────────────────────────
        if cert_type=='certificate_campaign':
            # Donor Name
            c.setFont("Times-Roman", 40)
            c.setFillColor(HexColor('#2c1a04'))
            c.drawCentredString(center_x, 490, context.get('donor_name', ''))
            
            # Campaign
            c.setFont("Times-Roman", 16)
            c.setFillColor(HexColor('#b8914a'))
            c.drawCentredString(center_x, 335, context.get('campaign_name', ''))

            # Amount
            c.setFont("Times-Roman", 16)
            c.setFillColor(HexColor('#2c1a04'))
            c.drawCentredString(center_x-54, 263, f"{context.get('amount', '')}")
            
            # Date
            c.setFont("Times-Italic", 9)
            c.setFillColor(HexColor('#2c1a04'))
            temp = context.get('donation_date', '')
            date,month,year = temp.split(' ')
            M = {"January": "Jan", "February": "Feb", "March": "Mar", "April": "Apr", "May": "May", "June": "Jun", "July": "Jul", "August": "Aug", "September": "Sep", "October": "Oct", "November": "Nov", "December": "Dec"}
            c.drawCentredString(center_x, 264, f"{M.get(month)} {date}, {year}")
            
            # Certificate ID / Campaign Name
            c.setFont("Helvetica", 8)
            c.setFillColor(HexColor('#b8914a'))
            bottom_text = f"CERT. NO. {context.get('certificate_id', '')}  -  "
            bottom_text += f"{str(context.get('campaign_name', '')).upper()}"
            c.drawCentredString(center_x, 50, bottom_text)

            c.setFont("Helvetica", 6)
            c.setFillColor(HexColor('#b8914a'))
            c.drawCentredString(center_x+242, 89, f"{context.get('certificate_id', '')}")
            
        # ──────────────────────────────────────────────────────────
        # VIRTUAL ADOPTION
        # ──────────────────────────────────────────────────────────
        elif cert_type == 'certificate_virtual_adoption':
            # Sponsor Name
            draw_fitted_centred_string(
                c,
                center_x,
                530,
                context.get('sponsor_name', ''),
                "Times-Roman",
                32,
                HexColor('#2c1a04'),
                340,
                min_font_size=24
            )
            
            # Animal Name inside the adoption card
            draw_fitted_centred_string(
                c,
                center_x,
                427,
                context.get('animal_name', ''),
                "Times-Bold",
                20,
                HexColor('#ffffff'),
                250,
                min_font_size=13
            )
            
            # Date inside the sponsorship ribbon
            draw_fitted_centred_string(
                c,
                center_x,
                290,
                f"Adopted on {context.get('start_date', '')}",
                "Times-Italic",
                13,
                HexColor('#8a6020'),
                240,
                min_font_size=10
            )
            
            # Certificate ID
            c.setFont("Helvetica", 8)
            c.setFillColor(HexColor('#b8914a'))
            c.drawCentredString(center_x, 50, f"CERT. NO. {context.get('certificate_id', '')}  -  VIRTUAL ADOPTION")
            
        # ──────────────────────────────────────────────────────────
        # TRIP VISIT
        # ──────────────────────────────────────────────────────────
        elif cert_type == 'certificate_trip_visit':
            # Visitor/School Name
            c.setFont("Times-Roman", 36)
            c.setFillColor(HexColor('#2c1a04'))
            c.drawCentredString(center_x+27.5, 460, context.get('visitor_name', ''))
            
            # Date
            c.setFont("Times-Italic", 12)
            c.setFillColor(HexColor('#8a6020'))
            c.drawCentredString(center_x+25, 335, f"{context.get('visit_date', '')}")
            
            # Certificate ID
            c.setFont("Helvetica", 5)
            c.setFillColor(HexColor('#b8914a'))
            c.drawCentredString(center_x+234, 63, f"{context.get('certificate_id', '')}")
            
        c.save()
        packet.seek(0)
        
        # Merge overlay with base PDF
        new_pdf = PdfReader(packet)
        existing_pdf = PdfReader(open(base_pdf_path, "rb"))
        output = PdfWriter()
        
        # Add the existing page and merge the new text over it
        page = existing_pdf.pages[0]
        page.merge_page(new_pdf.pages[0])
        output.add_page(page)
        
        # Write merged PDF to a buffer
        output_stream = io.BytesIO()
        output.write(output_stream)
        output_stream.seek(0)
        
        return output_stream.read()
        
    except Exception as e:
        print("Exception during PDF generation:", str(e))
        return None


def generate_receipt_pdf(context):
    """
    Generate a standalone payment receipt PDF (no base template needed).
    context keys: receipt_type, receipt_id, name, email, amount, target, method, reference, date
    Returns PDF bytes or None on error.
    """
    try:
        from reportlab.lib.units import mm
        from reportlab.lib.colors import HexColor, black, white
        
        packet = io.BytesIO()
        c = canvas.Canvas(packet, pagesize=A4)
        w, h = A4
        cx = w / 2.0

        # ── Background header band ──
        c.setFillColor(HexColor('#1a1a2e'))
        c.rect(0, h - 140, w, 140, fill=1, stroke=0)

        # ── Title ──
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 28)
        c.drawCentredString(cx, h - 55, "PAYMENT RECEIPT")
        c.setFont("Helvetica", 12)
        c.drawCentredString(cx, h - 80, "Save Speechless Organisation (SSO NGO)")
        c.setFont("Helvetica", 9)
        c.setFillColor(HexColor('#a0a0c0'))
        c.drawCentredString(cx, h - 100, f"Receipt No: {context.get('receipt_id', 'N/A')}")
        c.drawCentredString(cx, h - 115, f"Type: {context.get('receipt_type', 'Payment')}")

        # ── Content area ──
        y = h - 180
        c.setFillColor(black)

        def draw_row(label, value, y_pos, bold_value=False):
            c.setFont("Helvetica-Bold", 11)
            c.setFillColor(HexColor('#555555'))
            c.drawString(80, y_pos, label)
            font = "Helvetica-Bold" if bold_value else "Helvetica"
            c.setFont(font, 11)
            c.setFillColor(HexColor('#1a1a2e'))
            c.drawString(260, y_pos, str(value))
            return y_pos - 32

        # Divider line
        c.setStrokeColor(HexColor('#e0e0e0'))
        c.setLineWidth(1)
        c.line(60, y + 10, w - 60, y + 10)
        y -= 15

        y = draw_row("Date:", context.get('date', 'N/A'), y)
        y = draw_row("Name:", context.get('name', 'N/A'), y)
        y = draw_row("Email:", context.get('email', 'N/A'), y)
        y = draw_row("Amount (INR):", f"Rs. {context.get('amount', '0.00')}", y, bold_value=True)
        y = draw_row("Towards:", context.get('target', 'N/A'), y)
        y = draw_row("Payment Method:", context.get('method', 'N/A'), y)
        y = draw_row("Reference / Txn ID:", context.get('reference', 'N/A'), y)

        # Divider
        y -= 10
        c.setStrokeColor(HexColor('#e0e0e0'))
        c.line(60, y, w - 60, y)
        y -= 30

        # Status badge
        c.setFillColor(HexColor('#28a745'))
        c.setFont("Helvetica-Bold", 14)
        c.drawCentredString(cx, y, "STATUS: VERIFIED & APPROVED")
        y -= 50

        # Footer
        c.setFillColor(HexColor('#888888'))
        c.setFont("Helvetica", 8)
        c.drawCentredString(cx, 60, "This is a computer-generated receipt and does not require a physical signature.")
        c.drawCentredString(cx, 48, "Save Speechless Organisation | savespeechless.org | Thank you for your generosity!")

        c.save()
        packet.seek(0)
        return packet.read()
    except Exception as e:
        print("Exception during receipt PDF generation:", str(e))
        return None
