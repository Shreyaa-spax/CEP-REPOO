from app import create_app, db
from sqlalchemy import text, inspect

app = create_app()
with app.app_context():
    db.create_all()
    insp = inspect(db.engine)

    # Add batch_id column if missing
    cols = [c['name'] for c in insp.get_columns('blank_qr_codes')]
    if 'batch_id' not in cols:
        db.session.execute(text('ALTER TABLE blank_qr_codes ADD COLUMN batch_id INTEGER REFERENCES qr_batches(id)'))
        db.session.commit()
        print('batch_id column added to blank_qr_codes')
    else:
        print('batch_id already present')

    tables = insp.get_table_names()
    print('Tables:', tables)
    print('blank_qr_codes:', [c['name'] for c in insp.get_columns('blank_qr_codes')])
    print('qr_batches:', [c['name'] for c in insp.get_columns('qr_batches')])
