from app import create_app, db
from app.models import Admin, Campaign, Donation, Expense, Animal, Sponsor

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'Admin': Admin, 'Campaign': Campaign, 'Donation': Donation, 
            'Expense': Expense, 'Animal': Animal, 'Sponsor': Sponsor}

# Auto-create the database and tables if they don't exist yet before starting
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    print("=== Public Pages ===")
    print("Home: http://127.0.0.1:5000/")
    print("Public Campaigns: http://127.0.0.1:5000/public_campaigns")
    print("Public Adoption: http://127.0.0.1:5000/public_adoption")
    print("Public Animals: http://127.0.0.1:5000/public_animals")
    print("Top Donors: http://127.0.0.1:5000/top_donors")
    print("How We Work: http://127.0.0.1:5000/how_we_work")
    print("Material Donations: http://127.0.0.1:5000/material_donations")
    print("Schedule Trip: http://127.0.0.1:5000/schedule_trip")
    print("Sponsor Animal (example ID 1): http://127.0.0.1:5000/public_sponsor/1")
    print("Donate to Campaign (example ID 1): http://127.0.0.1:5000/public_donate/1")
    print("")
    print("=== Admin/Auth Pages ===")
    print("Login: http://127.0.0.1:5000/login")
    print("Logout: http://127.0.0.1:5000/logout")
    print("Settings: http://127.0.0.1:5000/settings")
    print("Dashboard: http://127.0.0.1:5000/dashboard")
    print("Campaigns Admin: http://127.0.0.1:5000/campaigns")
    print("New Campaign: http://127.0.0.1:5000/campaign/new")
    print("View Campaign (example ID 1): http://127.0.0.1:5000/campaign/1")
    print("Edit Campaign (example ID 1): http://127.0.0.1:5000/campaign/1/edit")
    print("Expenses Admin: http://127.0.0.1:5000/expenses")
    print("New Expense: http://127.0.0.1:5000/expense/new")
    print("Virtual Adoptions Admin: http://127.0.0.1:5000/virtual-adoption")
    print("Add Virtual Adoption: http://127.0.0.1:5000/virtual-adoption/add")
    print("Animals Admin: http://127.0.0.1:5000/animals")
    print("New Animal: http://127.0.0.1:5000/animal/new")
    print("View Animal (example ID 1): http://127.0.0.1:5000/animal/1")
    print("Edit Animal (example ID 1): http://127.0.0.1:5000/animal/1/edit")
    print("Sponsor Animal Admin (example ID 1): http://127.0.0.1:5000/animal/1/sponsor")
    print("Donations Admin: http://127.0.0.1:5000/donations")
    print("Record Donation: http://127.0.0.1:5000/donation/record")
    print("Verify Donation [POST] (example ID 1): http://127.0.0.1:5000/donation/1/verify")
    print("Donors Admin: http://127.0.0.1:5000/donors")
    print("View File (example ID 1): http://127.0.0.1:5000/file/1")
    print("")

    app.run(debug=True)
