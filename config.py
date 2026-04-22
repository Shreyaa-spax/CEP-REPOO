import os
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, '.env'))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'default-secret-key-for-dev'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URI') or \
        'sqlite:///' + os.path.join(basedir, 'database.db')
    SQLALCHEMY_BINDS = {
        'images': 'sqlite:///' + os.path.join(basedir, 'img.db')
    }
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.path.join(basedir, 'uploads')
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB limit for uploads (for video stories)
    BASE_URL = os.environ.get('BASE_URL', 'http://127.0.0.1:5000').rstrip('/')
    
    # Financial config
    ACCOUNT_NAME = os.environ.get('ACCOUNT_NAME', 'SSO NGO')
    ACCOUNT_NO = os.environ.get('ACCOUNT_NO', '123456789')
    IFSC_CODE = os.environ.get('IFSC_CODE', 'ABCD0123456')
    BANK_NAME = os.environ.get('BANK_NAME', 'Bank of Demo')
    UPI_ID = os.environ.get('UPI_ID', 'demo@upi')

    # Social Media config
    FACEBOOK_PAGE_URL = os.environ.get('FACEBOOK_PAGE_URL', '#')
    FACEBOOK_APP_ID = os.environ.get('FACEBOOK_APP_ID', '')
    INSTAGRAM_URL = os.environ.get('INSTAGRAM_URL', '#')
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', os.environ.get('MAIL_USERNAME', '#'))
    # Comma-separated list of Instagram post URLs for the feed cards
    INSTAGRAM_POSTS = os.environ.get('INSTAGRAM_POSTS', '')
    GOOGLE_FORM_URL = os.environ.get('GOOGLE_FORM_URL', '')
