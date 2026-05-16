"""
developer.py — Developer-only super-admin portal
=================================================
Access flow:
  1. User must already be logged in as admin (Flask-Login @login_required)
  2. User then proves developer identity via a *separate* password stored
     exclusively in the environment (DEVELOPER_PASSWORD).  The password is
     NEVER embedded in any template or JS; all comparison happens here.
  3. On success, a server-side session flag ``dev_authenticated`` is set.
  4. Every dev route checks that flag via the ``dev_required`` decorator.

Route URLs are deliberately *not* listed in the sidebar to avoid enumeration
by casual users who can inspect page source.  The URL itself is the only
"discovery" vector, and it is not hyperlinked anywhere public.
"""

import os
import json
import re
from functools import wraps
from datetime import datetime, timedelta, timezone

from flask import (
    Blueprint, render_template, redirect, url_for,
    flash, request, session, jsonify, current_app
)
from flask_login import login_required, current_user
from flask_wtf.csrf import generate_csrf
from sqlalchemy import text, inspect as sa_inspect

from app import db, limiter

IST = timezone(timedelta(hours=5, minutes=30))

developer = Blueprint('developer', __name__, url_prefix='/dev')


# ── Helpers ────────────────────────────────────────────────────────────────────

def dev_required(f):
    """Decorator: admin login + developer session token required."""
    @wraps(f)
    @login_required
    def decorated(*args, **kwargs):
        if not session.get('dev_authenticated'):
            flash('Developer authentication required.', 'warning')
            return redirect(url_for('developer.dev_login'))
        return f(*args, **kwargs)
    return decorated


def _get_dev_password():
    """Return the developer password from the environment (never from config class)."""
    return os.environ.get('DEVELOPER_PASSWORD', '')

def _get_totp_secret():
    """Return the TOTP secret for 3FA from the environment. Empty string means TOTP is disabled."""
    return os.environ.get('DEVELOPER_TOTP_SECRET', '')


# ── Auth ───────────────────────────────────────────────────────────────────────

@developer.route('/login', methods=['GET', 'POST'])
@login_required
@limiter.limit("5 per minute; 20 per hour")
def dev_login():
    """Second/third-factor login page for the developer portal."""
    if session.get('dev_authenticated'):
        return redirect(url_for('developer.dev_portal'))

    error = None
    totp_required = bool(_get_totp_secret())
    totp_step = session.get('dev_password_verified', False)

    if request.method == 'POST':
        if not totp_step:
            # Step 1: Verify developer password
            entered = request.form.get('dev_password', '')
            correct = _get_dev_password()

            if not correct:
                error = 'Developer access is not configured on this server.'
            elif entered == correct:
                if totp_required:
                    # Password correct, move to TOTP step
                    session['dev_password_verified'] = True
                    return render_template('dev_login.html', title='Developer Login', error=None,
                                           csrf_token=generate_csrf(), totp_step=True, totp_required=True)
                else:
                    # No TOTP configured, grant access
                    session['dev_authenticated'] = True
                    session['dev_auth_time'] = datetime.now(IST).isoformat()
                    flash('Developer portal unlocked.', 'success')
                    return redirect(url_for('developer.dev_portal'))
            else:
                error = 'Incorrect developer password.'
        else:
            # Step 2: Verify TOTP code (3FA)
            totp_code = request.form.get('totp_code', '').strip()
            try:
                import pyotp
                totp = pyotp.TOTP(_get_totp_secret())
                if totp.verify(totp_code, valid_window=1):
                    session.pop('dev_password_verified', None)
                    session['dev_authenticated'] = True
                    session['dev_auth_time'] = datetime.now(IST).isoformat()
                    flash('Developer portal unlocked (3FA verified).', 'success')
                    return redirect(url_for('developer.dev_portal'))
                else:
                    error = 'Invalid TOTP code. Please try again.'
            except ImportError:
                # pyotp not installed — skip TOTP and allow access
                session.pop('dev_password_verified', None)
                session['dev_authenticated'] = True
                session['dev_auth_time'] = datetime.now(IST).isoformat()
                flash('Developer portal unlocked (TOTP library unavailable, skipped).', 'success')
                return redirect(url_for('developer.dev_portal'))

    return render_template('dev_login.html', title='Developer Login', error=error,
                           csrf_token=generate_csrf(), totp_step=totp_step,
                           totp_required=totp_required)


