import sqlite3
import random
from datetime import datetime, timedelta

conn = sqlite3.connect('database.db')
c = conn.cursor()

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
    "Nagpur - Ward 1",
    "Nagpur - Sitabuldi",
    "Nagpur - Dharampeth",
    "Nagpur - Mankapur",
    "Nagpur - Sadar"
]

for i in range(150):
    name = random.choice(animal_names) + f"_{i}"
    description = random.choice(descriptions)
    medical_history = random.choice(medical_histories)
    monthly_cost = random.randint(800, 2500)
    image_file = None
    location_found = random.choice(locations)

    is_available_for_adoption = 0
    is_sponsored = 0

    sponsorship_start_date = None
    sponsorship_end_date = None

    date_added = datetime.now() - timedelta(days=random.randint(0, 365))

    sponsor_id = None

    c.execute('''
        INSERT INTO animals (
            name,
            description,
            medical_history,
            monthly_cost,
            image_file,
            location_found,
            is_available_for_adoption,
            is_sponsored,
            sponsorship_start_date,
            sponsorship_end_date,
            date_added,
            sponsor_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        name,
        description,
        medical_history,
        monthly_cost,
        image_file,
        location_found,
        is_available_for_adoption,
        is_sponsored,
        sponsorship_start_date,
        sponsorship_end_date,
        date_added,
        sponsor_id
    ))

conn.commit()
conn.close()

print("150 fake animals inserted successfully.")