import os
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, '.env'))

IS_PRODUCTION = bool(os.environ.get('DATABASE_URI'))  # True when cloud DB is set

class Config:
    # ── Core ──────────────────────────────────────────────────────────────────
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-only-change-in-production'

    # ── Database ───────────────────────────────────────────────────────────────
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URI') or \
        'sqlite:///' + os.path.join(basedir, 'database.db')
    
    # img.db bind is only used locally; in production, images go to Cloudinary
    if IS_PRODUCTION:
        SQLALCHEMY_BINDS = {}
    else:
        SQLALCHEMY_BINDS = {
            'images': 'sqlite:///' + os.path.join(basedir, 'img.db')
        }

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # SQLite (dev) must use NullPool — it does not support concurrent connections
    # and pool_size/max_overflow cause "database is locked" errors.
    # PostgreSQL (production) uses a proper connection pool.
    if IS_PRODUCTION:
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_pre_ping': True,
            'pool_recycle': 300,
            'pool_size': 5,
            'max_overflow': 10,
        }
    else:
        from sqlalchemy.pool import NullPool
        SQLALCHEMY_ENGINE_OPTIONS = {
            'poolclass': NullPool,
            'connect_args': {'timeout': 20},  # Wait up to 20s if DB is locked
        }

    # ── Files / Uploads ────────────────────────────────────────────────────────
    UPLOAD_FOLDER = os.path.join(basedir, 'uploads')
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB limit

    # ── App URL ────────────────────────────────────────────────────────────────
    BASE_URL = os.environ.get('BASE_URL', 'http://127.0.0.1:5000').rstrip('/')

    # ── Session & Cookie Security ──────────────────────────────────────────────
    SESSION_COOKIE_SECURE = IS_PRODUCTION       # Only send cookie over HTTPS
    SESSION_COOKIE_HTTPONLY = True              # JS cannot read session cookie
    SESSION_COOKIE_SAMESITE = 'Lax'            # CSRF protection
    REMEMBER_COOKIE_SECURE = IS_PRODUCTION
    REMEMBER_COOKIE_HTTPONLY = True
    PERMANENT_SESSION_LIFETIME = 3600 * 8      # 8-hour sessions

    # ── WTF CSRF ──────────────────────────────────────────────────────────────
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600                 # 1 hour CSRF token lifetime

    # ── Cloudinary (image/file storage in production) ─────────────────────────
    CLOUDINARY_CLOUD_NAME = os.environ.get('CLOUDINARY_CLOUD_NAME', '')
    CLOUDINARY_API_KEY = os.environ.get('CLOUDINARY_API_KEY', '')
    CLOUDINARY_API_SECRET = os.environ.get('CLOUDINARY_API_SECRET', '')

    # ── Financial config ───────────────────────────────────────────────────────
    ACCOUNT_NAME = os.environ.get('ACCOUNT_NAME', 'SSO NGO')
    ACCOUNT_NO = os.environ.get('ACCOUNT_NO', '123456789')
    IFSC_CODE = os.environ.get('IFSC_CODE', 'ABCD0123456')
    BANK_NAME = os.environ.get('BANK_NAME', 'Bank of Demo')
    UPI_ID = os.environ.get('UPI_ID', '')

    # ── Social Media ───────────────────────────────────────────────────────────
    FACEBOOK_PAGE_URL = os.environ.get('FACEBOOK_PAGE_URL', '#')
    FACEBOOK_APP_ID = os.environ.get('FACEBOOK_APP_ID', '')
    INSTAGRAM_URL = os.environ.get('INSTAGRAM_URL', '#')
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', os.environ.get('MAIL_USERNAME', '#'))
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
    INSTAGRAM_POSTS = os.environ.get('INSTAGRAM_POSTS', '')
    GOOGLE_FORM_URL = os.environ.get('GFORM_LINK') or os.environ.get('GOOGLE_FORM_URL', '')
    PUBLIC_CONTACT_EMAIL = os.environ.get('PUBLIC_CONTACT_EMAIL', os.environ.get('ADMIN_EMAIL', os.environ.get('MAIL_USERNAME', '')))
    PUBLIC_CONTACT_PHONE = os.environ.get('PUBLIC_CONTACT_PHONE', '')

    # ── WhatsApp Contact ──────────────────────────────────────────────────────────
    ADMIN_WHATSAPP = os.environ.get('ADMIN_WHATSAPP', '')

    # Per-page pre-filled WhatsApp messages
    USER_LANDING_WHATSAPP_MSG        = os.environ.get('USER_LANDING_WHATSAPP_MSG', 'Hello! I would like to know more about SSO NGO.')
    USER_CAMPAIGNS_WHATSAPP_MSG      = os.environ.get('USER_CAMPAIGNS_WHATSAPP_MSG', 'Hello! I saw your active campaigns and would like to contribute or learn more.')
    USER_ADOPTION_WHATSAPP_MSG       = os.environ.get('USER_ADOPTION_WHATSAPP_MSG', 'Hello! I am interested in virtually adopting an animal from SSO NGO.')
    USER_SPONSOR_WHATSAPP_MSG        = os.environ.get('USER_SPONSOR_WHATSAPP_MSG', 'Hello! I would like to sponsor an animal at SSO NGO and need more details.')
    USER_ANIMALS_WHATSAPP_MSG        = os.environ.get('USER_ANIMALS_WHATSAPP_MSG', 'Hello! I was browsing your animal catalog and have some questions.')
    USER_TOP_DONORS_WHATSAPP_MSG     = os.environ.get('USER_TOP_DONORS_WHATSAPP_MSG', 'Hello! I saw the top donors page and I want to make a significant donation to SSO NGO.')
    USER_HOW_WE_WORK_WHATSAPP_MSG   = os.environ.get('USER_HOW_WE_WORK_WHATSAPP_MSG', 'Hello! I read about your process and would love to learn more about how SSO NGO operates.')
    USER_MATERIAL_DONATIONS_WHATSAPP_MSG = os.environ.get('USER_MATERIAL_DONATIONS_WHATSAPP_MSG', 'Hello! I would like to donate supplies or materials to SSO NGO.')
    USER_SCHEDULE_TRIP_WHATSAPP_MSG  = os.environ.get('USER_SCHEDULE_TRIP_WHATSAPP_MSG', 'Hello! I am interested in scheduling a visit or trip to SSO NGO.')
    USER_DONATE_WHATSAPP_MSG         = os.environ.get('USER_DONATE_WHATSAPP_MSG', 'Hello! I would like to make a donation to SSO NGO and need assistance.')
    USER_CONTACT_WHATSAPP_MSG        = os.environ.get('USER_CONTACT_WHATSAPP_MSG', 'Hello! I reached out via your contact page and would like to connect with SSO NGO.')
    USER_PHYSICAL_ADOPTION_WHATSAPP_MSG = os.environ.get('USER_PHYSICAL_ADOPTION_WHATSAPP_MSG', 'Hello! I am interested in physically adopting an animal from SSO NGO.')
    USER_EVENTS_WHATSAPP_MSG         = os.environ.get('USER_EVENTS_WHATSAPP_MSG', 'Hello! I saw your events page and would like to know more or attend an event.')
    USER_EVENTS_SOCIAL_WHATSAPP_MSG  = os.environ.get('USER_EVENTS_SOCIAL_WHATSAPP_MSG', 'Hello! I saw your social feed and would like to connect with SSO NGO.')
    USER_STORIES_WHATSAPP_MSG        = os.environ.get('USER_STORIES_WHATSAPP_MSG', 'Hello! I read some of your stories and would love to get more involved with SSO NGO.')
    USER_ANIMAL_PROFILE_WHATSAPP_MSG = os.environ.get('USER_ANIMAL_PROFILE_WHATSAPP_MSG', 'Hello! I saw an animal profile on your website and would like to know more.')
    USER_QR_REGISTER_WHATSAPP_MSG    = os.environ.get('USER_QR_REGISTER_WHATSAPP_MSG', 'Hello! I scanned a QR code for an animal and would like to know more about them.')
