from flask import Blueprint, render_template, url_for, flash, redirect, request
from flask_login import login_user, current_user, logout_user, login_required
from app import bcrypt, db, limiter
from datetime import datetime, timezone, timedelta
from app.models import Admin

IST = timezone(timedelta(hours=5, minutes=30))

auth = Blueprint('auth', __name__)

@auth.route("/login", methods=['GET', 'POST'])
@limiter.limit("10 per minute; 50 per hour")   # Brute-force protection
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard')) # 'main' blueprint to be created
        
    from app.forms import LoginForm
    form = LoginForm()
    if form.validate_on_submit():
        admin = Admin.query.filter_by(email=form.email.data).first()

        # Account lockout check
        if admin and admin.is_locked:
            remaining = int((admin.locked_until - datetime.now(IST)).total_seconds() // 60) + 1
            flash(f'Account is locked due to too many failed login attempts. Try again in {remaining} minute(s).', 'danger')
            return render_template('login.html', title='Login', form=form)

        if admin and bcrypt.check_password_hash(admin.password, form.password.data):
            admin.record_successful_login()
            db.session.commit()
            login_user(admin, remember=form.remember.data)
            next_page = request.args.get('next')
            flash('Login Successful.', 'success')
            return redirect(next_page) if next_page else redirect(url_for('main.dashboard'))
        else:
            if admin:
                admin.record_failed_login()
                db.session.commit()
                attempts_left = max(0, 5 - (admin.failed_login_attempts or 0))
                if admin.is_locked:
                    flash('Account locked for 15 minutes due to too many failed attempts.', 'danger')
                elif attempts_left <= 2:
                    flash(f'Login Unsuccessful. {attempts_left} attempt(s) remaining before lockout.', 'danger')
                else:
                    flash('Login Unsuccessful. Please check email and password.', 'danger')
            else:
                flash('Login Unsuccessful. Please check email and password.', 'danger')
            
    return render_template('login.html', title='Login', form=form)

@auth.route("/logout")
def logout():
    logout_user()
    return redirect(url_for('auth.login'))

@auth.route("/settings", methods=['GET', 'POST'])
@login_required
def settings():
    from app.forms import UpdatePasswordForm
    form = UpdatePasswordForm()
    
    if form.validate_on_submit():
        if bcrypt.check_password_hash(current_user.password, form.old_password.data):
            hashed_password = bcrypt.generate_password_hash(form.new_password.data).decode('utf-8')
            current_user.password = hashed_password
            db.session.commit()
            flash('Your password has been updated securely!', 'success')
            return redirect(url_for('auth.settings'))
        else:
            flash('Incorrect current password. Please try again.', 'danger')
            
    return render_template('settings.html', title='Security Settings', form=form)

def send_reset_email(admin):
    from app.email_sender import send_email
    token = admin.get_reset_token()
    reset_url = url_for('auth.reset_token', token=token, _external=True)
    
    html_body = f'''
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; border: 1px solid #ddd; border-radius: 8px; overflow: hidden;">
        <div style="background-color: #0d6efd; padding: 20px; text-align: center;">
            <h2 style="color: white; margin: 0;">Password Reset Request</h2>
        </div>
        <div style="padding: 30px; background-color: #f9f9f9;">
            <p>Hello {admin.username},</p>
            <p>To reset your Master Admin password, please click the secure link below:</p>
            <div style="text-align: center; margin: 30px 0;">
                <a href="{reset_url}" style="background-color: #0d6efd; color: white; padding: 12px 25px; text-decoration: none; border-radius: 5px; font-weight: bold; display: inline-block;">Reset Password</a>
            </div>
            <p style="color: #666; font-size: 14px;">If you did not make this request, simply ignore this email and no changes will be made.</p>
        </div>
        <div style="background-color: #f1f1f1; padding: 15px; text-align: center; font-size: 12px; color: #888;">
            &copy; {datetime.now(IST).year} SSO NGO Administration System
        </div>
    </div>
    '''
    
    text_body = f'''To reset your password, visit the following link:
{reset_url}

If you did not make this request then simply ignore this email and no changes will be made.
'''
    send_email(admin.email, 'Password Reset Request', text_body, html_body)

@auth.route("/reset_password", methods=['GET', 'POST'])
@limiter.limit("5 per hour")   # Prevent email enumeration / spam
def reset_request():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    from app.forms import RequestResetForm
    form = RequestResetForm()
    if form.validate_on_submit():
        admin = Admin.query.filter_by(email=form.email.data).first()
        if admin:
            send_reset_email(admin)
        flash('An email has been sent with instructions to reset your password.', 'info')
        return redirect(url_for('auth.login'))
    return render_template('reset_request.html', title='Reset Password', form=form)

@auth.route("/reset_password/<token>", methods=['GET', 'POST'])
def reset_token(token):
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    admin = Admin.verify_reset_token(token)
    if admin is None:
        flash('That is an invalid or expired token', 'warning')
        return redirect(url_for('auth.reset_request'))
    from app.forms import ResetPasswordForm
    form = ResetPasswordForm()
    if form.validate_on_submit():
        hashed_password = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
        admin.password = hashed_password
        db.session.commit()
        flash('Your password has been updated! You are now able to log in', 'success')
        return redirect(url_for('auth.login'))
    return render_template('reset_token.html', title='Reset Password', form=form)
