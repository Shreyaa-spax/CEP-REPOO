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
            c.setFont("Times-Roman", 36)
            c.setFillColor(HexColor('#2c1a04'))
            c.drawCentredString(center_x, 455, context.get('sponsor_name', ''))
            
            # Animal Name (replacing HTML <strong>{{ animal_name }}</strong>, we roughly position it)
            c.setFont("Times-Bold", 16)
            c.setFillColor(HexColor('#8a6020'))
            c.drawCentredString(center_x, 365, context.get('animal_name', ''))
            
            # Date
            c.setFont("Times-Italic", 12)
            c.setFillColor(HexColor('#8a6020'))
            c.drawCentredString(center_x, 234, f"Adopted on {context.get('start_date', '')}")
            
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
