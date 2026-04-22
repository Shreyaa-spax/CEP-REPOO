from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager
from config import Config
import os

db = SQLAlchemy()
bcrypt = Bcrypt()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'info'

def create_app(config_class=Config):
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.config.from_object(config_class)

    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)

    from app.auth import auth as auth_bp
    app.register_blueprint(auth_bp)
    
    from app.routes import main as main_bp
    app.register_blueprint(main_bp)

    # ── Daily Instagram Scraper (APScheduler) ──────────────────────────
    # Only start in the main process (not Werkzeug reloader child process)
    if not app.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        try:
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.interval import IntervalTrigger
            from app.scraper import run_instagram_scrape

            scheduler = BackgroundScheduler(daemon=True)
            scheduler.add_job(
                func=run_instagram_scrape,
                args=[app],
                trigger=IntervalTrigger(hours=24),
                id='instagram_daily_scrape',
                name='Daily Instagram Scrape',
                replace_existing=True,
                misfire_grace_time=3600,   # allow 1h late start
            )
            scheduler.start()
            app.logger.info('[Scheduler] Daily Instagram scrape job started (every 24h).')
            app.extensions['scheduler'] = scheduler
        except Exception as e:
            app.logger.warning(f'[Scheduler] Could not start: {e}')

    return app

