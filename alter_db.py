from app import create_app, db

app = create_app()
with app.app_context():
    with db.engine.connect() as conn:
        try:
            conn.execute(db.text('ALTER TABLE donations ADD COLUMN is_anonymous BOOLEAN DEFAULT 0 NOT NULL;'))
            conn.commit()
            print("Successfully added is_anonymous to donations table.")
        except Exception as e:
            if 'duplicate column name' in str(e).lower():
                print("Column is_anonymous already exists.")
            else:
                print(f"Error: {e}")