@developer.route('/logout')
@login_required
def dev_logout():
    session.pop('dev_authenticated', None)
    session.pop('dev_auth_time', None)
    flash('Developer session ended.', 'info')
    return redirect(url_for('main.dashboard'))


# ── Main portal ────────────────────────────────────────────────────────────────

@developer.route('/')
@dev_required
def dev_portal():
    """Main developer portal page."""
    # Gather all env vars that the app knows about (from .env + system)
    env_vars = _get_env_vars()
    # Gather all tables and their data
    tables = _get_all_tables()
    auth_time = session.get('dev_auth_time', 'unknown')
    return render_template(
        'dev_portal.html',
        title='Developer Portal',
        env_vars=env_vars,
        tables=tables,
        auth_time=auth_time,
        csrf_token=generate_csrf(),
    )


# ── ENV API ────────────────────────────────────────────────────────────────────

@developer.route('/api/env', methods=['GET'])
@dev_required
def api_env_get():
    """Return all env vars as JSON."""
    return jsonify({'vars': _get_env_vars()})


@developer.route('/api/env', methods=['POST'])
@dev_required
def api_env_save():
    """
    Save updated env vars to the .env file.
    Expects JSON body: { "vars": [{"key": "X", "value": "Y"}, ...] }
    """
    data = request.get_json(force=True, silent=True)
    if not data or 'vars' not in data:
        return jsonify({'ok': False, 'error': 'Invalid payload'}), 400

    new_vars = {item['key']: item['value'] for item in data['vars'] if item.get('key')}

    env_path = _find_env_file()
    if not env_path:
        return jsonify({'ok': False, 'error': '.env file not found'}), 500

    try:
        # Preserve original order; update existing keys; append new ones
        lines = []
        existing_keys = set()
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                stripped = line.rstrip('\r\n')
                if stripped.startswith('#') or stripped == '':
                    lines.append(stripped)
                    continue
                match = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)(\s*=.*)', stripped)
                if match:
                    key = match.group(1)
                    existing_keys.add(key)
                    if key in new_vars:
                        lines.append(f'{key}={new_vars[key]}')
                    else:
                        lines.append(stripped)
                else:
                    lines.append(stripped)

        # Append brand-new keys not originally in the file
        for key, val in new_vars.items():
            if key not in existing_keys:
                lines.append(f'{key}={val}')

        with open(env_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')

        # Reload into os.environ so the running process picks up changes
        for key, val in new_vars.items():
            os.environ[key] = val

        return jsonify({'ok': True, 'message': f'Saved {len(new_vars)} variables to .env'})
    except Exception as e:
        current_app.logger.error(f'[DevPortal] env save failed: {e}')
        return jsonify({'ok': False, 'error': str(e)}), 500


# ── DB API ─────────────────────────────────────────────────────────────────────

@developer.route('/api/db/tables', methods=['GET'])
@dev_required
def api_db_tables():
    """Return list of all table names."""
    inspector = sa_inspect(db.engine)
    tables = inspector.get_table_names()
    return jsonify({'tables': tables})


@developer.route('/api/db/table/<string:table_name>', methods=['GET'])
@dev_required
def api_db_table_get(table_name):
    """Return all rows from a table as JSON."""
    if not _table_exists(table_name):
        return jsonify({'ok': False, 'error': 'Table not found'}), 404
    try:
        result = db.session.execute(text(f'SELECT * FROM "{table_name}"'))
        columns = list(result.keys())
        rows = [list(row) for row in result.fetchall()]
        return jsonify({'ok': True, 'columns': columns, 'rows': rows})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@developer.route('/api/db/table/<string:table_name>/row', methods=['PUT'])
@dev_required
def api_db_row_update(table_name):
    """
    Update a single row.
    Body: { "pk_col": "id", "pk_val": 5, "updates": {"col": "newval", ...} }
    """
    if not _table_exists(table_name):
        return jsonify({'ok': False, 'error': 'Table not found'}), 404
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({'ok': False, 'error': 'Invalid payload'}), 400
    try:
        pk_col = data['pk_col']
        pk_val = data['pk_val']
        updates = data['updates']
        set_clause = ', '.join([f'"{k}" = :{k}' for k in updates])
        params = {**updates, '_pk': pk_val}
        db.session.execute(
            text(f'UPDATE "{table_name}" SET {set_clause} WHERE "{pk_col}" = :_pk'),
            params
        )
        db.session.commit()
        return jsonify({'ok': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500


@developer.route('/api/db/table/<string:table_name>/row', methods=['DELETE'])
@dev_required
def api_db_row_delete(table_name):
    """
    Delete a single row.
    Body: { "pk_col": "id", "pk_val": 5 }
    """
    if not _table_exists(table_name):
        return jsonify({'ok': False, 'error': 'Table not found'}), 404
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({'ok': False, 'error': 'Invalid payload'}), 400
    try:
        pk_col = data['pk_col']
        pk_val = data['pk_val']
        db.session.execute(
            text(f'DELETE FROM "{table_name}" WHERE "{pk_col}" = :pk'),
            {'pk': pk_val}
        )
        db.session.commit()
        return jsonify({'ok': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500


@developer.route('/api/db/table/<string:table_name>/row', methods=['POST'])
@dev_required
def api_db_row_insert(table_name):
    """
    Insert a new row.
    Body: { "row": {"col1": "val1", ...} }
    """
    if not _table_exists(table_name):
        return jsonify({'ok': False, 'error': 'Table not found'}), 404
    data = request.get_json(force=True, silent=True)
    if not data or 'row' not in data:
        return jsonify({'ok': False, 'error': 'Invalid payload'}), 400
    try:
        row = data['row']
        cols = ', '.join([f'"{k}"' for k in row])
        vals = ', '.join([f':{k}' for k in row])
        db.session.execute(
            text(f'INSERT INTO "{table_name}" ({cols}) VALUES ({vals})'),
            row
        )
        db.session.commit()
        return jsonify({'ok': True})
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500


# ── Internal helpers ───────────────────────────────────────────────────────────

def _find_env_file():
    """Return the path to the .env file, searching up from the Flask app root."""
    base = current_app.root_path  # e.g. /project/app  → go up one level
    candidate = os.path.join(os.path.dirname(base), '.env')
    if os.path.exists(candidate):
        return candidate
    # Fallback: same dir as app
    candidate2 = os.path.join(base, '.env')
    if os.path.exists(candidate2):
        return candidate2
    return None


def _get_env_vars():
    """
    Read .env file and return a list of dicts with key/value/is_secret.
    Sensitive keys are flagged but values are still shown (dev portal only).
    """
    env_path = _find_env_file()
    vars_list = []
    seen_keys = set()

    SENSITIVE = {'PASSWORD', 'SECRET', 'API_KEY', 'API_SECRET', 'TOKEN', 'PRIVATE'}

    if env_path and os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                stripped = line.rstrip('\r\n')
                if stripped.startswith('#') or stripped.strip() == '':
                    continue
                match = re.match(r'^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)', stripped)
                if match:
                    key = match.group(1)
                    val = match.group(2).strip()
                    seen_keys.add(key)
                    is_sensitive = any(s in key.upper() for s in SENSITIVE)
                    vars_list.append({'key': key, 'value': val, 'is_sensitive': is_sensitive})

    # Also include any env vars set in the process but NOT in .env file
    for key, val in os.environ.items():
        if key not in seen_keys and re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', key):
            is_sensitive = any(s in key.upper() for s in SENSITIVE)
            vars_list.append({'key': key, 'value': val, 'is_sensitive': is_sensitive, 'runtime_only': True})

    return vars_list


def _get_all_tables():
    """Return list of table names from the primary database."""
    try:
        inspector = sa_inspect(db.engine)
        return inspector.get_table_names()
    except Exception:
        return []


def _table_exists(name):
    """Check if a table name exists (prevents SQL injection via table name)."""
    return name in _get_all_tables()
