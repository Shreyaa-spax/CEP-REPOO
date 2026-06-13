import os
import smtplib
from email.message import EmailMessage


def get_smtp_config():
    """Retrieve SMTP configuration from environment variables."""
    server = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    port = int(os.environ.get('MAIL_PORT', 587))
    use_tls = os.environ.get('MAIL_USE_TLS', 'True').lower() in ('true', '1', 't', 'yes', 'y')
    username = os.environ.get('MAIL_USERNAME')
    password = os.environ.get('MAIL_PASSWORD')
    default_sender = os.environ.get('MAIL_DEFAULT_SENDER', username)
    return server, port, use_tls, username, password, default_sender


def send_email(to_email, subject, text_body, html_body=None, attachment_data=None, attachment_name=None, attachments=None):
    """Send an email with optional HTML and attachments."""
    server, port, use_tls, username, password, default_sender = get_smtp_config()

    if not username or not password:
        print("Warning: Email discarded. MAIL_USERNAME and/or MAIL_PASSWORD are not set in the .env file.")
        return False

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = default_sender

    if isinstance(to_email, list):
        msg['To'] = ", ".join(to_email)
    else:
        msg['To'] = to_email

    msg.set_content(text_body)

    if html_body:
        msg.add_alternative(html_body, subtype='html')

    if attachment_data and attachment_name:
        msg.add_attachment(attachment_data, maintype='application', subtype='pdf', filename=attachment_name)

    if attachments:
        for attachment in attachments:
            data = attachment.get('data')
            filename = attachment.get('name')
            maintype = attachment.get('maintype', 'application')
            subtype = attachment.get('subtype', 'pdf')
            if data and filename:
                msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)

    try:
        with smtplib.SMTP(server, port) as smtp:
            if use_tls:
                smtp.starttls()
            smtp.login(username, password)
            smtp.send_message(msg)

        # Keep console logs ASCII-only so Windows terminals do not turn
        # a successful SMTP send into a false failure.
        print(f"Email sent successfully to {to_email}")
        return True
    except Exception as e:
        print(f"Failed to send email to {to_email}. Error: {str(e)}")
        return False
