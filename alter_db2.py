from app import create_app, db

app = create_app()
with app.app_context():
    with db.engine.connect() as conn:
        try:
            conn.execute(db.text('ALTER TABLE donations ADD COLUMN payment_method VARCHAR(50);'))
            print("Successfully added payment_method to donations table.")
        except Exception as e:
            if 'duplicate column name' in str(e).lower():
                print("Column payment_method already exists in donations.")
            else:
                print(f"Error donations: {e}")
                
        try:
            conn.execute(db.text('ALTER TABLE animals ADD COLUMN sponsorship_payment_status VARCHAR(50);'))
            conn.execute(db.text('ALTER TABLE animals ADD COLUMN sponsorship_payment_method VARCHAR(50);'))
            conn.execute(db.text('ALTER TABLE animals ADD COLUMN sponsorship_payment_reference VARCHAR(100);'))
            print("Successfully added sponsorship payment fields to animals table.")
        except Exception as e:
            if 'duplicate column name' in str(e).lower():
                print("Sponsorship payment columns already exist in animals.")
            else:
                print(f"Error animals: {e}")
                
        conn.commit()
