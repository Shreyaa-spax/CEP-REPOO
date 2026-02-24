import sqlite3
import os
from config import basedir

def upgrade_database():
    db_path = os.path.join(basedir, 'database.db')
    
    print(f"Connecting to database: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Add Animal new columns
        print("Adding 'location_found' to 'animals'...")
        cursor.execute("ALTER TABLE animals ADD COLUMN location_found VARCHAR(200)")
    except sqlite3.OperationalError as e:
        print(f"Skipping format: {e}")

    try:
        print("Adding 'sponsorship_start_date' to 'animals'...")
        cursor.execute("ALTER TABLE animals ADD COLUMN sponsorship_start_date DATE")
    except sqlite3.OperationalError as e:
        print(f"Skipping format: {e}")

    try:
        print("Adding 'sponsorship_end_date' to 'animals'...")
        cursor.execute("ALTER TABLE animals ADD COLUMN sponsorship_end_date DATE")
    except sqlite3.OperationalError as e:
        print(f"Skipping format: {e}")

    # Create new tables for properties added
    from app import create_app, db
    app = create_app()
    with app.app_context():
        print("Creating new tables (donors, animal_expenses)...")
        db.create_all() # This creates tables that don't exist yet
        
    conn.commit()
    conn.close()
    print("Database upgrade to V2 successful!")

if __name__ == "__main__":
    upgrade_database()
