from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from config import Config
import os

db = SQLAlchemy()
bcrypt = Bcrypt()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'info'

# Rate limiter — keyed by IP address
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],              # No global limit; limits applied per-route
    storage_uri="memory://",        # Fine for single-instance; use Redis for multi-worker
)

def create_app(config_class=Config):
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.config.from_object(config_class)

    IS_PRODUCTION = bool(os.environ.get('DATABASE_URI'))

    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)

    # ── Security Headers (Flask-Talisman) ──────────────────────────────────────
    # Enforces HTTPS, sets CSP, HSTS, X-Frame-Options, etc.
    if IS_PRODUCTION:
        from flask_talisman import Talisman
        Talisman(
            app,
            force_https=True,
            strict_transport_security=True,
            strict_transport_security_max_age=31536000,   # 1 year HSTS
            strict_transport_security_include_subdomains=True,
            frame_options='SAMEORIGIN',       # Allow iframes only from same origin
            content_security_policy={
                'default-src': ["'self'"],
                'script-src': [
                    "'self'",
                    "'unsafe-inline'",        # Needed for inline JS in templates
                    'https://cdn.jsdelivr.net',
                    'https://www.instagram.com',
                    'https://www.facebook.com',
                    'https://connect.facebook.net',
                    'https://maps.googleapis.com',
                ],
                'style-src': [
                    "'self'",
                    "'unsafe-inline'",        # Needed for inline styles
                    'https://fonts.googleapis.com',
                    'https://cdn.jsdelivr.net',
                ],
                'font-src': [
                    "'self'",
                    'https://fonts.gstatic.com',
                    'https://cdn.jsdelivr.net',
                ],
                'img-src': [
                    "'self'",
                    'data:',
                    'https://res.cloudinary.com',
                    'https://www.instagram.com',
                    'https://*.cdninstagram.com',
                    'https://www.facebook.com',
                ],
                'frame-src': [
                    "'self'",
                    'https://www.instagram.com',
                    'https://www.facebook.com',
                    'https://www.google.com',
                ],
                'connect-src': ["'self'"],
            },
            content_security_policy_nonce_in=['script-src'],
            referrer_policy='strict-origin-when-cross-origin',
        )
        app.logger.info('[Security] Flask-Talisman HTTPS enforcement enabled.')

    # ── Cloudinary init ────────────────────────────────────────────────────────
    if IS_PRODUCTION and app.config.get('CLOUDINARY_CLOUD_NAME'):
        import cloudinary
        cloudinary.config(
            cloud_name=app.config['CLOUDINARY_CLOUD_NAME'],
            api_key=app.config['CLOUDINARY_API_KEY'],
            api_secret=app.config['CLOUDINARY_API_SECRET'],
            secure=True,
        )
        app.logger.info('[Cloudinary] Configured for image storage.')

    from app.auth import auth as auth_bp
    app.register_blueprint(auth_bp)
    
    from app.routes import main as main_bp
    app.register_blueprint(main_bp)

    from app.developer import developer as developer_bp
    app.register_blueprint(developer_bp)

    # ── Global template context ──────────────────────────────────────────────────────────
    @app.context_processor
    def inject_globals():
        """Inject site-wide variables available in every template."""
        return dict(
            admin_whatsapp=app.config.get('ADMIN_WHATSAPP', ''),
        )

    # ── Jinja2 filter: resolve file references to URLs ─────────────────────────
    @app.template_filter('file_url')
    def file_url_filter(reference):
        """
        Convert a stored file reference to a URL.
        Usage in templates: {{ animal.image_file | file_url }}
          - If reference is a Cloudinary URL  → return as-is
          - If reference is a numeric string  → /file/<id>  (local dev)
          - If reference is a legacy filename → /static/img/<name>
          - If reference is None / empty      → ''
        """
        from app import storage as _storage
        if reference is None:
            return ''
        return _storage.get_file_url(str(reference))

    # ── Instagram Scraper ───────────────────────────────────────────────────────
    # Scraping is handled exclusively via local_scraper_server.py + admin_scraper.html.
    # The hosted server does NOT run Playwright or any scheduled scrape job.

    return app
