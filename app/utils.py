import base64
import io
import os
from decimal import Decimal
from pathlib import Path
from flask import current_app, render_template
from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.lib.colors import HexColor


def draw_fitted_centred_string(canvas_obj, center_x, y, text, font_name, font_size, color, max_width, min_font_size=16):
    size = font_size
    safe_text = str(text or "")
    while size > min_font_size and pdfmetrics.stringWidth(safe_text, font_name, size) > max_width:
        size -= 1
    canvas_obj.setFont(font_name, size)
    canvas_obj.setFillColor(color)
    canvas_obj.drawCentredString(center_x, y, safe_text)
    return size


def number_to_indian_words(number):
    ones = [
        "",
        "One",
        "Two",
        "Three",
        "Four",
        "Five",
        "Six",
        "Seven",
        "Eight",
        "Nine",
        "Ten",
        "Eleven",
        "Twelve",
        "Thirteen",
        "Fourteen",
        "Fifteen",
        "Sixteen",
        "Seventeen",
        "Eighteen",
        "Nineteen",
    ]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def two_digits(n):
        if n < 20:
            return ones[n]
        return (tens[n // 10] + (" " + ones[n % 10] if n % 10 else "")).strip()

    def three_digits(n):
        parts = []
        if n >= 100:
            parts.append(f"{ones[n // 100]} Hundred")
            n %= 100
        if n:
            parts.append(two_digits(n))
        return " ".join(parts).strip()

    if number == 0:
        return "Zero Rupees"

    parts = []
    crore = number // 10000000
    number %= 10000000
    lakh = number // 100000
    number %= 100000
    thousand = number // 1000
    number %= 1000

    if crore:
        parts.append(f"{two_digits(crore)} Crore")
    if lakh:
        parts.append(f"{two_digits(lakh)} Lakh")
    if thousand:
        parts.append(f"{two_digits(thousand)} Thousand")
    if number:
        parts.append(three_digits(number))

    return f"{' '.join(parts).strip()} Rupees"


def image_to_data_uri(image_path):
    path = Path(image_path)
    if not path.exists():
        return ""

    mime_type = "image/png"
    if path.suffix.lower() in {".jpg", ".jpeg"}:
        mime_type = "image/jpeg"
    elif path.suffix.lower() == ".webp":
        mime_type = "image/webp"

    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def generate_certificate_pdf(cert_type, context):
    """
    Generate certificate PDF natively using Playwright to render the HTML template
    with the actual context data, ensuring perfect layout and CSS support.
    """
    try:
        from playwright.sync_api import sync_playwright
        from flask import render_template
        
        # Map cert_type to the HTML template filename
        template_map = {
            'certificate_general': 'certificate_general_donation.html',
            'certificate_campaign': 'certificate_campaign_donation.html',
            'certificate_virtual_adoption': 'certificate_virtual_adoption.html',
            'certificate_trip_visit': 'certificate_trip_visit.html'
        }
        
        template_name = template_map.get(cert_type)
        if not template_name:
            raise ValueError(f"Unknown cert_type: {cert_type}")
            
        # Provide signature images as base64 data URIs (works regardless of CWD)
        # Images are in static/img/ at the project root level
        _project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        context['stamp_src'] = image_to_data_uri(os.path.join(_project_root, "static", "img", "stamp.png"))
        context['director_sign_src'] = image_to_data_uri(os.path.join(_project_root, "static", "img", "director_sign.png"))
        
        # Handle some minor template variables mapping
        if cert_type == 'certificate_virtual_adoption':
            context['sponsorship_start_date'] = context.get('start_date', '')
        elif cert_type == 'certificate_trip_visit':
            context['school_name'] = context.get('visitor_name', '')
            
        html_string = render_template(template_name, **context)
        
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage"
                ]
            )

            page = browser.new_page()
            page.set_content(html_string, wait_until="networkidle")
            pdf_bytes = page.pdf(
                format="A4",
                print_background=True,
                margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}
            )
            browser.close()
            
        return pdf_bytes

    except Exception as e:
        print("Exception during PDF generation:", str(e))
        return None


def generate_receipt_pdf(context):
    """
    Generate a standalone payment receipt PDF from the HTML receipt template.
    context keys: receipt_type, receipt_id, name, email, amount, target, method, reference, date
    Returns PDF bytes or None on error.
    """
    try:
        from playwright.sync_api import sync_playwright

        raw_amount = str(context.get("amount", "0")).replace(",", "").strip()
        amount_value = Decimal(raw_amount)
        amount_whole = int(amount_value.quantize(Decimal("1")))

        receipt_type = context.get("receipt_type", "Donation")
        animal_name = str(context.get("animal_name", "") or "").strip()
        animal_id = context.get("animal_id")
        contact_email = current_app.config.get("PUBLIC_CONTACT_EMAIL", "")
        contact_phone = current_app.config.get("PUBLIC_CONTACT_PHONE", "")
        template_context = {
            "receipt_id": context.get("receipt_id", "N/A"),
            "date": context.get("date", "N/A"),
            "name": context.get("name", "N/A"),
            "target": context.get("target", "N/A"),
            "method": context.get("method", "N/A"),
            "reference": context.get("reference", "N/A"),
            "tax_reference": context.get("tax_reference", "80G / 12A Certified"),
            "amount_display": f"Rs. {context.get('amount', '0.00')}",
            "amount_in_words": number_to_indian_words(amount_whole),
            "receipt_title": "Donation Receipt",
            "detail_label": "Donation Detail",
            "declaration_word": "donation",
            "animal_label": None,
            "animal_value": None,
            "contact_email": contact_email,
            "contact_phone": contact_phone,
            "signature_src": image_to_data_uri(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "img", "director_sign.png")),
        }

        if receipt_type == "Virtual Adoption":
            if animal_name and animal_id is not None:
                animal_value = f"{animal_name} #{animal_id}"
            elif animal_name:
                animal_value = animal_name
            else:
                animal_value = context.get("target", "N/A")

            template_context.update({
                "receipt_title": "Virtual Animal Adoption Receipt",
                "detail_label": "Virtual Adoption Package",
                "declaration_word": "virtual adoption payment",
                "animal_label": "Animal Name / ID",
                "animal_value": animal_value,
            })

        html_string = render_template("sso_receipt.html", **template_context)

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage"
                ]
            )
            page = browser.new_page()
            page.set_content(html_string, wait_until="networkidle")
            pdf_bytes = page.pdf(
                format="A4",
                print_background=True,
                margin={"top": "0.25in", "right": "0.25in", "bottom": "0.25in", "left": "0.25in"},
            )
            browser.close()

        return pdf_bytes
    except Exception as e:
        print("Exception during receipt PDF generation:", str(e))
        return None
