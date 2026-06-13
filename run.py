import os
import time

from sqlalchemy import inspect, text

from app import create_app, db
from app.models import Admin, Animal, Campaign, Donation, Expense, Sponsor

app = create_app()


@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'Admin': Admin,
        'Campaign': Campaign,
        'Donation': Donation,
        'Expense': Expense,
        'Animal': Animal,
        'Sponsor': Sponsor,
    }


def sql_literal(value):
    """Render a simple Python value as a SQL literal for ALTER TABLE defaults."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    escaped = str(value).replace("'", "''")
    return f"'{escaped}'"


def column_definition_sql(column, engine):
    """Build a conservative column definition for SQLite/Postgres ALTER TABLE usage."""
    pieces = [column.name, column.type.compile(dialect=engine.dialect)]

    default_clause = None
    if column.default is not None and getattr(column.default, "is_scalar", False):
        default_clause = sql_literal(column.default.arg)

    if not column.nullable:
        if default_clause is not None:
            pieces.extend(["NOT NULL", f"DEFAULT {default_clause}"])
        else:
            # Avoid failing startup on legacy DBs when a NOT NULL column has no scalar default.
            pieces.append("NULL")
    elif default_clause is not None:
        pieces.append(f"DEFAULT {default_clause}")

    return " ".join(pieces)


def iter_known_metadatas():
    """Yield bind key + metadata pairs from Flask-SQLAlchemy."""
    metadatas = getattr(db, 'metadatas', None)
    if metadatas:
        for bind_key, metadata in metadatas.items():
            yield bind_key, metadata
    else:
        yield None, db.metadata


def ensure_schema_sync():
    """
    Create missing databases/tables and backfill missing columns for legacy schemas.
    This keeps local SQLite databases usable even as models evolve.
    """
    db.create_all()
    repairs = []

    for bind_key, metadata in iter_known_metadatas():
        engine = db.engines[bind_key]
        inspector = inspect(engine)
        existing_tables = set(inspector.get_table_names())

        for table in metadata.sorted_tables:
            if table.name not in existing_tables:
                # create_all above should already handle this, but keep the check defensive.
                table.create(bind=engine, checkfirst=True)
                repairs.append(f"created table {table.name} on bind {bind_key or 'default'}")
                continue

            existing_columns = {column['name'] for column in inspector.get_columns(table.name)}
            missing_columns = [column for column in table.columns if column.name not in existing_columns]

            for column in missing_columns:
                definition = column_definition_sql(column, engine)
                statement = text(f"ALTER TABLE {table.name} ADD COLUMN {definition}")
                with engine.begin() as connection:
                    connection.execute(statement)
                repairs.append(f"added column {table.name}.{column.name} on bind {bind_key or 'default'}")

    if repairs:
        print("Applied schema repairs:")
        for repair in repairs:
            print(f" - {repair}")
    else:
        print("Database schema is up to date.")


with app.app_context():
    print("Checking database health...")
    try:
        db.session.execute(text("SELECT 1"))
        print("Database connection is healthy.")
    except Exception as error:
        print("Database health check failed or database does not exist.")
        print(f"Error: {error}")
        print("Attempting to create and initialize database...")
        db.session.rollback()
        time.sleep(1)

    try:
        ensure_schema_sync()
        print("Database tables verified/created successfully.")

        from app import bcrypt

        if not Admin.query.first():
            print("No admin user found in database. Attempting to create default admin...")

            admin_email = os.environ.get('ADMIN_EMAIL')
            admin_pw = os.environ.get('ADMIN_PASSWORD')

            if admin_email and admin_pw:
                hashed_pw = bcrypt.generate_password_hash(admin_pw).decode('utf-8')
                default_admin = Admin(
                    username="Master Admin",
                    email=admin_email,
                    password=hashed_pw,
                )
                db.session.add(default_admin)
                db.session.commit()
                print(f"Default admin created successfully: {admin_email}")
            else:
                print("Could not create default admin: ADMIN_EMAIL or ADMIN_PASSWORD not set in .env")

    except Exception as create_error:
        print(f"Failed to create database tables: {create_error}")


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    is_dev = os.environ.get('FLASK_ENV', 'production') == 'development'
    # Disable the watchdog reloader by default in development because
    # imports used during payment verification (for example Playwright/PDF
    # generation) can trigger mid-request restarts on Windows/ngrok.
    use_reloader = os.environ.get('FLASK_USE_RELOADER', 'false').lower() in ('true', '1', 't', 'yes', 'y')
    app.run(debug=is_dev, use_reloader=use_reloader, port=port)
