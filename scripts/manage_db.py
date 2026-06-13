import sys
import os
import random
from datetime import datetime, timedelta

# Add parent dir to sys.path so we can import 'app' module
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app, db, bcrypt
from app.models import Admin, Animal

def create_admin(app, force=False):
    with app.app_context():
        if force:
            # If force reset, drop and recreate tables first
            print("Dropping all existing tables...")
            db.drop_all()
            print("Creating fresh tables...")
            db.create_all()
        else:
            db.create_all()
            
        admin_username = app.config.get('ADMIN_USERNAME', 'admin')
        admin_email = os.environ.get('ADMIN_EMAIL')
        admin_password = os.environ.get('ADMIN_PASSWORD')

        if not Admin.query.filter_by(username=admin_username).first():
            if not admin_email or not admin_password:
                print("Admin user not created. Set ADMIN_EMAIL and ADMIN_PASSWORD in .env first.")
                return

            hashed_password = bcrypt.generate_password_hash(admin_password).decode('utf-8')
            admin = Admin(username=admin_username, email=admin_email, password=hashed_password)
            db.session.add(admin)
            db.session.commit()
            print(f"Admin user created from environment for username '{admin_username}'.")
        else:
            print("Admin user already exists.")

def seed_animals(app, count=150):
    animal_names = [
        "Buddy", "Sheru", "Moti", "Bruno", "Luna", "Simba", "Rocky",
        "Chintu", "Rani", "Tommy", "Coco", "Max", "Bella", "Tiger",
        "Kalu", "Golu", "Sweety", "Zorro", "Shadow", "Leo"
    ]
    descriptions = [
        "Rescued from roadside accident.",
        "Found abandoned near highway.",
        "Recovered from malnutrition.",
        "Injured during monsoon flooding.",
        "Rescued from construction site.",
        "Found near market area.",
        "Saved during sterilization drive."
    ]
    medical_histories = [
        "Vaccinated and sterilized.",
        "Undergoing treatment for skin infection.",
        "Recovered from leg fracture.",
        "Dewormed and vaccinated.",
        "Sterilized, needs monthly checkups.",
        "Minor surgery completed."
    ]
    locations = [
        "Nagpur - Ward 1", "Nagpur - Sitabuldi", "Nagpur - Dharampeth",
        "Nagpur - Mankapur", "Nagpur - Sadar"
    ]
    
    with app.app_context():
        # Make sure tables exist first
        db.create_all()
        print(f"Generating {count} fake animals...")
        
        for i in range(count):
            name = random.choice(animal_names) + f"_{i}"
            new_animal = Animal(
                name=name,
                description=random.choice(descriptions),
                medical_history=random.choice(medical_histories),
                monthly_cost=random.randint(800, 2500),
                image_file=None,
                location_found=random.choice(locations),
                is_available_for_adoption=False,
                is_sponsored=False,
                sponsorship_start_date=None,
                sponsorship_end_date=None,
                date_added=datetime.now() - timedelta(days=random.randint(0, 365)),
                sponsor_id=None
            )
            db.session.add(new_animal)
            
        db.session.commit()
        print(f"Successfully inserted {count} animals into the database.")

if __name__ == '__main__':
    app = create_app()
    
    if len(sys.argv) < 2:
        print("Usage: python scripts/manage_db.py [command]")
        print("Commands:")
        print("  init          - Initialize DB & create tables and Master Admin if they do not exist")
        print("  reset         - DROP all tables, recreate them, and generate Master Admin")
        print("  seed_animals  - Populate DB with 150 random test animals")
        sys.exit(1)
        
    command = sys.argv[1].lower()
    
    if command == "init":
        create_admin(app, force=False)
    elif command == "reset":
        create_admin(app, force=True)
    elif command == "seed_animals":
        seed_animals(app)
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)
