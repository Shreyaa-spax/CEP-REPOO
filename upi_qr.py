# upi_qr.py

import qrcode
from urllib.parse import quote


def generate_upi_link(upi_id: str, name: str, amount: float = None, currency: str = "INR", aid: str = None):
    base = f"upi://pay?pa={upi_id}&pn={quote(name)}"
    if amount is not None:
        base += f"&am={amount:.2f}&cu={currency}"
    if aid:
        base += f"&aid={aid}"
    return base


def generate_qr(upi_id: str, name: str, amount: float = None, currency: str = "INR",
                aid: str = None, filename: str = "upi_qr.png", size: int = 10):
    """
    Generate QR image file for given UPI details.
    """

    upi_link = generate_upi_link(upi_id, name, amount, currency, aid)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=size,
        border=4
    )

    qr.add_data(upi_link)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    img.save(filename)

    return upi_link

import io
import base64

def generate_qr_base64(upi_id: str, name: str, amount: float = None, currency: str = "INR", aid: str = None, size: int = 10):
    """
    Generate QR image file as a base64 string for embedding directly into HTML.
    """
    upi_link = generate_upi_link(upi_id, name, amount, currency, aid)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=size,
        border=4
    )

    qr.add_data(upi_link)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    
    # Save the image into a byte stream
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    
    # Encode as base64 string
    img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
    
    return upi_link, f"data:image/png;base64,{img_str}"