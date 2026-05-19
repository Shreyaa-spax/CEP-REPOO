import random
from datetime import datetime, timedelta, timezone
from app import create_app, db
from app.models import Campaign, Animal
import os
os.system("python C:\\Users\\bobat\\OneDrive\\Desktop\\CEP\\clear_db_data.py")
IST = timezone(timedelta(hours=5, minutes=30))

def generate_fake_data():
    app = create_app()
    with app.app_context():
        print("Adding 10 fake campaigns...")
        categories = ['Water', 'Food', 'Medicine', 'Shelter', 'Education']
        for i in range(1, 11):
            campaign = Campaign(
                title=f"Fake Campaign #{i}",
                description=f"This is a description for mock campaign {i}. ",
                category=random.choice(categories),
                target_amount=round(random.uniform(5000, 50000), 2),
                deadline=datetime.now(IST) + timedelta(days=random.randint(10, 60))
            )
            db.session.add(campaign)
        
        print("Adding 10 fake animals...")
        animal_types = ['Dog', 'Cat', 'Cow', 'Bird', 'Goat']
        for i in range(1, 11):
            animal_type = random.choice(animal_types)
            animal = Animal(
                name=f"Fake {animal_type} {i}",
                description=f"This is a lovely {animal_type} in need of care.",
                medical_history="Healthy, vaccinated.",
                monthly_cost=round(random.uniform(1000, 5000), 2),
                location_found=f"Street {random.randint(1, 100)}, City",
                latitude=round(random.uniform(18.0, 20.0), 6),
                longitude=round(random.uniform(72.0, 74.0), 6),
                is_available_for_adoption=random.choice([True, False])
            )
            db.session.add(animal)
        
        db.session.commit()
        print("Successfully added 10 campaigns and 10 animals!")

if __name__ == '__main__':
    generate_fake_data()
    os.system("python C:\\Users\\bobat\\OneDrive\\Desktop\\CEP\\run.py")