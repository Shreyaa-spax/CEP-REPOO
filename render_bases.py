import os
import io
import base64
from pathlib import Path
from flask import Flask, render_template

# Force generic template data to render clean base certificates
app = Flask(__name__, template_folder='templates', static_folder='static')


def image_data_uri(path):
    data = Path(path).read_bytes()
    encoded = base64.b64encode(data).decode('ascii')
    return f"data:image/png;base64,{encoded}"

def render_bases():
    from playwright.sync_api import sync_playwright
    
    templates = {
        'certificate_general_donation.html': 'certificate_general_base.pdf',
        'certificate_campaign_donation.html': 'certificate_campaign_base.pdf',
        'certificate_virtual_adoption.html': 'certificate_virtual_adoption_base.pdf',
        'certificate_trip_visit.html': 'certificate_trip_visit_base.pdf'
    }
    
    # Generic blank data so no text is generated in the dynamic spots
    context = {
        'donor_name': '',
        'amount': '',
        'donation_date': '',
        'certificate_id': '',
        'campaign_name': '',
        'sponsor_name': '',
        'animal_name': '',
        'start_date': '',
        'visitor_name': '',
        'visit_date': '',
        'booking': type('obj', (object,), {
            'contact_email': '',
            'preferred_date': type('obj', (object,), {'strftime': lambda x: ''})()
        }),
        'stamp_src': image_data_uri('static/img/stamp.png'),
        'director_sign_src': image_data_uri('static/img/director_sign.png'),
    }
    
    with app.app_context():
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            
            os.makedirs('app/static/certificates', exist_ok=True)
            
            for tmpl, out_name in templates.items():
                print(f"Rendering {tmpl}...")
                with app.test_request_context('/'):
                    html_string = render_template(tmpl, **context)
                
                page = browser.new_page()
                page.set_content(html_string, wait_until="networkidle")
                
                out_path = os.path.join('app/static/certificates', out_name)
                page.pdf(
                    path=out_path,
                    format="A4",
                    print_background=True,
                    margin={"top": "0", "right": "0", "bottom": "0", "left": "0"}
                )
                print(f"Saved {out_path}")
                
            browser.close()

if __name__ == '__main__':
    render_bases()
